"""Independent checks for nextera-dominion.html.

    python3 data/build_inputs.py && python3 build_model.py && python3 site/build_page.py && python3 checks.py

1. The deal rebuilt from each shareholder's side, without the model's formulas, and every break even fed back in.
2. The companies' own pro forma accounts for 2025, reproduced from the same share count and adjustments.
3. The Excel model recalculated by LibreOffice in all three cases, against model.py line by line.
4. The page's JavaScript model, run in Node over a grid of settings, against model.py.
5. Findings: each headline sentence is true in the data and holds in the tests it claims to hold in.
6. Every number on the page is a model output or a registered, sourced figure.
"""
import csv, importlib.util, itertools, json, math, os, re, shutil, subprocess, sys, tempfile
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


def close(label, a, b, tol=1e-8):
    check(label, isinstance(a, (int, float)) and abs(a - b) <= tol * max(1, abs(b)), f"{a} vs {b}")


def module(name, *path):
    s = importlib.util.spec_from_file_location(name, os.path.join(REPO, *path))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


# ---------------------------------------------------------------- 1. the deal from each shareholder's side
RAW = {r["key"]: {c: float(r[c]) for c in M.CASES} for r in csv.DictReader(open(os.path.join(HERE, "data", "inputs.csv")))}


def second(case, **chg):
    """Month by month cash, and one pot of value shared out, instead of the model's yearly formulas."""
    g = lambda k: chg.get(k, RAW[k][case])  # noqa: E731
    dominion = g("d_ni_2027") / g("d_eps_2027")
    issued = dominion * g("ratio") + g("extra_sh")
    keep = 1 - g("tax")
    owed, out = g("cash") + g("costs") - g("costs_tax"), {}
    for k, y in enumerate(M.YEARS):
        interest = paid = 0.0
        for month in range(12):
            bill = keep * g("credits") / (12 * g("credit_years")) if 12 * k + month < 12 * g("credit_years") else 0.0
            interest += (owed + bill / 2) * g("rate") / 12 * keep   # middle of the month
            owed += bill
            paid += bill
        profit = g(f"nee_ni_{y}") + g(f"d_ni_{y}") * g("d_real") + g("savings") * keep - interest
        owners = g(f"nee_sh_{y}") + issued
        alone = g(f"nee_ni_{y}") / g(f"nee_sh_{y}")
        out[y] = ((profit / owners - alone) / alone, ((profit - paid) / owners - alone) / alone)
    # one pot: what the market paid for each company's 2028 earnings, less cash that leaves, shared by all owners
    nee_pot = g("nee_price") * g("nee_sh_2028")
    d_profit = g("d_ni_2028") * g("d_real")
    d_pot = g("d_price") * dominion if "d_pe" not in chg else chg["d_pe"] * d_profit
    per_dollar = (nee_pot + d_pot) / (g("nee_ni_2028") + d_profit)
    leaves = g("cash") + g("costs") - g("costs_tax") + g("credits") * keep
    pot = nee_pot + d_pot + per_dollar * g("savings") * keep - leaves
    out["value"] = pot / (g("nee_sh_2028") + issued)
    return out


GRID = [dict(zip(("ratio", "savings", "credits", "credit_years"), v)) for v in itertools.product((0.7, 0.8138, 0.95), (0, 1100), (0, 2250, 5470), (2, 4))]
for c in M.CASES:
    for kw in GRID:
        a, b = second(c, **kw), M.run(c, **kw)
        for y in M.YEARS:
            close(f"{c} {kw} {y} before credits", a[y][0], b["acc_adj"][y])
            close(f"{c} {kw} {y} after credits", a[y][1], b["acc_all"][y])
        close(f"{c} {kw} value", a["value"], b["value"])
    for pe in (13, 18, 22):
        close(f"{c} value with Dominion at {pe}x", second(c, d_pe=pe, savings=500)["value"], M.run(c, d_pe=pe, savings=500)["value"])
    for kw in ({}, {"savings": 400}, M.GOV):
        o = M.run(c, **kw)
        P = o["I"]["nee_price"]
        close(f"{c} {kw} break even P/E gives the price back", second(c, **{**kw, "d_pe": o["even_d_pe"]})["value"], P)
        close(f"{c} {kw} break even savings give the price back", second(c, **{**kw, "savings": o["even_savings"]})["value"], P)
        close(f"{c} {kw} break even ratio leaves 2028 EPS unchanged", second(c, **{**kw, "ratio": o["ratio_even"]})[2028][0], 0)
o = M.run()
I = o["I"]
nee, dom = (o["value"] - I["nee_price"]) * I["nee_sh_2028"], (o["d_value"] - I["d_price"]) * o["d_sh"]
cash_gap = I["cash_ps"] * o["d_sh"] - I["cash"]   # cash per share is fixed on the 14 May count
close("What NextEra's holders lose is what the others gain", -nee, dom + I["credits"] * 0.75 + I["costs"] - I["costs_tax"] - cash_gap, 1e-9)

