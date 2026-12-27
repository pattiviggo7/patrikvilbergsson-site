"""Independent checks for the oil research (oil-majors.html, exxonmobil.html, chevron.html, conocophillips.html).

    python3 build_model.py && python3 site/build_pages.py && python3 build_reports.py && python3 checks.py

1. A second valuation, written year by year with a search for the oil price (no closed form), against model.py in every case.
2. The Excel model recalculated by LibreOffice in the bear, base and bull case, against model.py line by line.
3. The page's JavaScript model, run in Node over a grid of settings, against model.py.
4. Tengiz, Willow and the growth value recomputed by changing the cash flows, not by formula.
5. Findings: the ranking holds in every test, and each headline sentence is true in the data.
6. Reported data: segments add to net income, the oil sensitivity regression, free cash flow history.
7. Every number on the four pages and in the three PDFs is a model output or a registered, sourced figure.
"""
import importlib.util, json, os, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
from openpyxl import load_workbook  # noqa: E402
import content as K  # noqa: E402
import model as M  # noqa: E402

n, fails = 0, []


def check(label, ok, detail=""):
    global n
    n += 1
    if not ok:
        fails.append(label)
        print("FAIL", label, detail)


def close(label, a, b, tol=1e-6):
    check(label, abs(a - b) <= tol * max(1, abs(b)), f"{a} vs {b}")


def module(name, *path):
    s = importlib.util.spec_from_file_location(name, os.path.join(REPO, *path))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


# ---------------------------------------------------------------- 1. a second valuation, its own code
RAW = {}
for r in M.read("inputs.csv"):
    RAW.setdefault(r["company"], {})[r["key"]] = {s: float(r[s]) for s in ("bear", "base", "bull")}


def second(co, case="base", oil=None, rate=0.0, lost=None, **chg):
    """Fair value a share. lost: {year: cash flow removed}; after 2035 the last year's loss grows with the terminal growth."""
    g = lambda k: chg.get(k, (RAW[co].get(k) or RAW["ALL"].get(k))[case])  # noqa: E731
    oil = g("brent_lr") if oil is None else oil
    equity = g("price") * g("shares")
    w = g("debt") / (g("debt") + equity)
    k = (1 - w) * (g("rf") + g("beta") * g("erp")) + w * g("kd") * (1 - g("tax")) + g("wacc_shift") + rate
    total, cash = 0.0, None
    for y in range(2027, 2336):  # three hundred years instead of a terminal value formula
        if y <= 2030:
            brent = g("brent_2027") if y == 2027 else g("brent_2028") if y == 2028 else oil * (1 + g("infl")) ** (y - 2026)
            spend = g("capex_2027") if y == 2027 else g("capex_lt")
            grow = g("delivery") * g("plan_growth")
            if co == "XOM":
                own = g("base_cf") + grow * (y - 2024) / 6 - spend
            elif co == "CVX":
                own = g("base_cf") * (1 + grow) ** (y - 2025)
            else:
                own = g("base_cf") + grow * {2027: 2, 2028: 3}.get(y, 7) / 7
                own *= 1 + g("infl") if y == 2030 else 1
            own += g("sens") * (1 + g("sens_g")) ** (y - 2026) * (brent - g("ref_price") * (1 + g("ref_infl")) ** (y - g("ref_year")))
            own += (g("windfall_2027") if y == 2027 else 0) - spend * g("overrun")
            cash = own + g("interest") * (1 - g("tax"))
        else:
            cash *= 1 + (g("g2") if y <= 2035 else g("g_term"))
        cut = lost(y, g) if lost else 0
        total += (cash - cut) / (1 + k) ** (y - 2026)
    return (total - g("debt") + g("cash") - max(g("nci_book"), 15 * g("nci_earn"))) / g("shares")


def search(f, target, lo, hi):
    up = f(hi) > f(lo)
    for _ in range(50):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if (f(mid) < target) == up else (lo, mid)
    return (lo + hi) / 2


C = K.calc()
P = {c: RAW[c]["price"]["base"] for c in M.COS}
for c in M.COS:
    for s in M.SCEN:
        o = C["R"][c][s]
        close(f"{c} {s} fair value, second valuation", second(c, s), o["fair_value"], 1e-6)
        close(f"{c} {s} oil price needed, by search", search(lambda x: second(c, s, oil=x), P[c], 10, 200), o["implied"], 1e-5)
    for p in (60, 76):
        close(f"{c} value at ${p}", second(c, oil=p), C["at"][c][p])
    close(f"{c} return offered", search(lambda x: second(c, rate=x), P[c], -0.03, 0.05) + C["B"][c]["wacc"], C["ret"][c], 1e-5)
    close(f"{c} delivery needed", search(lambda x: second(c, delivery=x), P[c], 0.2, 2), C["need"][c], 1e-5)
    b = second(c)
    for k, kw in {"oil": {"oil": 60}, "rate": {"rate": 0.01}, "plan": {"delivery": 0.7}, "cost": {"overrun": 0.1}, "wind": {"windfall_2027": 0}}.items():
        close(f"{c} shock {k}", second(c, **kw) - b, C["shocks"][c][k], 1e-5)

