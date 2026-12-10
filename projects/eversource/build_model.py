"""Write eversource_model.xlsx: the public inputs and a formula driven valuation model.

    python3 build_model.py && python3 checks.py

Blue cells are typed in from a public source (each row names it). Black cells are Excel
formulas. Nothing in the Fair value tab is typed. The Check figures tab compares the Excel
answer with the independent Python answer that checks.py writes in after LibreOffice has
recalculated the workbook.
"""
from pathlib import Path
import csv
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
OUT = HERE / "eversource_model.xlsx"

BLUE = Font(name="Arial", color="0000FF", size=10)
BOLD = Font(name="Arial", bold=True, size=10)
BASE = Font(name="Arial", size=10)
GREY = Font(name="Arial", size=9, color="666666")
TITLE = Font(name="Arial", bold=True, size=12)
HEAD = PatternFill("solid", fgColor="E3ECF6")
KEY = PatternFill("solid", fgColor="FFF2CC")
USD = '#,##0.00;(#,##0.00);"-"'
M1 = '#,##0.0;(#,##0.0);"-"'
N0 = '#,##0;(#,##0);"-"'
PCT = '0.0%;(0.0%);"-"'
PCT2 = '0.00%;(0.00%);"-"'
X = '0.0"x"'
X2 = '0.00"x"'


def rows(name):
    with open(DATA / name) as fh:
        return list(csv.DictReader(fh))


def put(ws, ref, value, font=BASE, fmt=None, fill=None):
    c = ws[ref]
    c.value = value
    c.font = font
    if fmt:
        c.number_format = fmt
    if fill:
        c.fill = fill
    return c


def header(ws, r, labels, start=1):
    for i, h in enumerate(labels, start):
        c = ws.cell(r, i, h)
        c.font, c.fill = BOLD, HEAD
        if i > start:
            c.alignment = Alignment(horizontal="right")


def widths(ws, spec):
    for col, w in spec.items():
        ws.column_dimensions[col].width = w


wb = Workbook()

# ------------------------------------------------------------------ README
rd = wb.active
rd.title = "README"
lines = [
    ("Eversource Energy (NYSE: ES): research thesis model", TITLE),
    ("Built for patrikvilbergsson.com. Public data only: SEC filings, company earnings releases and calls, peer earnings releases, public market prices.", BASE),
    ("Neutral analytical model. It estimates a fair value range; it is not investment advice.", BASE),
    ("", BASE),
    ("Colour code: blue = typed in from a public source (the row names it); black = Excel formula.", BASE),
    ("Tabs", BOLD),
    ("Inputs: market and company inputs with sources.", BASE),
    ("Filings: FY2023 to FY2025 statements from the FY2025 Form 10-K (thousands of USD).", BASE),
    ("Segments: segment EPS, quarterly 2026 EPS and the 2026 guidance history.", BASE),
    ("Capex and rate base: the 2026 to 2030 capital plan and the rate base path.", BASE),
    ("EPS bridge: why 7.7% rate base growth becomes 5 to 7% EPS growth.", BASE),
    ("Comps: five peers priced on one date (23 Oct 2026) against their own 2026 guidance and growth targets.", BASE),
    ("Scenarios: bear, base and bull drivers (the only assumptions in the model).", BASE),
    ("Fair value: relative P/E value, dividend discount value, refund risk and the blended fair value per scenario.", BASE),
    ("Sensitivity: dividend discount value by cost of equity and terminal growth; fair value by Connecticut outcome and FERC ROE.", BASE),
    ("Check figures: Excel versus the independent Python calculation in checks.py.", BASE),
]
for i, (t, f) in enumerate(lines, 1):
    put(rd, f"A{i}", t, f)
widths(rd, {"A": 130})

# ------------------------------------------------------------------ Inputs
inp = wb.create_sheet("Inputs")
put(inp, "A1", "Inputs (blue = typed from a public source)", TITLE)
header(inp, 3, ["key", "value", "unit", "note", "source"])
IN = {}
for r, row in enumerate(rows("market_inputs.csv"), 4):
    put(inp, f"A{r}", row["key"], BLUE)
    put(inp, f"B{r}", float(row["value"]), BLUE, "#,##0.00##")
    put(inp, f"C{r}", row["unit"], BLUE)
    put(inp, f"D{r}", row["note"], BLUE)
    put(inp, f"E{r}", row["source"], BLUE)
    IN[row["key"]] = f"Inputs!$B${r}"
