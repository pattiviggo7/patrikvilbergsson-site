"""Independent checks for sports-teams.html.

    python3 build_model.py && python3 site/build_page.py && python3 checks.py

1. A second valuation: each team's value moved forward and discounted one year at a time, the wait found by search.
2. The page's JavaScript model, run in Node over a grid of settings, against model.py.
3. The Excel model recalculated by LibreOffice in all three cases, against model.py line by line.
4. Findings: each headline sentence is true in the data and holds in the tests it claims to hold in.
5. Every number on the page is a model output or a registered, sourced figure.
"""
import importlib.util, json, os, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
from openpyxl import load_workbook  # noqa: E402
import model as M  # noqa: E402

n, fails = 0, []


def check(label, ok, detail=""):
    global n
    n += 1
    if not ok:
        fails.append(label)
        print("FAIL", label, detail)


def close(label, a, b, tol=1e-6):
    check(label, isinstance(a, (int, float)) and abs(a - b) <= tol * max(1, abs(b)), f"{a} vs {b}")


def module(name, *path):
    s = importlib.util.spec_from_file_location(name, os.path.join(REPO, *path))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


# ---------------------------------------------------------------- 1. a second valuation, its own code
RAW = {}
for r in M.read("inputs.csv"):
    RAW.setdefault(r["company"], {})[r["key"]] = {s: float(r[s]) for s in M.SCEN}


