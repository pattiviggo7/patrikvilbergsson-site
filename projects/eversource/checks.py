"""Independent checks for the Eversource thesis memo (eversource.html).

    python3 build_model.py && python3 checks.py

1. Recomputes every headline number straight from the CSVs in data/, in plain Python with no
   code shared with the workbook, and compares it with the recalculated Excel model.
2. Tests the filings against accounting identities (income statement, cash flow, balance sheet,
   segment sums, capital plan sums).
3. Runs the page's fair value explorer (explorer.js) in Node at the three scenarios and
   compares it with Python.
4. Robustness: the peer comparison and the fair value under other reasonable choices.
5. Writes the Python values into the Check figures tab and confirms every row says Ties.

Needs LibreOffice (soffice) to recalculate the workbook, and Node for step 3.
Ends with "All checks tie." or exits with an error.
"""
from pathlib import Path
from statistics import median, mean
import csv
import json
import shutil
import subprocess
import sys
import tempfile

from openpyxl import load_workbook

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
XLSX = HERE / "eversource_model.xlsx"
fails = []


def rows(name):
    with open(DATA / name) as fh:
        return list(csv.DictReader(fh))


def check(label, ours, theirs, tol=5e-4):
    ok = abs(ours - theirs) <= tol * max(1.0, abs(theirs))
    if not ok:
        fails.append(label)
    print(f"{'OK  ' if ok else 'FAIL'} {label:<58} python={ours:>16,.4f} other={theirs:>16,.4f}")


def recalc(path):
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        sys.exit("LibreOffice (soffice) is needed to recalculate the workbook")
    out = Path(tempfile.mkdtemp())
    subprocess.run([soffice, "--headless", "--calc", "--convert-to", "xlsx", "--outdir", str(out), str(path)],
                   check=True, capture_output=True)
    return load_workbook(out / path.name, data_only=True)


# ------------------------------------------------------------------ inputs
mi = {r["key"]: float(r["value"]) for r in rows("market_inputs.csv")}
fa = {r["key"]: {y: float(r[f"y{y}"]) for y in (2023, 2024, 2025)} for r in rows("filings_annual.csv")}
bs = {r["key"]: float(r["dec2025"]) for r in rows("balance_2025.csv")}
seg = {r["period"]: r for r in rows("segment_eps.csv")}
capex = {int(r["year"]): r for r in rows("capex_plan.csv")}
rb = {int(r["year"]): float(r["rate_base_bn"]) for r in rows("rate_base.csv")}
peers = rows("peers.csv")
guid = rows("guidance.csv")
quarters = rows("quarterly_2026.csv")

shares = mi["shares_dil_q3"]
after_tax = 1 - mi["tax_rate"] / 100
ferc_eps = mi["ferc_100bp"] / shares
ct_precedent = (mi["clp_2018_requested"] - mi["clp_2018_cut"]) / mi["clp_2018_requested"]
refund_ps = mi["ferc_refund"] * after_tax / shares
beta = 0.67 * mi["beta_raw"] + 0.33
coe = (mi["rf"] + beta * mi["erp"]) / 100

PY = {}

# ------------------------------------------------------------------ 1. headline numbers
PY["Rate base CAGR 2024-2030"] = (rb[2030] / rb[2024]) ** (1 / 6) - 1
PY["Rate base CAGR 2025-2030"] = g_rb = (rb[2030] / rb[2025]) ** (1 / 5) - 1
plan = sum(float(capex[y]["total"]) for y in range(2026, 2031))
PY["2026-2030 capital plan (USD M)"] = plan
PY["Capex CAGR 2025-2030"] = (float(capex[2030]["total"]) / float(capex[2025]["total"])) ** (1 / 5) - 1

new_sh = (mi["equity_low"] + mi["equity_high"]) / 2 / mi["price_now"] + mi["drip_half"] * 2 * 5
dil = (1 + new_sh / shares) ** (1 / 5) - 1
PY["Share count growth a year"] = dil
PY["EPS growth if returns constant"] = eps_const = (1 + g_rb) / (1 + dil) - 1
PY["Leak at the 6% midpoint"] = eps_const - 0.06
PY["Earnings growth needed for 7% minus rate base growth"] = 1.07 * (1 + dil) - 1 - g_rb