r += 2
put(inp, f"A{r}", "Derived inputs", BOLD)
r += 1
derived = [
    ("beta_adj", f"=0.67*{IN['beta_raw']}+0.33", "x", "Blume adjusted beta: 0.67 x raw + 0.33"),
    ("coe_base", f"=({IN['rf']}+Inputs!$B${r}*{IN['erp']})/100", "%", "CAPM cost of equity: rf + adjusted beta x ERP"),
    ("after_tax", f"=1-{IN['tax_rate']}/100", "x", "1 minus tax rate"),
    ("ferc_eps_100bp", f"={IN['ferc_100bp']}/{IN['shares_dil_q3']}", "USD/share", "EPS effect of 100 bp of FERC base ROE"),
    ("clp_2018_share", f"=1-{IN['clp_2018_cut']}/{IN['clp_2018_requested']}", "%", "Share of the 2018 CL&P request PURA granted"),
    ("refund_ps", f"={IN['ferc_refund']}*Inputs!$B${r + 2}/{IN['shares_dil_q3']}", "USD/share", "After tax FERC refund exposure per share"),
    ("equity_mid", f"=({IN['equity_low']}+{IN['equity_high']})/2", "USD million", "Midpoint of planned common equity"),
]
for key, formula, unit, note in derived:
    put(inp, f"A{r}", key)
    fmt = PCT2 if unit == "%" else "#,##0.0000"
    put(inp, f"B{r}", formula, BASE, fmt)
    put(inp, f"C{r}", unit)
    put(inp, f"D{r}", note)
    IN[key] = f"Inputs!$B${r}"
    r += 1
widths(inp, {"A": 20, "B": 12, "C": 16, "D": 58, "E": 52})

# ------------------------------------------------------------------ Filings
fl = wb.create_sheet("Filings")
put(fl, "A1", "Eversource Energy FY2025 Form 10-K, consolidated statements (thousands of USD; EPS and DPS in USD)", TITLE)
put(fl, "A2", "Source: SEC EDGAR, accession 0001628280-26-008461, filed 17 Feb 2026 (R3 balance sheet, R5 income statement, R8 dividends, R9 cash flow).", GREY)
header(fl, 4, ["key", "line", "statement", "2023", "2024", "2025"])
FL = {}
for r, row in enumerate(rows("filings_annual.csv"), 5):
    put(fl, f"A{r}", row["key"], BLUE)
    put(fl, f"B{r}", row["line"], BLUE)
    put(fl, f"C{r}", row["statement"], BLUE)
    for col, y in zip("DEF", ("y2023", "y2024", "y2025")):
        v = float(row[y])
        put(fl, f"{col}{r}", v, BLUE, USD if abs(v) < 100 else N0)
    FL[row["key"]] = r
r += 2
put(fl, f"A{r}", "Balance sheet (thousands of USD)", BOLD)
r += 1
header(fl, r, ["key", "line", "group", "", "Dec 2024", "Dec 2025"])
BS = {}
for row in rows("balance_2025.csv"):
    r += 1
    put(fl, f"A{r}", row["key"], BLUE)
    put(fl, f"B{r}", row["line"], BLUE)
    put(fl, f"C{r}", row["group"], BLUE)
    put(fl, f"E{r}", float(row["dec2024"]), BLUE, N0)
    put(fl, f"F{r}", float(row["dec2025"]), BLUE, N0)
    BS[row["key"]] = r
r += 2
put(fl, f"A{r}", "Derived (formulas)", BOLD)
header(fl, r + 1, ["key", "line", "", "2023", "2024", "2025"])
r += 2
DER = {}


def fl_ref(key, col):
    return f"{col}{FL[key]}"


derived_rows = [
    ("fcf", "Free cash flow: operating cash flow + capex ($000)", lambda c: f"={fl_ref('cfo', c)}+{fl_ref('capex', c)}", N0),
    ("fcf_after_div", "Free cash flow after common dividends ($000)", lambda c: f"={fl_ref('cfo', c)}+{fl_ref('capex', c)}+{fl_ref('divcash', c)}", N0),
    ("int_cover", "Operating income / interest expense", lambda c: f"={fl_ref('opinc', c)}/{fl_ref('int', c)}", X2),
    ("payout", "GAAP dividend payout (DPS / diluted EPS)", lambda c: f"=IF({fl_ref('eps_dil', c)}>0,{fl_ref('dps', c)}/{fl_ref('eps_dil', c)},\"n/m\")", PCT),
    ("is_check", "Check: revenue - operating expenses - operating income", lambda c: f"={fl_ref('rev', c)}-{fl_ref('opex', c)}-{fl_ref('opinc', c)}", N0),
    ("cf_check", "Check: CFO + CFI + CFF - net change in cash", lambda c: f"={fl_ref('cfo', c)}+{fl_ref('cfi', c)}+{fl_ref('cff', c)}-{fl_ref('netcash', c)}", N0),
]
for key, label, fn, fmt in derived_rows:
    put(fl, f"A{r}", key)
    put(fl, f"B{r}", label)
    for c in "DEF":
        put(fl, f"{c}{r}", fn(c), BASE, fmt)
    DER[key] = r
    r += 1