def second(co, case="base", wait=None, **chg):
    g = lambda k: chg.get(k, (RAW[co].get(k) or RAW["ALL"].get(k))[case])  # noqa: E731
    wait = g("wait") if wait is None else wait
    k, sale, year = g("rf") + g("beta") * g("erp") + g("shift"), g("team"), max(0, int(wait // 1))
    for _ in range(year):
        sale += sale * g("g")
    sale *= (1 + g("g")) ** (wait - year)
    today = sale / (1 + k) ** (wait - year)
    for _ in range(year):
        today -= today * k / (1 + k)
    return (today + g("property") + g("cash") - g("debt")) / g("shares")


def needed(co, **chg):
    """Years at which the second valuation equals the price (bisection). The wait can be a little below zero."""
    lo, hi, p = -5.0, 60.0, RAW[co]["price"]["base"]
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if second(co, wait=mid, **chg) > p else (lo, mid)
    return (lo + hi) / 2


R, T = M.results(), M.robustness()
B = {c: R[c]["base"] for c in M.COS}
for c in M.COS:
    for s in M.SCEN:
        close(f"{c} {s} fair value, year by year", second(c, s), R[c][s]["fair_value"], 1e-9)
    x = RAW[c]
    b = lambda k: x[k]["base"]  # noqa: E731,B023
    close(f"{c} team value inside the price", b("price") * b("shares") + b("debt") - b("cash") - b("property"), B[c]["implied"], 1e-12)
    close(f"{c} sold today", second(c, wait=0), B[c]["sold_today"], 1e-9)
for (name, o), t in zip(M.tests(), T):
    for c in M.COS:
        close(f"{c} wait: {name}", needed(c, **o[c]), t[c], 1e-6)

# ---------------------------------------------------------------- 2. JavaScript
js = "const m=require(process.argv[1]),q=JSON.parse(require('fs').readFileSync(0));console.log(JSON.stringify(q.map(([b,o])=>{const r=m.run(b,o);return [r.fv,r.up,r.r,r.implied,r.gap,r.wait]})))"
Q = [(c, {"wait": w, "g": g, "shift": s, "team": B[c]["I"]["team"] * v}) for c in M.COS for w in (0, 3, 10, 20) for g in (0.03, 0.05, 0.065) for s in (-0.01, 0, 0.02) for v in (0.8, 1.25)]
res = json.loads(subprocess.run(["node", "-e", js, os.path.join(HERE, "sport_dash.js")], input=json.dumps([(M.inputs(c), o) for c, o in Q]), capture_output=True, text=True, check=True).stdout)
for (c, o), a in zip(Q, res):
    m = M.run(c, **o)
    for v, k in zip(a, ("fair_value", "upside", "r", "implied", "gap", "wait")):
        close(f"JavaScript {k} {c} {o}", v, m[k], 1e-9)
html = open(os.path.join(REPO, "sports-teams.html"), encoding="utf-8").read()
D = json.loads(re.search(r'id="sport-data">(.*?)</script>', html)[1])
E = M.estimates()
prem = sorted(x["over"] for x in M.deals())
prem = (prem[4] + prem[5]) / 2
for c in M.COS:
    check(f"Inputs printed in the page are the model's ({c})", {k: v for k, v in D[c].items() if k not in ("name", "short", "values")} == M.inputs(c))
    close(f"Board, lowest value {c}", D[c]["values"]["low"], min(E[c].values()))
    close(f"Board, highest value {c}", D[c]["values"]["high"], max(E[c].values()))
    close(f"Board, buyers' value {c}", D[c]["values"]["deal"], E[c]["Forbes"] * (1 + prem))
    mid = sorted(E[c].values())
    close(f"Middle published value {c}", B[c]["I"]["team"], mid[1] if len(mid) == 3 else sum(mid) / 2)

# ---------------------------------------------------------------- 3. Excel in all three cases
import build_model as BM  # noqa: E402
tmp = tempfile.mkdtemp()
ROWS, MED = BM.build(os.path.join(tmp, "map.xlsx"))
BOOK = os.path.join(HERE, BM.FILE)


def recalc(i):
    d = os.path.join(tmp, str(i))
    os.makedirs(d + "/out")
    wb = load_workbook(BOOK)
    wb["Inputs"]["B3"] = i
    wb.save(d + "/m.xlsx")
    subprocess.run(["soffice", f"-env:UserInstallation=file://{d}/profile", "--headless", "--convert-to", "xlsx", "--outdir", d + "/out", d + "/m.xlsx"], capture_output=True, check=True)
    return load_workbook(d + "/out/m.xlsx", data_only=True)


with ThreadPoolExecutor(3) as ex:
    books = dict(zip(M.SCEN, ex.map(recalc, (1, 2, 3))))
books["as shipped"] = load_workbook(BOOK, data_only=True)
H = M.history()
for s, wb in books.items():
    case, ws = "base" if s == "as shipped" else s, wb["Teams"]
    for c in M.COS:
        o = R[c][case]
        for k, mk in {"mcap": "mcap", "implied": "implied", "gap": "gap", "r": "r", "step": "step", "wait": "wait", "now": "team_now", "fv": "fair_value", "up": "upside", "sold": "sold_today"}.items():
            close(f"Excel {s} {c} {k}", ws[f"{BM.COL[c]}{ROWS[k]}"].value, o[mk], 1e-8)
        for i, k in enumerate(("price", "implied", "team", "gap", "wait", "fv", "up")):
            close(f"Excel {s} {c} summary {k}", wb["Summary"].cell(6 + i, 2 + M.COS.index(c)).value, ws[f"{BM.COL[c]}{ROWS[k]}"].value, 1e-12)
    close(f"Excel {s} median premium", wb["Team sales"][MED].value, prem, 1e-10)
    for i, h in enumerate(H[:-1] if case != "base" else H):
        close(f"Excel {s} MSG history {h['date']}", wb["MSG history"].cell(5 + i, 8).value, h["gap"], 1e-10)
    bad = [f"{w.title}!{x.coordinate}" for w in wb for r in w.iter_rows() for x in r if isinstance(x.value, str) and x.value.startswith("#")]
    check(f"Excel {s} has no errors", not bad, bad[:5])
shutil.rmtree(tmp, ignore_errors=True)

# ---------------------------------------------------------------- 4. the findings and the data behind them
over = [x["price"] / x["forbes"] - 1 for x in M.deals()]
W = {t["name"]: t for t in T}
close("Median premium", M.deal_premium(), prem)
check("Ten sales, nine above Forbes", len(over) == 10 and sum(v > 0 for v in over) == 9)
check("Without the two with extras and the two first stage prices the median stays above a fifth", sorted(v for v, x in zip(over, M.deals()) if not x["note"].startswith(("Includes", "First", "Average")))[3] > 0.2)
check("Three shares sit more than a fifth below the published value", all(B[c]["gap"] < -0.2 for c in ("MSGK", "MSGR", "MANU")))
check("The Braves sit within 5% of it", abs(B["BATRK"]["gap"]) < 0.05)
check("Three implied values are below every published value", all(B[c]["implied"] < min(E[c].values()) for c in M.COS))
check("The Braves have the shortest wait in all twelve tests", len(T) == 12 and all(t["BATRK"] == min(t[c] for c in M.COS) for t in T))
check("The Knicks have the longest wait, except with CNBC's or the lowest value", {t["name"] for t in T if t["MSGK"] != max(t[c] for c in M.COS)} == {"CNBC's value for every team", "Lowest published value"})
check("Lowest value: the Knicks' wait is below United's", W["Lowest published value"]["MSGK"] < W["Lowest published value"]["MANU"])
check("The Braves' wait is under one year", 0 < B["BATRK"]["wait"] < 1)
check("MSG discount: widest in June 2025, about half before 2026", min(H, key=lambda h: h["gap"])["date"] == "2025-06-30" and all(-0.55 < h["gap"] < -0.4 for h in H[:4]))
check("MSG discount: about a third in both 2026 readings, no narrower after the split", all(-0.35 < h["gap"] < -0.28 for h in H[4:]) and H[5]["gap"] < H[4]["gap"])
import math  # noqa: E402
check("Both 2026 readings equal nine to eleven years of waiting", all(9 < math.log(1 + h["gap"]) / math.log(B["MSGK"]["step"]) < 11 for h in H[4:]))
check("The Braves' bull case is within 1% of the price, below it", -0.01 < R["BATRK"]["bull"]["upside"] < 0)
check("Bear and bull contain the price for the other three", all(R[c]["bear"]["fair_value"] < RAW[c]["price"]["base"] < R[c]["bull"]["fair_value"] for c in ("MSGK", "MSGR", "MANU")))
q = lambda c, k: RAW[c][k]["base"]  # noqa: E731
close("Discount rate", B["MSGK"]["r"], 0.0521 + 0.81 * 0.0462)
close("Beta: average of three, a third of the way to 1", q("ALL", "beta"), round((0.62 + 0.76 + 0.77) / 3 * 2 / 3 + 1 / 3, 2))
close("Knicks debt", q("MSGK", "debt"), 282 + 30)
close("Knicks cash", q("MSGK", "cash"), 40.046 + 30 - 19.095)
close("Rangers cash", q("MSGR", "cash"), 0.051 + 19.095)
close("Braves debt and minority interest", q("BATRK", "debt"), 815.135 + 12.341)
close("United debt in dollars", q("MANU", "debt"), (577.4 + 207.1) * 1.3279, 1e-5)
close("United cash in dollars", q("MANU", "cash"), 55.5 * 1.3279, 1e-4)
close("One Rangers share for every two Knicks shares", q("MSGK", "shares"), 2 * q("MSGR", "shares"), 1e-9)

# ---------------------------------------------------------------- 5. every printed number traced
lib = module("lib", "projects", "equity-research", "reports", "lib.py")
sys.modules["lib"] = lib
allowed = module("er_checks_reports", "projects", "equity-research", "reports", "checks_reports.py").allowed
main = re.sub(r"<script.*?</script>", " ", html.split('<main id="main">', 1)[1].split("</main>", 1)[0], flags=re.S)
known = set()
for k in json.load(open(os.path.join(HERE, "site", "out", "sports-teams.numbers.json"))):
    known.update(lib.text_numbers("<p>" + k + "</p>"))
bad = sorted({t for t in lib.text_numbers(main) if t not in known and t.lstrip("+-") not in known and not allowed(t)})
check("Every number on the page is traced", not bad, bad[:20])
ids = re.findall(r'\bid="([^"]+)"', html)
check("Ids are unique", len(ids) == len(set(ids)))
check("States the neutral format", "not a rating" in html)
cov = {r["ticker"]: r for r in json.load(open(os.path.join(HERE, "data", "coverage.json")))}
for c in M.COS:
    for k in M.SCEN:
        close(f"Coverage file {c} {k}", cov[c][k], R[c][k]["fair_value"], 1e-9)
card = open(os.path.join(REPO, "projects.html"), encoding="utf-8").read()
check("The Projects card prints the page's figures", f"values the team {-B['MSGK']['gap'] * 100:.0f}% below published estimates, which fits a sale about {B['MSGK']['wait']:.0f} years away" in card)

print(f"{n - len(fails)} of {n} checks passed")
if fails:
    sys.exit(1)
print("All checks tie.")