# ---------------------------------------------------------------- 2. against the companies' own pro forma accounts
adj = -500 - 1125 + 129 - 151 + 750   # deal costs, one year of credits, contracts, pensions, tax (notes 4C, 4F, 4J, 4L, 4H and 4M)
close("Pro forma adjustments add to the proxy's 897", adj, -897)
check("Pro forma EPS is the proxy's $3.19", round((6835 + 3012 + adj) / (2070.6 + RAW["new_sh_proxy"]["base"]), 2) == 3.19)
check("The proxy's credits are $2.25bn over two years", RAW["credits"]["base"] / RAW["credit_years"]["base"] == 1125)
check("Purchase price ties to the proxy", abs(731.1 * 84.84 + 360 - 62387) < 1)
close("Goodwill ties to the proxy", 62387 - 24514, 37873)
check("Purchase price allocation adds up", 9039 + 80380 + 8544 + 8956 + 7610 - (12694 + 45052 + 9146 + 8282 + 7415 + 2865) - 4561 == 24514)
check("The offer is the proxy's $76.38", round(o["offer"], 2) == 76.38)
check("The premium without cash is the proxy's 23.1%", round(I["ratio"] * I["nee_price"] / I["d_price"] - 1, 3) == 0.231)
own = 2085.978 / (2085.978 + 0.8138 * 879.5)
check("Ownership is about the proxy's 74.5%", abs(own - 0.745) < 0.002, own)
check("The forecasts are the proxy's", [RAW[f"d_ni_{y}"]["base"] for y in M.YEARS] == [3709, 4061, 4547] and [RAW[f"nee_ni_{y}"]["company"] for y in M.YEARS] == [10422, 11522, 12680])
N = module("nee_engine", "projects", "equity-research", "nextera", "model.py").results()
for c, s in (("cautious", "bear"), ("base", "base")):
    for y in M.YEARS:
        close(f"NextEra alone {c} {y} is the NextEra report's", RAW[f"nee_ni_{y}"][c] / RAW[f"nee_sh_{y}"][c], N[s]["eps"][y], 1e-6)

# ---------------------------------------------------------------- 4. JavaScript
js = "const m=require(process.argv[1]),q=JSON.parse(require('fs').readFileSync(0));console.log(JSON.stringify(q.map(([b,o])=>m.run(b,o))))"
Q = [(c, {**kw, **pe}) for c in M.CASES for kw in GRID for pe in ({}, {"d_pe": 14}, {"d_pe": 20.5})]
res = json.loads(subprocess.run(["node", "-e", js, os.path.join(HERE, "deal_dash.js")], input=json.dumps([(M.inputs(c), kw) for c, kw in Q]), capture_output=True, text=True, check=True).stdout)
for (c, kw), a in zip(Q, res):
    b = M.run(c, **kw)
    for y in M.YEARS:
        close(f"JavaScript {c} {kw} {y}", a["adj"][str(y)], b["acc_adj"][y])
        close(f"JavaScript after credits {c} {kw} {y}", a["all"][str(y)], b["acc_all"][y])
    for k, mk in (("value", "value"), ("effect", "effect"), ("dValue", "d_value"), ("dEffect", "d_effect"), ("evenPe", "even_d_pe"), ("evenSave", "even_savings"), ("ratioEven", "ratio_even")):
        close(f"JavaScript {k} {c} {kw}", a[k], b[mk])
html = open(os.path.join(REPO, "nextera-dominion.html"), encoding="utf-8").read()
D = json.loads(re.search(r'id="deal-data">(.*?)</script>', html)[1])
check("Inputs printed in the page are the model's", D["base"] == M.inputs() and D["gov"] == M.GOV)

# ---------------------------------------------------------------- 3. Excel in all three cases
import build_model as BM  # noqa: E402
tmp = tempfile.mkdtemp()
DA, EA, VA = BM.build(os.path.join(tmp, "map.xlsx"))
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
    books = dict(zip(M.CASES, ex.map(recalc, (1, 2, 3))))