osw_r = r
put(fl, f"A{r}", "osw_total")
put(fl, f"B{r}", "Offshore wind losses 2023 to 2025, pre tax ($000)")
put(fl, f"F{r}", f"=SUM(D{FL['osw']}:F{FL['osw']})", BASE, N0)
r += 1
debt_r = r
put(fl, f"A{r}", "debt_2025")
put(fl, f"B{r}", "Total debt Dec 2025: notes + LTD (incl. current) + rate reduction bonds ($000)")
put(fl, f"F{r}", "=" + "+".join(f"F{BS[k]}" for k in ("notes", "ltd_cur", "rrb_cur", "ltd", "rrb")), BASE, N0)
r += 1
dcap_r = r
put(fl, f"A{r}", "debt_to_cap")
put(fl, f"B{r}", "Debt / (debt + common equity), Dec 2025")
put(fl, f"F{r}", f"=F{debt_r}/(F{debt_r}+F{BS['equity']})", BASE, PCT)
r += 1
bvps_r = r
put(fl, f"A{r}", "bvps")
put(fl, f"B{r}", "Book value per share, Dec 2025 (USD)")
put(fl, f"F{r}", f"=F{BS['equity']}/(F{BS['shares_out']}/1000)", BASE, USD)
r += 1
bs_chk = r
put(fl, f"A{r}", "bs_check")
put(fl, f"B{r}", "Check: total assets - total liabilities and capitalization, Dec 2025")
put(fl, f"F{r}", f"=F{BS['total_assets']}-F{BS['total_lc']}", BASE, N0)
widths(fl, {"A": 14, "B": 62, "C": 10, "D": 14, "E": 14, "F": 14})

# ------------------------------------------------------------------ Segments
sg = wb.create_sheet("Segments")
put(sg, "A1", "Non-GAAP recurring EPS by segment (USD per share)", TITLE)
header(sg, 3, ["period", "transmission", "distribution", "gas", "water", "parent", "reported total", "sum of segments", "difference", "source"])
SG = {}
for r, row in enumerate(rows("segment_eps.csv"), 4):
    put(sg, f"A{r}", row["period"], BLUE)
    for col, k in zip("BCDEFG", ("transmission", "distribution", "gas", "water", "parent", "total")):
        put(sg, f"{col}{r}", float(row[k]), BLUE, USD)
    put(sg, f"H{r}", f"=SUM(B{r}:F{r})", BASE, USD)
    put(sg, f"I{r}", f"=ROUND(G{r}-H{r},2)", BASE, USD)
    put(sg, f"J{r}", row["source"], BLUE)
    SG[row["period"]] = r
r += 2
put(sg, f"A{r}", "Change in Parent and Other drag, 9M 2026 vs 9M 2025", BOLD)
put(sg, f"G{r}", f"=F{SG['9M2026']}-F{SG['9M2025']}", BASE, USD)
parent_chg = f"Segments!$G${r}"
r += 2
put(sg, f"A{r}", "2026 by quarter (non-GAAP EPS)", BOLD)
r += 1
header(sg, r, ["quarter", "non-GAAP EPS", "GAAP EPS", "source"])
q0 = r + 1
for row in rows("quarterly_2026.csv"):
    r += 1
    put(sg, f"A{r}", row["quarter"], BLUE)
    put(sg, f"B{r}", float(row["non_gaap_eps"]), BLUE, USD)
    put(sg, f"C{r}", float(row["gaap_eps"]), BLUE, USD)
    put(sg, f"D{r}", row["source"], BLUE)
r += 1
put(sg, f"A{r}", "9M 2026 total")
put(sg, f"B{r}", f"=SUM(B{q0}:B{r - 1})", BASE, USD)
nine_m = f"Segments!$B${r}"
r += 1
put(sg, f"A{r}", "Implied Q4 2026 at guidance midpoint")
put(sg, f"B{r}", f"={IN['guid_mid']}-B{r - 1}", BASE, USD)
implied_q4 = f"Segments!$B${r}"
r += 2
put(sg, f"A{r}", "2026 guidance history", BOLD)
r += 1
header(sg, r, ["date", "low", "high", "midpoint", "change in midpoint", "event"])
g0 = r + 1
for i, row in enumerate(rows("guidance.csv")):
    r += 1
    put(sg, f"A{r}", row["date"], BLUE)
    put(sg, f"B{r}", float(row["low"]), BLUE, USD)
    put(sg, f"C{r}", float(row["high"]), BLUE, USD)
    put(sg, f"D{r}", f"=(B{r}+C{r})/2", BASE, '0.000')
    if i:
        put(sg, f"E{r}", f"=D{r}-D{r - 1}", BASE, '0.000;(0.000)')
    put(sg, f"F{r}", row["event"], BLUE)
g_last = r
r += 1
put(sg, f"A{r}", "Cut from February to November midpoint")
put(sg, f"D{r}", f"=D{g_last}-D{g0}", BASE, '0.000;(0.000)')
put(sg, f"E{r}", f"=D{r}/D{g0}", BASE, PCT)
guid_cut = f"Segments!$D${r}"
guid_cut_pct = f"Segments!$E${r}"
r += 1
put(sg, f"A{r}", "Of which FERC ROE cut (USD 70M after tax / diluted shares)")
put(sg, f"D{r}", f"=-{IN['ferc_eps_100bp']}", BASE, '0.000;(0.000)')
widths(sg, {"A": 52, "B": 13, "C": 13, "D": 13, "E": 13, "F": 13, "G": 14, "H": 15, "I": 11, "J": 32})