mids = [(float(g["low"]) + float(g["high"])) / 2 for g in guid]
PY["2026 guidance midpoint cut, Feb to Nov (USD)"] = mids[-1] - mids[0]
PY["2026 guidance midpoint cut (%)"] = (mids[-1] - mids[0]) / mids[0]
PY["FERC 100 bp effect per share (USD)"] = ferc_eps
PY["Parent and Other drag change, 9M (USD)"] = float(seg["9M2026"]["parent"]) - float(seg["9M2025"]["parent"])
nine = sum(float(q["non_gaap_eps"]) for q in quarters)
PY["9M 2026 non-GAAP EPS (USD)"] = nine
PY["Implied Q4 2026 EPS at midpoint (USD)"] = mi["guid_mid"] - nine

for y in (2025, 2024, 2023):
    PY[f"Free cash flow {y} (USD 000)"] = fa["cfo"][y] + fa["capex"][y]
PY["Offshore wind losses 2023-2025 (USD 000)"] = sum(fa["osw"].values())
PY["Interest cover 2025 (x)"] = fa["opinc"][2025] / fa["int"][2025]
debt = bs["notes"] + bs["ltd_cur"] + bs["rrb_cur"] + bs["ltd"] + bs["rrb"]
PY["Debt to capital Dec 2025"] = debt / (debt + bs["equity"])
PY["Book value per share Dec 2025 (USD)"] = bvps = bs["equity"] / (bs["shares_out"] / 1000)
liabs = bs["cur_liab"] + bs["def_liab"] + bs["ltd"] + bs["rrb"] + bs["nci"] + bs["equity"]
PY["Balance sheet identity Dec 2025 (USD 000)"] = bs["total_assets"] - bs["total_lc"]


def comps(table, growth=None, stat=median, basis="fwd"):
    out = {}
    for p in table:
        eps26 = (float(p["eps_2026_low"]) + float(p["eps_2026_high"])) / 2
        g = growth[p["ticker"]] if growth else (float(p["growth_low"]) + float(p["growth_high"])) / 200
        eps27 = eps26 * (1 + g)
        pe = float(p["price_2026_10_23"]) / (eps27 if basis == "fwd" else eps26)
        out[p["ticker"]] = {"pe": pe, "g": g, "peg": pe / (g * 100)}
    others = [v for k, v in out.items() if k != "ES"]
    return out, stat([v["pe"] for v in others]), stat([v["peg"] for v in others])


cmp_, med_pe, med_peg = comps(peers)
PY["ES P/E 2027E on 23 Oct 2026"] = cmp_["ES"]["pe"]
PY["Peer median P/E 2027E"] = med_pe
PY["ES discount to peer median P/E 2027E"] = cmp_["ES"]["pe"] / med_pe - 1
PY["Peer median P/E-to-growth"] = med_peg
PY["ES P/E-to-growth"] = cmp_["ES"]["peg"]
PY["Cost of equity, base"] = coe
PY["CL&P 2018 share granted"] = ct_precedent
PY["Refund per share, after tax (USD)"] = refund_ps

SCEN = {
    "Bear": dict(g=0.05, ferc_bp=0, ct=0.30, refund_p=1.0, coe_adj=0.005, gt=0.03, w=0.5),
    "Base": dict(g=0.06, ferc_bp=0, ct=ct_precedent, refund_p=0.5, coe_adj=0.0, gt=0.035, w=0.5),
    "Bull": dict(g=0.07, ferc_bp=100, ct=0.70, refund_p=0.0, coe_adj=-0.005, gt=0.04, w=0.5),
}


def value(sc, peg=med_peg):
    eps = (mi["guid_mid"] * (1 + sc["g"]) + sc["ferc_bp"] / 100 * ferc_eps
           + (sc["ct"] - ct_precedent) * mi["clp_deficiency"] * after_tax / shares)
    rel = peg * sc["g"] * 100 * eps
    r = coe + sc["coe_adj"]
    # dividend discount model written as an explicit cash flow list
    flows = [mi["dividend_annual"] * (1 + sc["g"]) ** t for t in range(5)]
    terminal = flows[-1] * (1 + sc["gt"]) / (r - sc["gt"])
    flows[-1] += terminal
    ddm = sum(f / (1 + r) ** (t + 1) for t, f in enumerate(flows))
    fair = sc["w"] * rel + (1 - sc["w"]) * ddm - sc["refund_p"] * refund_ps
    return {"eps": eps, "rel": rel, "ddm": ddm, "fv": fair, "vs": fair / mi["price_now"] - 1}