books["as shipped"] = load_workbook(BOOK, data_only=True)
for s, wb in books.items():
    case = "base" if s == "as shipped" else s
    o = M.run(case)
    dv, ev, vv = wb["Deal"], wb["EPS"], wb["Value"]
    for k in ("d_sh", "new_sh", "offer", "premium", "d_eps", "pe_nee", "pe_d", "pe_offer", "one_off"):
        close(f"Excel {s} {k}", dv[f"C{DA[k]}"].value, o[k])
    for k in ("eps0", "d_ni", "credit", "fund", "ni_adj", "sh", "eps_adj", "eps_all", "acc_adj", "acc_all"):
        for y in M.YEARS:
            close(f"Excel {s} {k} {y}", ev[f"{BM.COL[y]}{EA[k]}"].value, o[k][y])
    close(f"Excel {s} highest ratio", ev[f"C{EA['ratio_even']}"].value, o["ratio_even"])
    for k, mk in {"d_pe": "d_pe", "mix": "pe_mix", "value": "value", "effect": "effect", "d_value": "d_value", "d_effect": "d_effect", "gap": "gap", "even_pe": "even_d_pe", "even_save": "even_savings", "even_lift": "even_eps_lift", "d_eps_get": "d_eps_get", "d_div_get": "d_div_get"}.items():
        close(f"Excel {s} {k}", vv[f"C{VA[k]}"].value, o[mk])
    close(f"Excel {s} years of faster growth", vv[f"C{VA['years']}"].value, M.years_to(o["even_eps_lift"]))
    ws = wb["Sensitivity"]
    for i, r in enumerate(BM.GR):
        for j, sv in enumerate(BM.GS):
            close(f"Excel {s} grid 1 {r} {sv}", ws.cell(6 + i, 2 + j).value, M.run(case, ratio=r, savings=sv)["acc_adj"][2028])
    for i, p in enumerate(BM.GP):
        for j, sv in enumerate(BM.GS):
            close(f"Excel {s} grid 2 {p} {sv}", ws.cell(15 + i, 2 + j).value, M.run(case, d_pe=p, savings=sv)["effect"])
    bad = [f"{w.title}!{x.coordinate}" for w in wb for r in w.iter_rows() for x in r if isinstance(x.value, str) and x.value.startswith("#")]
    check(f"Excel {s} has no errors", not bad, bad[:5])
shutil.rmtree(tmp, ignore_errors=True)

# ---------------------------------------------------------------- 5. the findings
o = M.run()
T = {nm: M.run(c, **kw) for nm, c, kw in M.tests()}
check("Before credits the deal adds to EPS in every test and year", all(t["acc_adj"][y] > 0 for t in T.values() for y in M.YEARS))
check("After credits it subtracts in 2028 in every test with credits", all(t["acc_all"][2028] < 0 for nm, t in T.items() if nm != "No bill credits at all"))
check("In the base case the credits are over by 2030 and EPS is up", o["credit"][2030] == 0 and o["acc_all"][2030] > 0)
check("The offer is cheaper than NextEra and dearer than Dominion", o["pe_d"] < o["pe_offer"] < o["pe_nee"])
check("The first proposal of 0.87 would also have added to EPS", 0.8138 < 0.87 < o["ratio_even"])
check("A NextEra share is worth less in every test", all(t["effect"] < -0.04 for t in T.values()))
check("A Dominion holder gains in every test", all(t["d_effect"] > 0.1 for t in T.values()))
check("Break even needs a P/E above the offer and below NextEra's", o["pe_offer"] < o["even_d_pe"] < o["pe_nee"])
check("Needed savings stay near $1bn or more in every test", all(t["even_savings"] > 950 for t in T.values()))
yrs = math.log(1 + o["even_eps_lift"]) / math.log(1.09 / 1.08)
check("Nine years of faster growth are needed, so 2034", 8 < yrs <= 9 and "would get there by 2034" in html)
check("The first day fall is $93.36 to $89.04", round(1 - 89.04 / I["nee_price"], 3) == 0.046)

# ---------------------------------------------------------------- 6. every printed number traced
lib = module("lib", "projects", "equity-research", "reports", "lib.py")
sys.modules["lib"] = lib
allowed = module("er_checks_reports", "projects", "equity-research", "reports", "checks_reports.py").allowed
main = re.sub(r"<script.*?</script>", " ", html.split('<main id="main">', 1)[1].split("</main>", 1)[0], flags=re.S)
known = set()
for k in json.load(open(os.path.join(HERE, "site", "out", "nextera-dominion.numbers.json"))):
    known.update(lib.text_numbers("<p>" + k + "</p>"))
bad = sorted({t for t in lib.text_numbers(main) if t not in known and t.lstrip("+-") not in known and not allowed(t)})
check("Every number on the page is traced", not bad, bad[:20])
ids = re.findall(r'\bid="([^"]+)"', html)
check("Ids are unique", len(ids) == len(set(ids)))
check("Says the deal is pending and gives no rating", "The deal is pending" in html and "no rating" in html)
card = open(os.path.join(REPO, "projects.html"), encoding="utf-8").read()
check("The Projects card prints the page's figures", f"adds {o['acc_adj'][2028]:.1%} to 2028" in card and f"worth {-o['effect']:.1%} less" in card)

print(f"{n - len(fails)} of {n} checks passed")
if fails:
    sys.exit(1)
print("All checks tie.")