# ------------------------------------------------------------------ Capex and rate base
cx = wb.create_sheet("Capex and rate base")
put(cx, "A1", "Capital plan by segment (USD million) and rate base (USD billion)", TITLE)
put(cx, "A2", "Source: Q2 2026 earnings report (capital plan); Q4 2025 and Q2 2026 earnings materials (rate base).", GREY)
header(cx, 4, ["year", "status", "transmission", "distribution", "gas", "IT and facilities", "reported total", "sum", "difference"])
CX = {}
for r, row in enumerate(rows("capex_plan.csv"), 5):
    put(cx, f"A{r}", int(row["year"]), BLUE)
    put(cx, f"B{r}", row["status"], BLUE)
    for col, k in zip("CDEFG", ("transmission", "distribution", "gas", "it_facilities", "total")):
        put(cx, f"{col}{r}", float(row[k]), BLUE, N0)
    put(cx, f"H{r}", f"=SUM(C{r}:F{r})", BASE, N0)
    put(cx, f"I{r}", f"=G{r}-H{r}", BASE, N0)
    CX[int(row["year"])] = r
r += 1
put(cx, f"A{r}", "2026-2030")
put(cx, f"B{r}", "plan total")
for col in "CDEFGH":
    put(cx, f"{col}{r}", f"=SUM({col}{CX[2026]}:{col}{CX[2030]})", BOLD, N0)
plan_total = f"'Capex and rate base'!$G${r}"
plan_row = r
r += 1
put(cx, f"A{r}", "Share of plan")
for col in "CDEF":
    put(cx, f"{col}{r}", f"={col}{plan_row}/$G${plan_row}", BASE, PCT)
r += 1
put(cx, f"A{r}", "Capex CAGR 2025-2030")
put(cx, f"G{r}", f"=(G{CX[2030]}/G{CX[2025]})^(1/5)-1", BASE, PCT)
capex_cagr = f"'Capex and rate base'!$G${r}"
r += 2
put(cx, f"A{r}", "Rate base (USD billion)", BOLD)
r += 1
header(cx, r, ["year", "rate base", "status", "source"])
RB = {}
for row in rows("rate_base.csv"):
    r += 1
    put(cx, f"A{r}", int(row["year"]), BLUE)
    put(cx, f"B{r}", float(row["rate_base_bn"]), BLUE, M1)
    put(cx, f"C{r}", row["status"], BLUE)
    put(cx, f"D{r}", row["source"], BLUE)
    RB[int(row["year"])] = f"'Capex and rate base'!$B${r}"
r += 2
put(cx, f"A{r}", "Rate base CAGR 2024-2030 (company figure: 8.3%)")
put(cx, f"B{r}", f"=({RB[2030]}/{RB[2024]})^(1/6)-1", BASE, PCT2)
rb_cagr_24 = f"'Capex and rate base'!$B${r}"
r += 1
put(cx, f"A{r}", "Rate base CAGR 2025-2030 (used in the EPS bridge)")
put(cx, f"B{r}", f"=({RB[2030]}/{RB[2025]})^(1/5)-1", BASE, PCT2)
rb_cagr = f"'Capex and rate base'!$B${r}"
r += 1
put(cx, f"A{r}", "Rate base added 2025-2030 / 2026-2030 capital plan")
put(cx, f"B{r}", f"=({RB[2030]}-{RB[2025]})*1000/{plan_total}", BASE, PCT)
widths(cx, {"A": 52, "B": 14, "C": 14, "D": 14, "E": 12, "F": 16, "G": 14, "H": 12, "I": 11})

# ------------------------------------------------------------------ EPS bridge
br = wb.create_sheet("EPS bridge")
put(br, "A1", "From rate base growth to EPS growth, 2026 to 2030", TITLE)
put(br, "A2", "If every utility earned a constant return on rate base, earnings would grow with rate base. EPS then loses the new shares. The rest is the leak: parent company interest and regulatory lag.", GREY)
B = {}
bridge = [
    ("rb_growth", "Rate base growth a year (2025-2030 CAGR)", f"={rb_cagr}", PCT2),
    ("new_equity_sh", "New shares from planned equity, million (midpoint / current price)", f"={IN['equity_mid']}/{IN['price_now']}", M1),
    ("drip_sh", "New shares from DRIP and employee plans, million (1H 2026 pace x 2 x 5 years)", f"={IN['drip_half']}*2*5", M1),
    ("dilution", "Share count growth a year", "=(1+(B5+B6)/" + IN['shares_dil_q3'] + ")^(1/5)-1", PCT2),
    ("eps_if_constant", "EPS growth if earned returns stay constant", "=(1+B4)/(1+B7)-1", PCT2),
    ("guide_mid", "Management EPS growth target, midpoint", "=0.06", PCT2),
    ("leak", "Leak at the midpoint (parent company interest, regulatory lag)", "=B8-B9", PCT2),
    ("earn_need_top", "Earnings growth needed for 7% EPS growth", "=(1.07)*(1+B7)-1", PCT2),
    ("gap_top", "Earnings growth needed for 7% minus rate base growth", "=B11-B4", PCT2),
]
for i, (key, label, formula, fmt) in enumerate(bridge, 4):
    put(br, f"A{i}", label)
    put(br, f"B{i}", formula, BASE, fmt, KEY if key in ("eps_if_constant", "leak", "gap_top") else None)
    B[key] = f"'EPS bridge'!$B${i}"