# ---------------------------------------------------------------- 4. Tengiz, Willow, growth: remove the cash flows themselves
fade = lambda y, g: (1 + g("g2")) ** (min(y, 2035) - 2030) * (1 + g("g_term")) ** max(0, y - 2035)  # noqa: E731
for c in ("XOM", "CVX"):
    close(f"{c} Tengiz after 2033", second(c) - second(c, lost=lambda y, g: g("tengiz_fcf") * fade(y, g) if y >= 2034 else 0), C["tengiz"][c], 1e-5)
W = lambda y, g: 0 if y < 2029 else 4000 * g("delivery") * (1 if y == 2029 else (1 + g("infl")) * fade(max(y, 2030), g))  # noqa: E731
close("Willow value", second("COP") - second("COP", lost=W), C["willow"], 1e-5)
close("Willow one year late", second("COP") - second("COP", lost=lambda y, g: W(y, g) if y == 2029 else 0), C["willow_delay"], 1e-5)
G = lambda y, g: g("delivery") * g("plan_growth") * (min(y, 2030) - 2025) / 6 * (fade(y, g) if y > 2030 else 1)  # noqa: E731
close("ExxonMobil growth still to come", second("XOM") - second("XOM", lost=G), C["growth"]["XOM"], 1e-5)
close("Chevron oil price with no Tengiz after 2033", search(lambda x: second("CVX", oil=x, lost=lambda y, g: g("tengiz_fcf") * fade(y, g) if y >= 2034 else 0), P["CVX"], 40, 140), C["cvx_no_tengiz"], 1e-5)

# ---------------------------------------------------------------- 3. JavaScript
js = """const m=require(process.argv[1]),q=JSON.parse(require('fs').readFileSync(0));console.log(JSON.stringify(q.map(([c,b,o])=>{const r=m.run(c,b,o);return [r.fv,r.implied,r.wacc,r.fcf[2030],r.divBrent]})))"""
Q = [(c, M.inputs(c), {"brent_lr": p, "delivery": d, "wacc_shift": w}) for c in M.COS for p in (45, 60, 68, 82.5, 100) for d in (0.4, 0.85, 1.2) for w in (-0.015, 0, 0.015)]
res = json.loads(subprocess.run(["node", "-e", js, os.path.join(HERE, "oil_dash.js")], input=json.dumps(Q), capture_output=True, text=True, check=True).stdout)
for (c, _, o), a in zip(Q, res):
    b = M.run(c, "base", **o)
    for name, x, y in zip(("value", "oil price", "rate", "cash flow", "dividend price"), a, (b["fair_value"], b["implied"], b["wacc"], b["fcf"][2030], M.real(b, M.dividend_breakeven(b, 2030), 2030))):
        close(f"JavaScript {name} {c} {o}", x, y, 1e-9)
for stem in ("oil-majors", "exxonmobil", "chevron", "conocophillips"):
    D = json.loads(re.search(r'id="oil-data">(.*?)</script>', open(os.path.join(REPO, stem + ".html")).read())[1])
    for c in M.COS:
        check(f"{stem}: inputs printed in the page are the model's ({c})", {k: v for k, v in D["co"][c].items() if k != "name"} == M.inputs(c))

# ---------------------------------------------------------------- 2. Excel in all three cases
import build_model as BM  # noqa: E402
tmp = tempfile.mkdtemp()
_, ROWS, SUM, _ = BM.build(os.path.join(tmp, "map.xlsx"))


def recalc(i):
    d = os.path.join(tmp, str(i))
    os.makedirs(d + "/out")
    wb = load_workbook(os.path.join(HERE, "oil_majors_model.xlsx"))
    wb["Inputs"]["B3"] = i
    wb.save(d + "/m.xlsx")
    subprocess.run(["soffice", f"-env:UserInstallation=file://{d}/profile", "--headless", "--convert-to", "xlsx", "--outdir", d + "/out", d + "/m.xlsx"], capture_output=True, check=True)
    return load_workbook(d + "/out/m.xlsx", data_only=True)


with ThreadPoolExecutor(3) as ex:
    books = dict(zip(M.SCEN, ex.map(recalc, (1, 2, 3))))
