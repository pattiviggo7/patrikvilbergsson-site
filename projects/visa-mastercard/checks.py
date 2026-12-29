"""Independent checks for visa-vs-mastercard.html.

    python3 build_model.py && python3 site/build_page.py && python3 checks.py

1. A second valuation: the cash followed for twelve hundred years, no terminal value formula, needed growth found by another search.
2. The Excel model recalculated by LibreOffice in all three cases, against model.py line by line.
3. The page's JavaScript model, run in Node over a grid of settings, against model.py.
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


def second(co, case="base", **chg):
    g = lambda k: chg.get(k, (RAW[co].get(k) or RAW["ALL"].get(k))[case])  # noqa: E731
    k = g("rf") + g("beta") * g("erp") + g("shift")
    sales, worth, hold = g("rev"), 0.0, g("hold")
    for t in range(1, 1201):
        rate = g("g") if t <= hold else g("gt") if t >= 10 else ((10 - t) * g("g") + (t - hold) * g("gt")) / (10 - hold)
        sales += sales * rate
        profit = sales - sales * g("opex") / g("rev") + sales * (min(t / 5, 1) * g("dm") - g("legal"))
        worth += profit * (1 - g("tax")) * g("conv") / (1 + k) ** (t - 0.5 - g("roll"))
    return (worth + g("cash") - g("debt")) / g("shares")


def search(f, target, lo, hi):
    for _ in range(45):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if f(mid) < target else (lo, mid)
    return (lo + hi) / 2


R = M.results()
T = M.robustness()
P = {c: RAW[c]["price"]["base"] for c in M.COS}
for c in M.COS:
    for s in M.SCEN:
        close(f"{c} {s} fair value, cash followed for 1,200 years", second(c, s), R[c][s]["fair_value"], 1e-6)
for (name, v, m), t in zip(M.tests(), T):
    a, b = (search(lambda x: second(c, g=x, **kw), P[c], 0, 0.3) for c, kw in (("V", v), ("MA", m)))
    close(f"Visa needs: {name}", a, t["V"], 1e-6), close(f"Mastercard needs: {name}", b, t["MA"], 1e-6), close(f"Lead: {name}", b - a, t["lead"], 1e-6)
for c in M.COS:
    for g in (0.08, RAW[c]["g"]["base"], 0.15):
        k = M.offered(c, g)
        close(f"{c} at {g:.0%} growth the return offered gives back the price", second(c, g=g, shift=k - R[c]["base"]["r"]), P[c], 1e-5)
be = M.breakeven(0.11)
close("At the break even lead both offer the same return", M.offered("V", 0.11), M.offered("MA", 0.11 + be), 1e-7)

# ---------------------------------------------------------------- 3. JavaScript
js = "const m=require(process.argv[1]),q=JSON.parse(require('fs').readFileSync(0));console.log(JSON.stringify(q.map(([b,o])=>{const r=m.run(b,o),n=Object.assign({},o),f=Object.assign({},o);delete n.g;delete f.shift;return [r.fv,m.needed(b,n),m.offered(b,f)]})))"
Q = [(c, {"g": g, "shift": s, "dm": dm}) for c in M.COS for g in (0.04, 0.11, 0.153, 0.2) for s in (-0.02, 0, 0.02) for dm in (-0.05, 0, 0.03)]
res = json.loads(subprocess.run(["node", "-e", js, os.path.join(HERE, "card_dash.js")], input=json.dumps([(M.inputs(c), o) for c, o in Q]), capture_output=True, text=True, check=True).stdout)
for (c, o), a in zip(Q, res):
    close(f"JavaScript value {c} {o}", a[0], M.run(c, **o)["fair_value"], 1e-9)
    close(f"JavaScript needed growth {c} {o}", a[1], M.needed(c, shift=o["shift"], dm=o["dm"]), 1e-8)
    close(f"JavaScript return offered {c} {o}", a[2], M.offered(c, o["g"], dm=o["dm"]), 1e-8)
html = open(os.path.join(REPO, "visa-vs-mastercard.html"), encoding="utf-8").read()
D = json.loads(re.search(r'id="card-data">(.*?)</script>', html)[1])
for c in M.COS:
    check(f"Inputs printed in the page are the model's ({c})", {k: v for k, v in D[c].items() if k not in ("name", "five", "last")} == M.inputs(c))

# ---------------------------------------------------------------- 2. Excel in all three cases
import build_model as BM  # noqa: E402
tmp = tempfile.mkdtemp()
ROWS, NEED, LAST = BM.build(os.path.join(tmp, "map.xlsx"))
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
    case = "base" if s == "as shipped" else s
    need = {}
    for c in M.COS:
        o, ws = R[c][case], wb[M.NAMES[c]]
        for k, mk in {"g": "gs", "rev": "rev", "margin": "margin", "fcf": "fcf", "df": "df"}.items():
            for i, v in enumerate(o[mk]):
                close(f"Excel {s} {c} {k} year {i + 1}", ws[f"{BM.C[i]}{ROWS[c][k]}"].value, v, 1e-8)
        for k, mk in {"r": "r", "pv": "pv", "tv": "tv", "ev": "ev", "eq": "equity", "fv": "fair_value", "up": "upside"}.items():
            close(f"Excel {s} {c} {k}", ws[f"C{ROWS[c][k]}"].value, o[mk], 1e-8)
        I = M.inputs(c, case)
        need[c] = search(lambda x: M.run(c, case, g=x)["fair_value"], I["price"], 0, 0.3)
        close(f"Excel {s} {c} needed growth", wb["Needed growth"][NEED[c]].value, need[c], 1e-7)
    close(f"Excel {s} lead", wb["Needed growth"][NEED["lead"]].value, (need["MA"] - need["V"]) * 100, 1e-6)
    close(f"Excel {s} latest lead in the quarters sheet", wb["Quarters"][f"F{LAST}"].value, H[-1]["lead"] * 100, 1e-8)
    bad = [f"{w.title}!{x.coordinate}" for w in wb for r in w.iter_rows() for x in r if isinstance(x.value, str) and x.value.startswith("#")]
    check(f"Excel {s} has no errors", not bad, bad[:5])
shutil.rmtree(tmp, ignore_errors=True)

# ---------------------------------------------------------------- 4. the findings and the data behind them
A = {t["name"]: t["lead"] for t in T}
lead, five, last = A["Base case"], M.cagr(5)[1] - M.cagr(5)[0], H[-1]["lead"]
check("Five years: almost twice the lead the price needs", 1.7 < five / lead < 2)
check("Last year: less than the lead the price needs", last < lead)
check("The lead a year ago was the highest of the last two years", max(h["lead"] for h in H[-8:]) == H[-5]["lead"])
check("The lead fell in every one of the last four quarters", all(H[i]["lead"] < H[i - 1]["lead"] for i in range(-4, 0)))
check("The first six tests, shared by both, leave the lead within 0.15 points", all(abs(t["lead"] - lead) < 0.0015 for t in T[:6]))
check("Company tests move it further, in both directions", min(t["lead"] for t in T[6:]) < 0 < 0.015 < max(t["lead"] for t in T[6:]))
check("Own cash record removes the lead", A["Each company's own cash record"] <= 0)
check("Three margin points move the lead by about 0.8 at Mastercard", abs(lead - A["Mastercard's margin rises 3 points"] - 0.008) < 0.0005)
check("Both prices need more than the base case and less than the last five years", all(RAW[c]["g"]["base"] < M.needed(c) < M.cagr(5)[i] for i, c in enumerate(M.COS)))
check("Both are worth about a tenth less than their price", all(-0.11 < R[c]["base"]["upside"] < -0.085 for c in M.COS))
check("The bear and bull cases contain both prices", all(R[c]["bear"]["fair_value"] < P[c] < R[c]["bull"]["fair_value"] for c in M.COS))
check("Mastercard offers more than Visa when both repeat five years", M.offered("MA", M.cagr(5)[1]) > M.offered("V", M.cagr(5)[0]))
check("Visa offers more when the lead stays where it is", M.offered("MA", 0.11 + last) < M.offered("V", 0.11))
q = M.read("quarters.csv")
close("Visa's last four quarters add to fiscal 2026 revenue", sum(float(x["visa"]) for x in q[-4:]), 45903, 1e-9)
close("Mastercard's last four quarters add to the model's revenue", sum(float(x["mastercard"]) for x in q[-4:]), 32791 - 23985 + 27482, 1e-9)
close("Mastercard's revenue input", RAW["MA"]["rev"]["base"], 32791 - 23985 + 27482, 1e-9)
close("Mastercard's expense input", RAW["MA"]["opex"]["base"], 13389 - 9668 + 10769, 1e-9)
for y in range(2018, 2026):
    chk = {"visa": {2018: 20609, 2019: 22977, 2020: 21846, 2021: 24105, 2022: 29310, 2023: 32653, 2024: 35926, 2025: 40000}, "mastercard": {2018: 14950, 2019: 16883, 2020: 15301, 2021: 18884, 2022: 22237, 2023: 25098, 2024: 28167, 2025: 32791}}
    for k, end in (("visa", f"{y}-09-30"), ("mastercard", f"{y}-12-31")):
        i = [x["quarter_end"] for x in q].index(end)
        close(f"{k} {y} quarters add to the annual report", sum(float(x[k]) for x in q[i - 3:i + 1]), chk[k][y], 1e-4)
check("Mastercard's adjusted margin agrees with the release (60.8% for nine months)", round(1 - 10769 / 27482, 3) == 0.608)
check("Visa's adjusted earnings a share agree with profit over shares", abs(25314 / 1907 - 13.27) < 0.01)
check("Visa's converted share count agrees with its classes", abs(1728 + 63 * 1.55 + 9 * 4 - 1867) < 20)

# ---------------------------------------------------------------- 5. every printed number traced
lib = module("lib", "projects", "equity-research", "reports", "lib.py")
sys.modules["lib"] = lib
allowed = module("er_checks_reports", "projects", "equity-research", "reports", "checks_reports.py").allowed
main = re.sub(r"<script.*?</script>", " ", html.split('<main id="main">', 1)[1].split("</main>", 1)[0], flags=re.S)
known = set()
for k in json.load(open(os.path.join(HERE, "site", "out", "visa-vs-mastercard.numbers.json"))):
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
check("The Projects card prints the page's figures", f"{lead * 100:.1f} points a year faster" in card and f"lead was {H[-5]['lead'] * 100:.1f} points a year ago and is {last * 100:.1f} now" in card)

print(f"{n - len(fails)} of {n} checks passed")
if fails:
    sys.exit(1)
print("All checks tie.")