r = 4 + len(bridge) + 1
put(br, f"A{r}", "2030 EPS at 5%, 6% and 7% a year from the USD 4.66 base", BOLD)
for j, g in enumerate((0.05, 0.06, 0.07)):
    put(br, f"A{r + 1 + j}", f"{g:.0%} a year")
    put(br, f"B{r + 1 + j}", f"={IN['guid_mid']}*(1+{g})^4", BASE, USD)
widths(br, {"A": 84, "B": 14})

# ------------------------------------------------------------------ Comps
cp = wb.create_sheet("Comps")
put(cp, "A1", "Peer P/E on one pricing date (close, 23 Oct 2026) against each company's own guidance", TITLE)
put(cp, "A2", "2027E EPS = 2026 guidance midpoint x (1 + midpoint of the long term growth target). Only five peers: treat the median as indicative.", GREY)
hdr = ["ticker", "company", "price", "2026 EPS low", "2026 EPS high", "growth low %", "growth high %", "2026 EPS mid",
       "growth mid", "2027E EPS", "P/E 2026", "P/E 2027E", "P/E 2027E / growth"]
header(cp, 4, hdr)
CP = {}
for r, row in enumerate(rows("peers.csv"), 5):
    put(cp, f"A{r}", row["ticker"], BLUE)
    put(cp, f"B{r}", row["company"], BLUE)
    put(cp, f"C{r}", float(row["price_2026_10_23"]), BLUE, USD)
    put(cp, f"D{r}", float(row["eps_2026_low"]), BLUE, USD)
    put(cp, f"E{r}", float(row["eps_2026_high"]), BLUE, USD)
    put(cp, f"F{r}", float(row["growth_low"]), BLUE, "0.0")
    put(cp, f"G{r}", float(row["growth_high"]), BLUE, "0.0")
    put(cp, f"H{r}", f"=(D{r}+E{r})/2", BASE, '0.000')
    put(cp, f"I{r}", f"=(F{r}+G{r})/2/100", BASE, PCT)
    put(cp, f"J{r}", f"=H{r}*(1+I{r})", BASE, '0.000')
    put(cp, f"K{r}", f"=C{r}/H{r}", BASE, X2)
    put(cp, f"L{r}", f"=C{r}/J{r}", BASE, X2)
    put(cp, f"M{r}", f"=L{r}/(I{r}*100)", BASE, '0.000')
    CP[row["ticker"]] = r
first_peer, last_peer = min(v for k, v in CP.items() if k != "ES"), max(CP.values())
r = last_peer + 2
stats = {}
for label, fn in (("Peer median (excl. ES)", "MEDIAN"), ("Peer mean (excl. ES)", "AVERAGE")):
    put(cp, f"B{r}", label, BOLD)
    for col in "IKLM":
        put(cp, f"{col}{r}", f"={fn}({col}{first_peer}:{col}{last_peer})", BOLD, PCT if col == "I" else ('0.000' if col == "M" else X2))
    stats[fn] = r
    r += 1
es = CP["ES"]
med = stats["MEDIAN"]
put(cp, f"B{r}", "ES premium/(discount) to peer median", BOLD)
for col in "KLM":
    put(cp, f"{col}{r}", f"={col}{es}/{col}{med}-1", BOLD, PCT, KEY)
disc_row = r
r += 1
put(cp, f"B{r}", "Growth gap: ES growth mid minus peer median growth mid")
put(cp, f"I{r}", f"=I{es}-I{med}", BASE, PCT)
COMPS = {
    "median_pe26": f"Comps!$K${med}", "median_pe27": f"Comps!$L${med}", "median_peg": f"Comps!$M${med}",
    "mean_peg": f"Comps!$M${stats['AVERAGE']}", "es_pe27": f"Comps!$L${es}", "es_pe26": f"Comps!$K${es}",
    "es_peg": f"Comps!$M${es}", "disc_pe27": f"Comps!$L${disc_row}", "disc_pe26": f"Comps!$K${disc_row}",
    "disc_peg": f"Comps!$M${disc_row}", "median_g": f"Comps!$I${med}",
}
widths(cp, {"A": 8, "B": 36, **{get_column_letter(i): 12 for i in range(3, 14)}})