books["as shipped"] = load_workbook(os.path.join(HERE, "oil_majors_model.xlsx"), data_only=True)
KEYS = {"brent": "brent", "ref": "ref", "capex": "capex", "plan": "plan", "cfo": "cfo", "fcf": "fcf", "fcff": "fcff", "sens": "sens", "df": "df", "be": "breakeven",
        "wacc": "wacc", "ev": "ev", "nd": "net_debt", "nci": "nci", "eq": "equity", "fv": "fair_value", "up": "upside", "imp": "implied", "slope": "slope", "tvs": "tv_share", "m30": "m2030"}
for s, wb in books.items():
    for c in M.COS:
        o, ws = C["R"][c]["base" if s == "as shipped" else s], wb[M.NAMES[c]]
        for k, mk in KEYS.items():
            vals = o[mk] if isinstance(o[mk], dict) else {2027: o[mk]}
            for y, v in vals.items():
                x = ws[f"{BM.YC[y]}{ROWS[c][k]}"].value
                check(f"Excel {s} {c} {k} {y}", isinstance(x, (int, float)) and abs(x - v) <= 1e-7 * max(1, abs(v)), f"{x} vs {v}")
        for i, dw in enumerate((-0.01, -0.005, 0, 0.005, 0.01)):
            for j, p in enumerate((55, 60, 65, 70, 75, 80, 85)):
                case = "base" if s == "as shipped" else s
                close(f"Excel {s} {c} grid {p} {dw}", ws.cell(ROWS[c]["grid"] + i, 3 + j).value, M.run(c, case, brent_lr=p, wacc_shift=dw)["fair_value"])
    bad = [f"{w.title}!{x.coordinate}" for w in wb for r in w.iter_rows() for x in r if isinstance(x.value, str) and x.value.startswith("#")]
    check(f"Excel {s} has no errors", not bad, bad[:5])
    if s in ("base", "as shipped"):
        for j, c in enumerate(M.COS):
            close(f"Excel {s} {c} multiple value", wb["Summary"].cell(SUM["cross"] + 4, 3 + j).value, C["X"][c]["multiple_value"])
            close(f"Excel {s} {c} reserves value", wb["Summary"].cell(SUM["cross"] + 5, 3 + j).value, C["X"][c]["reserves_value"])
shutil.rmtree(tmp, ignore_errors=True)

# ---------------------------------------------------------------- 5. the findings
B = C["B"]
for r in C["rob"]:
    check(f"Chevron needs the highest price: {r['name']}", r["CVX"] > max(r["XOM"], r["COP"]))
check("ExxonMobil and ConocoPhillips swap places", len({r["XOM"] < r["COP"] for r in C["rob"]}) == 2)
lr = B["XOM"]["I"]["brent_lr"]
check("Base long run price is the December 2028 future in 2026 dollars", abs(71.03 / 1.0225 ** 2 - lr) < 0.1)
check("Chevron priced above the curve, the others within $2 of it", B["CVX"]["implied"] > lr + 5 and all(abs(B[c]["implied"] - lr) < 2 for c in ("XOM", "COP")))
check("More than half of ExxonMobil is growth still to come", C["growth"]["XOM"] / B["XOM"]["fair_value"] > 0.5)
check("ExxonMobil without growth is about half the price", 0.44 < (B["XOM"]["fair_value"] - C["growth"]["XOM"]) / P["XOM"] < 0.56)
check("Willow is more than a quarter of ConocoPhillips", C["willow"] / B["COP"]["fair_value"] > 0.25)
gap = lambda v: P["CVX"] - v  # noqa: E731
check("Without Tengiz the gap more than doubles", gap(B["CVX"]["fair_value"] - C["tengiz"]["CVX"]) > 2 * gap(B["CVX"]["fair_value"]))
check("ExxonMobil's dividend needs the least oil, Chevron's the most", C["div"]["XOM"][2028] < C["div"]["COP"][2028] < C["div"]["CVX"][2028])
check("ConocoPhillips is most sensitive to oil", max(M.COS, key=lambda c: B[c]["slope"] / P[c]) == "COP")
check("The plan years are about a fifth of value", all(0.17 < B[c]["pv_plan"] / B[c]["ev"] < 0.24 for c in M.COS))
check("ExxonMobil's backtest is the weakest", max(M.COS, key=lambda c: abs(C["bt"][c][2026]["gap_pct"])) == "XOM")
check("ConocoPhillips cash flow steps up in 2029", B["COP"]["fcf"][2028] < B["COP"]["fcf"][2027] and B["COP"]["fcf"][2029] > B["COP"]["fcf"][2027])
check("Cash left for buybacks at Chevron is under the range", 0 < C["cvx_left"] < C["f"]["CVX"]["buyback_low"])