VAL = {k: value(v) for k, v in SCEN.items()}
PY["EPS growth implied by the current price"] = mi["price_now"] / VAL["Base"]["eps"] / med_peg / 100
for k, v in VAL.items():
    PY[f"2027E EPS, {k}"] = v["eps"]
    PY[f"Relative value, {k}"] = v["rel"]
    PY[f"Dividend discount value, {k}"] = v["ddm"]
    PY[f"Estimated fair value, {k}"] = v["fv"]
    PY[f"Versus current price, {k}"] = v["vs"]

print("1. Excel model versus Python")
wb = recalc(XLSX)
ck = wb["Check figures"]
excel = {}
for r in range(5, ck.max_row + 1):
    label = ck.cell(r, 1).value
    if label:
        excel[label] = (r, ck.cell(r, 2).value)
missing = set(PY) ^ set(excel)
if missing:
    sys.exit(f"check lists differ: {sorted(missing)}")
for label, (r, xv) in excel.items():
    check(label, PY[label], float(xv))

# ------------------------------------------------------------------ 2. identities
print("\n2. Accounting identities and source totals")
for y in (2023, 2024, 2025):
    check(f"Revenue - opex = operating income {y}", fa["rev"][y] - fa["opex"][y], fa["opinc"][y], 1e-9)
    opex = sum(fa[k][y] for k in ("purch", "om", "dep", "amort", "ee", "taxother", "aqloss"))
    check(f"Operating expense lines sum {y}", opex, fa["opex"][y], 1e-9)
    pre = fa["opinc"][y] - fa["int"][y] - fa["osw"][y] + fa["othinc"][y]
    check(f"Pre tax income rebuilt {y}", pre, fa["pretax"][y], 1e-9)
    check(f"Net income rebuilt {y}", fa["pretax"][y] - fa["tax"][y], fa["ni"][y], 1e-9)
    check(f"CFO + CFI + CFF = change in cash {y}", fa["cfo"][y] + fa["cfi"][y] + fa["cff"][y], fa["netcash"][y], 1e-9)
check("Liabilities and capitalization rebuilt Dec 2025", liabs, bs["total_lc"], 1e-9)
check("Assets rebuilt Dec 2025", bs["cur_assets"] + bs["ppe"] + bs["def_assets"], bs["total_assets"], 1e-9)
for p, r in seg.items():
    parts = sum(float(r[k]) for k in ("transmission", "distribution", "gas", "water", "parent"))
    check(f"Segment EPS sum {p}", parts, float(r["total"]), 1e-9)
check("9M 2026 EPS: quarters vs segment table", nine, float(seg["9M2026"]["total"]), 1e-9)
for y, r in capex.items():
    parts = sum(float(r[k]) for k in ("transmission", "distribution", "gas", "it_facilities"))
    check(f"Capital plan segments sum {y}", parts, float(r["total"]), 1e-9)
check("Capital plan rounds to the reported USD 26.5B", round(plan / 1000, 1), 26.5, 1e-9)
check("Rate base CAGR rounds to the reported 8.3%", round(PY["Rate base CAGR 2024-2030"] * 100, 1), 8.3, 1e-9)
check("Dividend yield at 72.52 rounds to the reported 4.3%", round(mi["dividend_annual"] / mi["price_now"] * 100, 1), 4.3, 1e-9)
check("Base 2027E EPS vs consensus 4.95 (within 1 cent)", round(VAL["Base"]["eps"], 2), mi["consensus_2027"], 0.003)

# ------------------------------------------------------------------ 3. page JavaScript
print("\n3. Fair value explorer (explorer.js) in Node versus Python")
node = shutil.which("node")
if not node:
    sys.exit("node is needed to run the page's JavaScript")