# ------------------------------------------------------------------ Scenarios
sc = wb.create_sheet("Scenarios")
put(sc, "A1", "Scenario drivers (the only assumptions in the model)", TITLE)
put(sc, "A2", "Bear and bull use bottom and top quartile style assumptions; base uses management's midpoint and the 2018 Connecticut precedent.", GREY)
header(sc, 4, ["driver", "Bear", "Base", "Bull", "why"])
drivers = [
    ("g", "EPS growth a year, 2026 to 2030", (0.05, 0.06, 0.07), PCT, "Bottom, middle and top of management's 5 to 7% range"),
    ("ferc_bp", "FERC base ROE change from 9.57% (bp)", (0, 0, 100), N0, "Bull: the 10.57% ROE is restored (appeal or new Section 205 rate)"),
    ("ct_share", "Share of CL&P's USD 451M request granted", (0.30, f"={IN['clp_2018_share']}", 0.70), PCT, "Base: PURA granted 46% of the 2018 request"),
    ("refund_p", "Probability the incremental FERC refund is paid", (1.0, 0.5, 0.0), PCT, "USD 880M pre tax refund exposure, not in the equity plan"),
    ("coe_adj", "Cost of equity adjustment to CAPM (pp)", (0.005, 0.0, -0.005), PCT2, "Higher rates or a regulatory risk premium in the bear case"),
    ("gt", "Dividend growth after 2031", (0.03, 0.035, 0.04), PCT, "Long run nominal growth"),
    ("w_rel", "Weight on relative P/E value", (0.5, 0.5, 0.5), PCT, "Equal weight with the dividend discount value"),
]
SC = {}
for i, (key, label, vals, fmt, why) in enumerate(drivers, 5):
    put(sc, f"A{i}", label)
    for col, v in zip("BCD", vals):
        put(sc, f"{col}{i}", v, BLUE if not isinstance(v, str) else BASE, fmt)
    put(sc, f"E{i}", why)
    SC[key] = i
widths(sc, {"A": 48, "B": 11, "C": 11, "D": 11, "E": 66})

# ------------------------------------------------------------------ Fair value
fv = wb.create_sheet("Fair value")
put(fv, "A1", "Estimated fair value per share, 12 month horizon (USD)", TITLE)
put(fv, "A2", "Fair value = weight x relative P/E value + (1 - weight) x dividend discount value - expected FERC refund per share.", GREY)
header(fv, 4, ["line", "Bear", "Base", "Bull"])
FV = {}


def s(col, key):
    return f"Scenarios!${col}${SC[key]}"


def fv_row(r, key, label, fn, fmt, fill=None):
    put(fv, f"A{r}", label, BOLD if fill else BASE)
    for col in "BCD":
        put(fv, f"{col}{r}", fn(col), BASE, fmt, fill)
    FV[key] = r


lines_fv = [
    ("eps_core", "2027E EPS from the growth path", lambda c: f"={IN['guid_mid']}*(1+{s(c, 'g')})", '0.000'),
    ("eps_ferc", "FERC ROE effect on 2027E EPS", lambda c: f"={s(c, 'ferc_bp')}/100*{IN['ferc_eps_100bp']}", '0.000;(0.000)'),
    ("eps_ct", "Connecticut effect on run rate EPS (full year, vs 2018 precedent)",
     lambda c: f"=({s(c, 'ct_share')}-{IN['clp_2018_share']})*{IN['clp_deficiency']}*{IN['after_tax']}/{IN['shares_dil_q3']}", '0.000;(0.000)'),
    ("eps27", "2027E run rate EPS", lambda c: f"=SUM({c}5:{c}7)", '0.000'),
    ("pe", "P/E on 2027E: peer median P/E-to-growth x ES growth", lambda c: f"={COMPS['median_peg']}*{s(c, 'g')}*100", X2),
    ("rel", "Relative P/E value", lambda c: f"={c}9*{c}8", USD),
    ("coe", "Cost of equity", lambda c: f"={IN['coe_base']}+{s(c, 'coe_adj')}", PCT2),
]
for i, (key, label, fn, fmt) in enumerate(lines_fv, 5):
    fv_row(i, key, label, fn, fmt)
r = 5 + len(lines_fv)
# dividend discount model, years 1 to 5
for t in range(1, 6):
    fv_row(r, f"d{t}", f"Dividend year {t}", (lambda c, t=t: f"={IN['dividend_annual']}*(1+{s(c, 'g')})^{t - 1}"), USD)
    r += 1
fv_row(r, "pv_div", "Present value of dividends, years 1 to 5",
       lambda c: "=" + "+".join(f"{c}{FV[f'd{t}']}/(1+{c}{FV['coe']})^{t}" for t in range(1, 6)), USD)
r += 1
fv_row(r, "tv", "Terminal value at year 5 (Gordon growth)",
       lambda c: f"={c}{FV['d5']}*(1+{s(c, 'gt')})/({c}{FV['coe']}-{s(c, 'gt')})", USD)