# ---------------------------------------------------------------- 6. reported data
for c in M.COS:
    ni = {int(h["year"]): h["ni"] for h in C["hist"][c]}
    for y in (2024, 2025):
        close(f"{c} segments add to net income {y}", sum(v[f"fy{y}"] for v in C["seg"][c].values()), ni[y], 1e-9)
    for y, h in ((int(h["year"]), h) for h in C["hist"][c]):
        # ConocoPhillips also paid a variable dividend in 2022 and 2023; the a share figure is the ordinary dividend only
        check(f"{c} {y} dividends match dividends a share", (c == "COP" and y in (2022, 2023) and h["div"] / h["dps"] > 2000) or abs(h["div"] / h["dps"] / (B[c]["I"]["shares"]) - 1) < 0.35, h["div"] / h["dps"])
for c, k in (("XOM", "Upstream"), ("XOM", "Energy Products"), ("CVX", "Upstream"), ("CVX", "Downstream")):
    pre = "ups" if k == "Upstream" else "ref"
    for q in ("ytd2025", "ytd2026"):
        close(f"{c} {k} {q}", C["seg"][c][k][q], C["f"][c][f"{pre}_{q}"], 1e-9)
q = [(float(r["brent"]), float(r["cop_cfo_ex_wc"])) for r in M.read("quarterly.csv")]
mx, my = (sum(v[i] for v in q) / len(q) for i in (0, 1))
sl = sum((a - mx) * (b - my) for a, b in q) / sum((a - mx) ** 2 for a, _ in q) * 4
r2 = (sl / 4) ** 2 * sum((a - mx) ** 2 for a, _ in q) / sum((b - my) ** 2 for _, b in q)
check("ConocoPhillips oil sensitivity from its quarters", len(q) == 7 and abs(sl - RAW["COP"]["sens"]["base"]) < 10 and r2 > 0.9, f"{sl:.0f} a year, R2 {r2:.2f}")

# ---------------------------------------------------------------- 7. every printed number traced
lib = module("lib", "projects", "equity-research", "reports", "lib.py")
sys.modules["lib"] = lib
allowed = module("er_checks_reports", "projects", "equity-research", "reports", "checks_reports.py").allowed


def trace(name, text, reg):
    known = {"$1", "48", "2050"}  # the unit "for each $1", the segment "Lower 48", a target year
    for test, _ in M.ROBUST:  # the test names printed in the chart
        known.update(lib.text_numbers(test))
    for k in json.load(open(reg)):
        known.update(lib.text_numbers("<p>" + k + "</p>"))
    bad = sorted({t for t in lib.text_numbers(text) if t not in known and t.lstrip("+-") not in known and not allowed(t)})
    check(f"{name}: every number is traced", not bad, bad[:20])


for stem in ("oil-majors", "exxonmobil", "chevron", "conocophillips"):
    h = open(os.path.join(REPO, stem + ".html"), encoding="utf-8").read()
    main = re.sub(r"<script.*?</script>", " ", h.split('<main id="main">', 1)[1].split("</main>", 1)[0], flags=re.S)
    trace(stem, main, os.path.join(HERE, "site", "out", stem + ".numbers.json"))
    ids = re.findall(r'\bid="([^"]+)"', h)
    check(f"{stem}: ids are unique", len(ids) == len(set(ids)))
    check(f"{stem}: states the neutral format", "not a rating" in h)
    check(f"{stem}: explorer present", "data-oil=" in h and "oil_dash.js" in h)
for c in M.COS:
    stem = K.FILE[c] + "-research-report"
    pdf = os.path.join(HERE, "docs", stem + ".pdf")
    t = subprocess.run(["pdftotext", "-layout", pdf, "-"], capture_output=True, text=True, check=True).stdout
    flat = re.sub(r"\s+", " ", t)
    check(f"{stem}: carries the base fair value and the price", f"${B[c]['fair_value']:,.2f}" in flat and f"${P[c]:,.2f}" in flat)
    check(f"{stem}: says it is not a rating", "not a rating" in flat)
    body = open(os.path.join(HERE, "out", stem + ".html"), encoding="utf-8").read().split("<body>", 1)[1]
    trace(stem, body, os.path.join(HERE, "out", stem + ".numbers.json"))
cov = {r["ticker"]: r for r in json.load(open(os.path.join(HERE, "data", "coverage.json")))}
for c in M.COS:
    for k, v in (("base", B[c]["fair_value"]), ("bear", C["R"][c]["bear"]["fair_value"]), ("bull", C["R"][c]["bull"]["fair_value"]), ("price", P[c]), ("implied", B[c]["implied"])):
        close(f"coverage file {c} {k}", cov[c][k], v, 1e-9)

print(f"{n - len(fails)} of {n} checks passed")
if fails:
    sys.exit(1)
print("All checks tie.")