js = HERE / "explorer.js"
script = (f"const m=require({json.dumps(str(js))});"
          "const out={};for(const k of ['Bear','Base','Bull']){out[k]=m.compute(m.SCENARIOS[k]);}"
          "out.inputs=m.INPUTS;console.log(JSON.stringify(out));")
res = json.loads(subprocess.run([node, "-e", script], check=True, capture_output=True, text=True).stdout)
for k in ("Bear", "Base", "Bull"):
    for f in ("eps", "rel", "ddm", "fv"):
        check(f"Page {f} {k}", VAL[k][f], res[k][f], 1e-9)
check("Page peer median P/E-to-growth", med_peg, res["inputs"]["peerPeg"], 1e-9)

# ------------------------------------------------------------------ 4. robustness
print("\n4. Robustness (printed, used in the write up)")
_, mean_pe, mean_peg = comps(peers, stat=mean)
print(f"   ES discount to peer MEAN forward P/E: {cmp_['ES']['pe'] / mean_pe - 1:.1%}; ES P/E-to-growth {cmp_['ES']['peg']:.2f} vs mean {mean_peg:.2f}")
_, m26, peg26 = comps(peers, basis="cur")
es26 = float(peers[0]["price_2026_10_23"]) / ((float(peers[0]["eps_2026_low"]) + float(peers[0]["eps_2026_high"])) / 2)
print(f"   On 2026 P/E instead: ES {es26:.2f}x vs peer median {m26:.2f}x ({es26 / m26 - 1:.1%})")
for drop in ("ED", "PEG", "EXC", "PPL", "FE"):
    sub = [p for p in peers if p["ticker"] != drop]
    c2, mp, mg = comps(sub)
    print(f"   Without {drop}: ES discount {c2['ES']['pe'] / mp - 1:.1%}; ES P/E-to-growth {c2['ES']['peg']:.2f} vs median {mg:.2f}")
qual = {"ES": 0.06, "ED": 0.065, "PEG": 0.07, "EXC": 0.07, "PPL": 0.085, "FE": 0.08}
cq, mq, gq = comps(peers, growth=qual)
print(f"   Taking peers' 'top end' wording literally (EXC 7%, FE 8%, PPL 8.5%): peer median P/E-to-growth {gq:.2f}, ES {cq['ES']['peg']:.2f}")
print(f"   Base fair value with that ratio: {value(SCEN['Base'], peg=gq)['fv']:.2f}")
for w in (1.0, 0.0):
    print(f"   Base fair value with weight {w:.0%} on relative P/E: {value(dict(SCEN['Base'], w=w))['fv']:.2f}")
bump = med_peg * (119.95 / 115.74)
print(f"   If peer multiples rose as much as Con Edison's price did to 9 Dec (+{119.95 / 115.74 - 1:.1%}): base fair value {value(SCEN['Base'], peg=bump)['fv']:.2f}")
print(f"   Base fair value with no refund probability: {value(dict(SCEN['Base'], refund_p=0))['fv']:.2f}")
print(f"   Each 10 points of the CL&P request: {0.10 * mi['clp_deficiency'] * after_tax / shares:.3f} USD of EPS")
print(f"   Upside / downside ratio at 72.52: bull {VAL['Bull']['vs']:+.1%} vs bear {VAL['Bear']['vs']:+.1%}")
print(f"   Sample note: 5 peers. Findings that rely on the peer median are indicative, not statistical.")

# ------------------------------------------------------------------ 5. write Python values and confirm
print("\n5. Writing Python values into the Check figures tab")
wbw = load_workbook(XLSX)
ws = wbw["Check figures"]
for label, (r, _) in excel.items():
    ws.cell(r, 3).value = round(PY[label], 6)
wbw.save(XLSX)
wb2 = recalc(XLSX)
status = [wb2["Check figures"].cell(r, 5).value for r, _ in excel.values()]
bad = [lbl for (lbl, _), s in zip(excel.items(), status) if s != "Ties"]
print(f"   {status.count('Ties')} of {len(status)} rows say Ties")
if bad:
    fails += [f"Excel status: {b}" for b in bad]

if fails:
    print(f"\n{len(fails)} checks failed:")
    for f in fails:
        print("  ", f)
    sys.exit(1)
print("\nAll checks tie.")