r += 1
fv_row(r, "pv_tv", "Present value of terminal value", lambda c: f"={c}{FV['tv']}/(1+{c}{FV['coe']})^5", USD)
r += 1
fv_row(r, "ddm", "Dividend discount value", lambda c: f"={c}{FV['pv_div']}+{c}{FV['pv_tv']}", USD)
r += 1
fv_row(r, "blend", "Blended value before refund",
       lambda c: f"={s(c, 'w_rel')}*{c}{FV['rel']}+(1-{s(c, 'w_rel')})*{c}{FV['ddm']}", USD)
r += 1
fv_row(r, "refund", "Expected FERC refund per share (after tax)", lambda c: f"={s(c, 'refund_p')}*{IN['refund_ps']}", USD)
r += 1
fv_row(r, "fv", "Estimated fair value", lambda c: f"={c}{FV['blend']}-{c}{FV['refund']}", USD, KEY)
r += 1
fv_row(r, "vs_now", "Versus current price (USD 72.52, 3 Dec 2026)", lambda c: f"={c}{FV['fv']}/{IN['price_now']}-1", PCT, KEY)
r += 1
fv_row(r, "vs_oct", "Versus price on the comps date (USD 67.46, 23 Oct 2026)",
       lambda c: f"={c}{FV['fv']}/Comps!$C${CP['ES']}-1", PCT)
r += 1
fv_row(r, "fwd_yield", "Dividend yield at current price", lambda c: f"={IN['dividend_annual']}/{IN['price_now']}", PCT)
r += 2
put(fv, f"A{r}", "Sanity checks", BOLD)
r += 1
put(fv, f"A{r}", "Base 2027E EPS minus analyst consensus (USD 4.95)")
put(fv, f"C{r}", f"=C{FV['eps27']}-{IN['consensus_2027']}", BASE, '0.000;(0.000)')
r += 1
put(fv, f"A{r}", "Payout ratio, current dividend / base 2027E EPS")
put(fv, f"C{r}", f"={IN['dividend_annual']}/C{FV['eps27']}", BASE, PCT)
r += 1
put(fv, f"A{r}", "Implied P/E on base 2027E EPS at the current price")
put(fv, f"C{r}", f"={IN['price_now']}/C{FV['eps27']}", BASE, X2)
r += 1
put(fv, f"A{r}", "EPS growth the current price implies (P/E / peer median P/E-to-growth)")
put(fv, f"C{r}", f"={IN['price_now']}/C{FV['eps27']}/{COMPS['median_peg']}/100", BASE, PCT2, KEY)
implied_g = f"'Fair value'!$C${r}"
r += 1
put(fv, f"A{r}", "P/B at the current price (book value per share, Dec 2025)")
put(fv, f"C{r}", f"={IN['price_now']}/Filings!$F${bvps_r}", BASE, X2)
widths(fv, {"A": 64, "B": 13, "C": 13, "D": 13})

# ------------------------------------------------------------------ Sensitivity
se = wb.create_sheet("Sensitivity")
put(se, "A1", "Sensitivity tables (base case unless stated)", TITLE)
put(se, "A3", "Dividend discount value (USD): cost of equity down, terminal growth across", BOLD)
gts = [0.025, 0.03, 0.035, 0.04]
coes = [0.075, 0.08, 0.085, 0.09, 0.095]
put(se, "A4", "CoE \\ g")
for j, g in enumerate(gts):
    put(se, f"{get_column_letter(2 + j)}4", g, BOLD, PCT)
for i, k in enumerate(coes):
    rr = 5 + i
    put(se, f"A{rr}", k, BOLD, PCT)
    for j in range(len(gts)):
        col = get_column_letter(2 + j)
        d = [f"{IN['dividend_annual']}*(1+{s('C', 'g')})^{t - 1}" for t in range(1, 6)]
        pv = "+".join(f"({d[t - 1]})/(1+$A{rr})^{t}" for t in range(1, 6))
        tv = f"({d[4]})*(1+{col}$4)/($A{rr}-{col}$4)/(1+$A{rr})^5"
        put(se, f"{col}{rr}", f"={pv}+{tv}", BASE, USD)
r = 5 + len(coes) + 2
put(se, f"A{r}", "Estimated fair value (USD): share of CL&P request granted down, FERC ROE change across (other drivers at base)", BOLD)
r += 1
ferc = [0, 50, 100]
cts = [0.2, 0.3, 0.4593, 0.6, 0.7, 0.8]
put(se, f"A{r}", "CT share \\ FERC bp")
hdr_r = r
for j, f_bp in enumerate(ferc):
    put(se, f"{get_column_letter(2 + j)}{r}", f_bp, BOLD, N0)
