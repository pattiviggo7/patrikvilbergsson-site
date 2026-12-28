"""Independent checks for the bank research (big-banks.html, jpmorgan.html, bank-of-america.html, wells-fargo.html, citigroup.html).

    python3 build_model.py && python3 build_reports.py && python3 site/build_pages.py && python3 checks.py

1. A second valuation: the dividends each bank could pay for five hundred years, discounted. No residual income, no terminal value
   formula, and the return the price needs found by search instead of the closed form.
2. The Excel model recalculated by LibreOffice in the bear, base and bull case, against model.py line by line.
3. The page's JavaScript model, run in Node over a grid of settings, against model.py.
4. Findings: each headline sentence is true in the data and holds in the tests it claims to hold in.
5. Reported data: segments add to net income, returns agree with profit over tangible equity, the nine bank regression.
6. Every number on the five pages and in the four PDFs is a model output or a registered, sourced figure.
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
    RAW.setdefault(r["company"], {})[r["key"]] = {s: float(r[s]) for s in M.SCEN}


def second(co, case="base", lr=None, **chg):
    """Value a share as the dividends the bank can pay while its equity grows at g."""
    g = lambda k: chg.get(k, (RAW[co].get(k) or RAW["ALL"].get(k))[case])  # noqa: E731
    k = g("rf") + g("beta") * g("erp") + g("ke_shift") + g("dy")
    if lr is None:
        lr = 0.5 * g("avg") + 0.25 * (g("t_lo") + g("t_hi")) + g("lr_shift")
    tax = 1 - g("tax")
    before_tax = g("nii") + g("fees") - g("exp") - g("prov")
    lending = g("nii_up") * g("dy") * 100 if g("dy") > 0 else g("nii_dn") * abs(g("dy")) * 100
    equity, value, over = g("tbvps") * g("shares"), 0.0, None
    base = equity * (1 + g("g") / 2)
    r27 = (before_tax * tax - g("pref")) / base
    extra_r = lending * tax / base
    for t in range(1, 501):
        mean = equity * (1 + g("g") / 2)
        if t <= 5:
            profit = ((r27 * (5 - t) + lr * (t - 1)) / 4 + extra_r) * mean
        else:
            over = (lr + extra_r) * mean - k * equity if over is None else over * (1 + g("g") + g("fade"))
            profit = k * equity + over
        value += (profit - g("g") * equity) / (1 + k) ** t
        equity *= 1 + g("g")
    spare = max(0, g("cet1") - g("req") - 0.01) * g("rwa")
    value += g("excess") * spare * (1 - g("cash_yield") / (k - g("g")))
    value -= g("stress") * (9 * before_tax / 4 - g("fed_pretax")) * 0.79
    return value / g("shares")


def search(f, target, lo, hi):
    up = f(hi) > f(lo)
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if (f(mid) < target) == up else (lo, mid)
    return (lo + hi) / 2


C = K.calc()
B = C["B"]
P = {c: RAW[c]["price"]["base"] for c in M.COS}
for c in M.COS:
    for s in M.SCEN:
        close(f"{c} {s} fair value, dividends", second(c, s), C["R"][c][s]["fair_value"])
        close(f"{c} {s} return needed, by search", search(lambda x: second(c, s, lr=x), P[c], -0.1, 0.6), C["R"][c][s]["implied"])
    b = second(c)
    I = RAW[c]
    mid = (I["t_lo"]["base"] + I["t_hi"]["base"]) / 2
    for k, kw in {"recession": {"stress": 1}, "roe": {"lr_shift": -0.01}, "ke": {"ke_shift": 0.01}, "up": {"dy": 0.01}, "down": {"dy": -0.01}, "avg": {"lr": I["avg"]["base"]}, "target": {"lr": mid}}.items():
        close(f"{c} shock {k}", second(c, **kw) - b, C["shocks"][c][k], 1e-5)
    for k, lr in (("ret", None), ("ret_t", mid)):
        x = search(lambda y: second(c, lr=lr, ke_shift=y), P[c], -0.04, 0.08)
        close(f"{c} return offered {k}", x + B[c]["ke"], C[k][c], 1e-5)
    for j, lo in enumerate((-0.01, 0.01)):
        close(f"{c} one point either way {lo}", second(c, lr_shift=lo), C["rng"][c][j])
    for (name, ch), row in zip(M.ROBUST, C["rob"]):
        kw = {k: (v(I[k]["base"]) if callable(v) else v[c] if isinstance(v, dict) else v) for k, v in ch.items()}
        close(f"{c} test: {name}", search(lambda x: second(c, lr=x, **kw), P[c], -0.1, 0.6), row[c], 1e-6)
    # what the price needed at each past year end: dividends of a bank that earns the same return for ever
for c in ("JPM", "BAC"):
    H = {r["year"]: r for r in M.read("history.csv") if r["company"] == c}
    mk = {r["year"]: r for r in M.read("market.csv")}
    for h in C["bar"][c]:
        m, r = mk[str(h["year"])], H[str(h["year"])]
        ke, g = float(m["treasury"]) + 1.1 * float(m["erp"]), float(m["treasury"]) - 0.01
        worth = sum((h["need"] * (1 + g / 2) - g) * float(r["tce"]) * (1 + g) ** (t - 1) / (1 + ke) ** t for t in range(1, 1500))
        close(f"{c} {h['year']} price rebuilt from the return it needed", worth, float(r["mcap"]), 1e-6)
        after = [float(H[str(y)]["rotce"]) for y in range(h["year"] + 1, h["year"] + 4) if str(y) in H]
        check(f"{c} {h['year']} return earned after", (h["next"] is None and not after) or abs(h["next"] - sum(after) / len(after)) < 1e-12)

# ---------------------------------------------------------------- 3. JavaScript
js = """const m=require(process.argv[1]),q=JSON.parse(require('fs').readFileSync(0));console.log(JSON.stringify(q.map(([b,o])=>{const r=m.run(b,o);return [r.fv,r.implied,r.ke,r.slope,r.r2027,r.hit,m.offered(b,o)]})))"""
Q = [(c, {"lr": a, "stress": st, "dy": dy, "ke_shift": w}) for c in M.COS for a in (0.05, 0.102, 0.15, 0.2, 0.27) for st in (0, 0.5, 1) for dy in (-0.02, 0, 0.0125) for w in (-0.015, 0, 0.02)]
Q += [(c, {}) for c in M.COS]
res = json.loads(subprocess.run(["node", "-e", js, os.path.join(HERE, "bank_dash.js")], input=json.dumps([(M.inputs(c), o) for c, o in Q]), capture_output=True, text=True, check=True).stdout)
for (c, o), a in zip(Q, res):
    b = M.run(c, "base", **o)
    for name, x, y in zip(("value", "return needed", "cost of equity", "slope", "2027 return", "recession"), a, (b["fair_value"], b["implied"], b["ke"], b["slope"], b["r2027"], b["hit_ps"])):
        close(f"JavaScript {name} {c} {o}", x, y, 1e-9)
    if not o:
        close(f"JavaScript return offered {c}", a[6], C["ret"][c], 1e-6)
PAGES = ["big-banks"] + [K.STEM[c] for c in M.COS]
for stem in PAGES:
    D = json.loads(re.search(r'id="bank-data">(.*?)</script>', open(os.path.join(REPO, stem + ".html")).read())[1])
    for c in M.COS:
        check(f"{stem}: inputs printed in the page are the model's ({c})", {k: v for k, v in D[c].items() if k not in ("name", "now")} == M.inputs(c) and D[c]["now"] == C["ytd"][c]["rotce"])

# ---------------------------------------------------------------- 2. Excel in all three cases
import build_model as BM  # noqa: E402
tmp = tempfile.mkdtemp()
_, ROWS, R2 = BM.build(os.path.join(tmp, "map.xlsx"))
BOOK = os.path.join(HERE, "big_banks_model.xlsx")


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
KEYS = {"pretax": "pretax", "common": "common", "eps": "eps2027", "ke": "ke", "target": "target", "lr": "lr", "tce": "tce0", "begin": "begin", "path": "path", "earn": "earn", "extra": "extra", "df": "df", "pv": "pv", "tv": "pv_tv",
        "spare": "spare", "hit": "hit", "eq": "equity", "fv": "fair_value", "up": "upside", "hps": "hit_ps", "ptbv": "ptbv", "slope": "slope", "imp": "implied"}
for s, wb in books.items():
    case = "base" if s == "as shipped" else s
    for c in M.COS:
        o, ws = C["R"][c][case], wb[M.NAMES[c]]
        for k, mk_ in KEYS.items():
            vals = o[mk_] if isinstance(o[mk_], dict) else {2027: o[mk_]}
            for y, v in vals.items():
                x = ws[f"{BM.YC[y]}{ROWS[c][k]}"].value
                check(f"Excel {s} {c} {k} {y}", isinstance(x, (int, float)) and abs(x - v) <= 1e-7 * max(1, abs(v)), f"{x} vs {v}")
        for i, dk in enumerate(BM.KES):
            for j, p in enumerate(BM.ROES):
                close(f"Excel {s} {c} grid {p} {dk}", ws.cell(ROWS[c]["grid"] + i, 3 + j).value, M.run(c, case, lr=p, ke_shift=dk)["fair_value"])
    close(f"Excel {s} R squared of the nine bank line", wb["Peer line"][f"F{R2}"].value, C["peers"]["r2"])
    bad = [f"{w.title}!{x.coordinate}" for w in wb for r in w.iter_rows() for x in r if isinstance(x.value, str) and x.value.startswith("#")]
    check(f"Excel {s} has no errors", not bad, bad[:5])
shutil.rmtree(tmp, ignore_errors=True)

# ---------------------------------------------------------------- 4. the findings
T = {c: B[c]["target"] for c in M.COS}
others = ("BAC", "WFC", "C")
for r in C["rob"]:
    gap = {c: r[c] - T[c] for c in M.COS}
    check(f"JPMorgan asks the most against its target: {r['name']}", gap["JPM"] > max(gap[c] for c in others))
    check(f"The other three need less than their targets: {r['name']}", all(gap[c] < 0 for c in others))
check("JPMorgan above its target in all but one test, the industry beta", [r["name"] for r in C["rob"] if r["JPM"] <= T["JPM"]] == ["Industry beta of 0.76"])
check("JPMorgan's price needs more than its target, its average and its long run", B["JPM"]["implied"] > max(T["JPM"], B["JPM"]["I"]["avg"], B["JPM"]["lr"]))
check("The other three need less than the low end of their targets", all(B[c]["implied"] < B[c]["I"]["t_lo"] for c in others))
check("JPMorgan beat every past bar, Bank of America all but one", C["beat"]["JPM"] == (9, 9) and C["beat"]["BAC"] == (8, 9))
jb = [h["need"] for h in C["bar"]["JPM"]]
check("No past year end needed as much as today", max(jb) < B["JPM"]["implied"])
check("Only one full year at today's needed return before 2023", sum(1 for h in C["hist"]["JPM"] if h["year"] < 2023 and h["rotce"] >= B["JPM"]["implied"]) == 1)
check("Bank of America's price needs its ten year average", abs(B["BAC"]["implied"] - B["BAC"]["I"]["avg"]) < 0.003)
check("Citigroup's price needs about its cost of equity", abs(B["C"]["implied"] - B["C"]["ke"]) < 0.003)
check("Wells Fargo's base value is within 5% of the price", abs(B["WFC"]["upside"]) < 0.05)
hit = {c: B[c]["hit_ps"] / P[c] for c in M.COS}
check("The recession costs JPMorgan the least and the others close to 30%", hit["JPM"] < 0.2 and all(0.27 < hit[c] < 0.32 for c in others))
check("Citigroup is the most sensitive to the long run return", max(M.COS, key=lambda c: B[c]["slope"] / P[c]) == "C")
check("Wells Fargo loses the most before tax in the Fed test", min(M.COS, key=lambda c: C["stress"][c]["pretax"]) == "WFC")
check("Wells Fargo has the thinnest capital", min(M.COS, key=lambda c: B[c]["I"]["cet1"]) == "WFC")
check("Higher rates lower the value of all four", all(C["shocks"][c]["up"] < 0 for c in M.COS))
check("At its own target JPMorgan offers less than the cost of equity", C["ret_t"]["JPM"] < B["JPM"]["ke"] and all(C["ret_t"][c] > B[c]["ke"] for c in others))
check("The bear and bull cases contain the price at all four", all(C["R"][c]["bear"]["fair_value"] < P[c] < C["R"][c]["bull"]["fair_value"] for c in M.COS))

# ---------------------------------------------------------------- 5. reported data
for c in M.COS:
    y, seg = C["ytd"][c], C["seg"][c]
    close(f"{c} segments add to nine month net income", sum(v[1] for v in seg.values()), y["ni"], 1e-9)
    roe = (y["ni"] - y["pref"]) / 0.75 / B[c]["tce0"]
    check(f"{c} nine month return agrees with profit over tangible equity", abs(roe - y["rotce"]) < 0.015, f"{roe:.3f} vs {y['rotce']}")
    for h in C["hist"][c]:
        # Wells Fargo had a tax credit in 2020, so its profit was above its profit before tax
        check(f"{c} {h['year']:.0f} revenue, costs and provisions leave a profit near the reported one", h["prov"] == "" or (c, h["year"]) == ("WFC", 2020) or 0.6 < h["ni"] / (h["rev"] - h["exp"] - h["prov"]) < 1.05, h["ni"])
    avg = sum(h["rotce"] for h in C["hist"][c]) / 10
    check(f"{c} ten year average return", len(C["hist"][c]) == 10 and abs(avg - B[c]["I"]["avg"]) < 0.0006, avg)
    st = C["stress"][c]
    check(f"{c} stress result adds up", abs(st["ppnr"] - st["provisions"] - st["trading"] - st["other"] - st["pretax"]) <= 250 and st["pretax"] == B[c]["I"]["fed_pretax"])
    check(f"{c} the 2027 profit is within a quarter of this year's yearly rate", abs(B[c]["common"] / ((y["ni"] - y["pref"]) / 0.75) - 1) < 0.25)
import statistics  # noqa: E402
pt = list(C["peers"]["pts"].values())
xs, ys = [p["roe"] for p in pt], [p["pb"] for p in pt]
lin = statistics.linear_regression(xs, ys)
close("Nine bank line, slope", lin.slope, C["peers"]["b"], 1e-9)
close("Nine bank line, fit", statistics.correlation(xs, ys) ** 2, C["peers"]["r2"], 1e-9)
for leave in range(len(pt)):  # the line does not hang on one bank
    a_, b_ = xs[:leave] + xs[leave + 1:], ys[:leave] + ys[leave + 1:]
    check(f"Nine bank line holds without {pt[leave]['name']}", statistics.correlation(a_, b_) ** 2 > 0.9)

# ---------------------------------------------------------------- 6. every printed number traced
lib = module("lib", "projects", "equity-research", "reports", "lib.py")
sys.modules["lib"] = lib
allowed = module("er_checks_reports", "projects", "equity-research", "reports", "checks_reports.py").allowed


def trace(name, text, reg):
    known = set()
    for test, _ in M.ROBUST:  # the test names printed in the chart
        known.update(lib.text_numbers(test))
    for k in json.load(open(reg)):
        known.update(lib.text_numbers("<p>" + k + "</p>"))
    bad = sorted({t for t in lib.text_numbers(text) if t not in known and t.lstrip("+-") not in known and not allowed(t)})
    check(f"{name}: every number is traced", not bad, bad[:20])


for stem in PAGES:
    h = open(os.path.join(REPO, stem + ".html"), encoding="utf-8").read()
    main = re.sub(r"<script.*?</script>", " ", h.split('<main id="main">', 1)[1].split("</main>", 1)[0], flags=re.S)
    trace(stem, main, os.path.join(HERE, "site", "out", stem + ".numbers.json"))
    ids = re.findall(r'\bid="([^"]+)"', h)
    check(f"{stem}: ids are unique", len(ids) == len(set(ids)), [i for i in ids if ids.count(i) > 1])
    check(f"{stem}: states the neutral format", "not a rating" in h)
    check(f"{stem}: return board present", "data-bank=" in h and "bank_dash.js" in h)
for c in M.COS:
    stem = K.FILE[c] + "-research-report"
    t = subprocess.run(["pdftotext", "-layout", os.path.join(HERE, "docs", stem + ".pdf"), "-"], capture_output=True, text=True, check=True).stdout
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