for i, ct in enumerate(cts):
    rr = r + 1 + i
    put(se, f"A{rr}", ct, BOLD, PCT)
    for j in range(len(ferc)):
        col = get_column_letter(2 + j)
        eps = (f"({IN['guid_mid']}*(1+{s('C', 'g')})+{col}${hdr_r}/100*{IN['ferc_eps_100bp']}"
               f"+($A{rr}-{IN['clp_2018_share']})*{IN['clp_deficiency']}*{IN['after_tax']}/{IN['shares_dil_q3']})")
        rel = f"{COMPS['median_peg']}*{s('C', 'g')}*100*{eps}"
        put(se, f"{col}{rr}", f"={s('C', 'w_rel')}*{rel}+(1-{s('C', 'w_rel')})*'Fair value'!$C${FV['ddm']}-'Fair value'!$C${FV['refund']}", BASE, USD)
widths(se, {"A": 22, "B": 12, "C": 12, "D": 12, "E": 12})

# ------------------------------------------------------------------ Check figures
ck = wb.create_sheet("Check figures")
put(ck, "A1", "Check figures: Excel formula result versus independent Python (checks.py)", TITLE)
put(ck, "A2", "Column C is written by checks.py. Status is a formula: Ties when the two agree within 0.0005.", GREY)
header(ck, 4, ["check", "Excel", "Python", "difference", "status"])
CHECKS = [
    ("Rate base CAGR 2024-2030", rb_cagr_24),
    ("Rate base CAGR 2025-2030", rb_cagr),
    ("2026-2030 capital plan (USD M)", plan_total),
    ("Capex CAGR 2025-2030", capex_cagr),
    ("Share count growth a year", B["dilution"]),
    ("EPS growth if returns constant", B["eps_if_constant"]),
    ("Leak at the 6% midpoint", B["leak"]),
    ("Earnings growth needed for 7% minus rate base growth", B["gap_top"]),
    ("2026 guidance midpoint cut, Feb to Nov (USD)", guid_cut),
    ("2026 guidance midpoint cut (%)", guid_cut_pct),
    ("FERC 100 bp effect per share (USD)", IN["ferc_eps_100bp"]),
    ("Parent and Other drag change, 9M (USD)", parent_chg),
    ("9M 2026 non-GAAP EPS (USD)", nine_m),
    ("Implied Q4 2026 EPS at midpoint (USD)", implied_q4),
    ("Free cash flow 2025 (USD 000)", f"Filings!$F${DER['fcf']}"),
    ("Free cash flow 2024 (USD 000)", f"Filings!$E${DER['fcf']}"),
    ("Free cash flow 2023 (USD 000)", f"Filings!$D${DER['fcf']}"),
    ("Offshore wind losses 2023-2025 (USD 000)", f"Filings!$F${osw_r}"),
    ("Interest cover 2025 (x)", f"Filings!$F${DER['int_cover']}"),
    ("Debt to capital Dec 2025", f"Filings!$F${dcap_r}"),
    ("Book value per share Dec 2025 (USD)", f"Filings!$F${bvps_r}"),
    ("Balance sheet identity Dec 2025 (USD 000)", f"Filings!$F${bs_chk}"),
    ("ES P/E 2027E on 23 Oct 2026", COMPS["es_pe27"]),
    ("Peer median P/E 2027E", COMPS["median_pe27"]),
    ("ES discount to peer median P/E 2027E", COMPS["disc_pe27"]),
    ("Peer median P/E-to-growth", COMPS["median_peg"]),
    ("ES P/E-to-growth", COMPS["es_peg"]),
    ("Cost of equity, base", IN["coe_base"]),
    ("EPS growth implied by the current price", implied_g),
    ("CL&P 2018 share granted", IN["clp_2018_share"]),
    ("Refund per share, after tax (USD)", IN["refund_ps"]),
]
for col, name in zip("BCD", ("Bear", "Base", "Bull")):
    CHECKS += [
        (f"2027E EPS, {name}", f"'Fair value'!${col}${FV['eps27']}"),
        (f"Relative value, {name}", f"'Fair value'!${col}${FV['rel']}"),
        (f"Dividend discount value, {name}", f"'Fair value'!${col}${FV['ddm']}"),
        (f"Estimated fair value, {name}", f"'Fair value'!${col}${FV['fv']}"),
        (f"Versus current price, {name}", f"'Fair value'!${col}${FV['vs_now']}"),
    ]
for i, (label, ref) in enumerate(CHECKS, 5):
    put(ck, f"A{i}", label)
    put(ck, f"B{i}", f"={ref}", BASE, "#,##0.0000")
    put(ck, f"C{i}", None, BLUE, "#,##0.0000")
    put(ck, f"D{i}", f"=IF(C{i}=\"\",\"\",B{i}-C{i})", BASE, "0.000000")
    put(ck, f"E{i}", f"=IF(C{i}=\"\",\"Run checks.py\",IF(ABS(B{i}-C{i})<=0.0005*MAX(1,ABS(C{i})),\"Ties\",\"Check\"))", BOLD)
widths(ck, {"A": 56, "B": 18, "C": 18, "D": 14, "E": 14})

for ws in wb.worksheets:
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = None
wb.save(OUT)
print(f"wrote {OUT.name}: {len(CHECKS)} check figures")
