"""Write hubspot_plan_model.xlsx: a formula driven Excel version of the FP&A engine.

    python3 build_model.py && python3 checks.py

Every number in the model is a formula over the Actuals tab or the Drivers tab. Nothing is
typed in except the reported figures, the scenario driver values and the guidance ranges.
Pick a scenario in Drivers!C2 and the Forecast tab follows. checks.py recalculates the file
in LibreOffice, writes its own Python values into Check figures and confirms every row ties.
"""
import csv
from pathlib import Path

from openpyxl import Workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
OUT = HERE / "hubspot_plan_model.xlsx"

BOLD = Font(bold=True)
HEAD = PatternFill("solid", fgColor="1F2A36")
HEADF = Font(bold=True, color="FFFFFF")
INPUT = Font(color="1F4E99")           # blue = typed input, black = formula
TITLE = Font(bold=True, size=14)
USD = '#,##0;[Red]-#,##0'
USD1 = '#,##0.0;[Red]-#,##0.0'
PCT = '0.00%'
PCT1 = '0.0%'

wb = Workbook()


def header(ws, row, values, col=1):
    for i, v in enumerate(values):
        c = ws.cell(row, col + i, v)
        c.font, c.fill = HEADF, HEAD
        c.alignment = Alignment(horizontal="center", wrap_text=True)


def widths(ws, ws_widths):
    for col, w in ws_widths.items():
        ws.column_dimensions[col].width = w


# ------------------------------------------------------------------ README
ws = wb.active
ws.title = "README"
lines = [
    ("HubSpot 2026 plan: driver based forecast, scenarios, sensitivity and variance", TITLE),
    ("Patrik Vilbergsson, patrikvilbergsson.com. Public data from HubSpot, Inc. SEC filings and earnings releases.", None),
    ("", None),
    ("How to use", BOLD),
    ("1. Drivers: pick Worst, Base or Best in cell C2. Blue cells are typed inputs; everything else is a formula.", None),
    ("2. Forecast: four quarters of fiscal 2026 for the selected scenario, and the Base case budget below it.", None),
    ("3. Variance: Base budget against reported Q1 to Q3 2026, with favourable and unfavourable logic and a 5% exception flag.", None),
    ("4. Scenarios and sensitivity: the full year for each scenario, and each driver moved alone (to its worst and best value, and +/- 10%).", None),
    ("5. Rolling forecast: Q1 to Q3 actuals plus a Q4 reforecast from Q3 drivers, against management guidance.", None),
    ("6. Check figures: model values against an independent Python calculation (projects/hubspot-plan/checks.py).", None),
    ("", None),
    ("Amounts in USD thousands unless a label says otherwise. Revenue per customer (ARPC) in USD, annualised, as HubSpot reports it.", None),
    ("The budget uses only what was public on 11 February 2026 (fiscal 2025 results). Operating income is GAAP; HubSpot guides on non-GAAP operating income, so only revenue is compared with guidance.", None),
    ("An analytical exercise on public data, not investment advice.", None),
    ("", None),
    ("Sources", BOLD),
    ("HubSpot, Inc. quarterly earnings releases (Form 8-K, Exhibit 99.1) for Q1 2025 to Q3 2026, and Form 10-K filings for fiscal 2022 and 2025. Links in projects/hubspot-plan/README.md.", None),
]
for i, (t, f) in enumerate(lines, start=1):
    c = ws.cell(i, 1, t)
    if f:
        c.font = f
ws.column_dimensions["A"].width = 130

# ------------------------------------------------------------------ Actuals
ws = wb.create_sheet("Actuals")
ws["A1"] = "Reported quarterly figures (USD thousands; customers and ARPC as reported)"
ws["A1"].font = TITLE
cols = ["Quarter", "Customers (end)", "ARPC reported (USD)", "Subscription revenue", "Services revenue",
        "Total revenue", "Gross profit", "Sales and marketing", "R&D", "G&A", "Operating income",
        "Restructuring (residual)", "Average customers", "ARPC implied (USD)", "Source"]
header(ws, 3, cols)
with open(DATA / "quarterly_actuals.csv") as f:
    acts = list(csv.DictReader(f))
keys = ["customers_end", "arpc_reported_usd", "subscription_revenue", "services_revenue", "total_revenue",
        "gross_profit", "sales_marketing", "research_development", "general_admin", "operating_income"]
for i, r in enumerate(acts):
    row = 4 + i
    ws.cell(row, 1, r["quarter"])
    for j, k in enumerate(keys):
        if r[k] != "":
            c = ws.cell(row, 2 + j, float(r[k]))
            c.font, c.number_format = INPUT, USD
    if r["total_revenue"] != "":
        ws.cell(row, 12, f"=G{row}-H{row}-I{row}-J{row}-K{row}").number_format = USD
        ws.cell(row, 13, f"=(B{row - 1}+B{row})/2").number_format = USD1
        ws.cell(row, 14, f"=D{row}*4*1000/M{row}").number_format = USD1
    ws.cell(row, 15, r["source"])
ARow = {r["quarter"]: 4 + i for i, r in enumerate(acts)}   # Q4 2024 = 4 ... Q3 2026 = 11
widths(ws, {"A": 10, **{c: 14 for c in "BCDEFGHIJKLMN"}, "O": 70})
ws.freeze_panes = "B4"

# ------------------------------------------------------------------ Drivers
ws = wb.create_sheet("Drivers")
ws["A1"] = "Drivers and scenarios (set with fiscal 2025 information only)"
ws["A1"].font = TITLE
ws["A2"], ws["C2"] = "Selected scenario", "Base"
ws["A2"].font = BOLD
ws["C2"].font = Font(bold=True, color="1F4E99")
dv = DataValidation(type="list", formula1='"Worst,Base,Best"', allow_blank=False)
ws.add_data_validation(dv)
dv.add("C2")
header(ws, 3, ["Key", "Driver", "Worst", "Base", "Best", "Selected", "How the value was set"])
# Starting point and reference cells (rows 12 to 22) are defined first so the drivers can use them.
ws["A11"], ws["A11"].font = "Starting point, 31 December 2025", BOLD
start = [
    ("customers", "Customers at 31 Dec 2025", f"=Actuals!B{ARow['Q4 2025']}", USD),
    ("arpc", "ARPC, Q4 2025 (USD, annualised)", f"=Actuals!C{ARow['Q4 2025']}", USD),
    ("rd", "R&D, Q4 2025", f"=Actuals!I{ARow['Q4 2025']}", USD),
    ("ga", "G&A, Q4 2025", f"=Actuals!J{ARow['Q4 2025']}", USD),
    ("other", "Restructuring a quarter, 2025 average", f"=AVERAGE(Actuals!L{ARow['Q1 2025']}:L{ARow['Q4 2025']})", USD1),
    ("svc", "Services revenue / subscription revenue, 2025", f"=SUM(Actuals!E{ARow['Q1 2025']}:E{ARow['Q4 2025']})/SUM(Actuals!D{ARow['Q1 2025']}:D{ARow['Q4 2025']})", PCT),
]
S = {}
for i, (k, label, fml, fmt) in enumerate(start):
    row = 12 + i
    ws.cell(row, 1, k)
    ws.cell(row, 2, label)
    c = ws.cell(row, 3, fml)
    c.number_format = fmt
    S[k] = f"Drivers!$C${row}"
ws["A19"], ws["A19"].font = "Reference points", BOLD
q1, q4 = ARow["Q1 2025"], ARow["Q4 2025"]
refs = [
    ("sm_2025", "S&M % of revenue, 2025", f"=SUM(Actuals!H{q1}:H{q4})/SUM(Actuals!F{q1}:F{q4})", PCT),
    ("sm_2022", "S&M % of revenue, 2022 (886,069 / 1,730,969, FY2022 10-K)", "=886069/1730969", PCT),
    ("sm_trend", "Fall in S&M % a year, 2022 to 2025", "=(C21-C20)/3", PCT),
    ("gm_2025", "Gross margin, 2025", f"=SUM(Actuals!G{q1}:G{q4})/SUM(Actuals!F{q1}:F{q4})", PCT),
    ("adds_2025", "Net new customers a quarter, 2025 average", f"=(Actuals!B{q4}-Actuals!B{ARow['Q4 2024']})/4", USD1),
]
for i, (k, label, fml, fmt) in enumerate(refs):
    row = 20 + i
    ws.cell(row, 1, k)
    ws.cell(row, 2, label)
    ws.cell(row, 3, fml).number_format = fmt
drivers = [
    ("adds", "Net new customers a quarter", 7500, "=ROUND(C24,0)", 11500, USD,
     "Base: 2025 average. Worst: a quarter fewer. Best: 2025 pace plus 13%."),
    ("arpc_g", "Revenue per customer growth a quarter", 0.0, 0.005, 0.01, PCT,
     "Judgement: flat, 2% a year, 4% a year (2022 to 2025 annual ARPC growth averaged 0.7%)."),
    ("gm", "Gross margin", 0.83, "=ROUND(C23,4)", 0.845, PCT,
     "Base: 2025 level. Worst: 2025 decline continues. Best: back toward 2024 (85.0%)."),
    ("sm_pct", "Sales and marketing, % of revenue", "=ROUND(C20,4)", "=ROUND(C20-C22,4)", "=ROUND(C20-2*C22,4)", PCT,
     "Base: 2022 to 2025 trend continues one more year. Worst: no improvement. Best: twice the trend."),
    ("rd_g", "R&D spend growth a quarter", 0.04, 0.02, 0.0, PCT, "Judgement around the 2025 path (R&D was flat across 2025 quarters)."),
    ("ga_g", "G&A spend growth a quarter", 0.03, 0.01, 0.0, PCT, "Judgement around the 2025 path."),
]
D = {}
for i, (k, label, w, b, h, fmt, note) in enumerate(drivers):
    row = 4 + i
    ws.cell(row, 1, k)
    ws.cell(row, 2, label)
    for j, v in enumerate((w, b, h)):
        c = ws.cell(row, 3 + j, v)
        c.number_format = fmt
        if not (isinstance(v, str) and v.startswith("=")):
            c.font = INPUT
    ws.cell(row, 6, f"=INDEX(C{row}:E{row},MATCH($C$2,$C$3:$E$3,0))").number_format = fmt
    ws.cell(row, 7, note)
    D[k] = row
widths(ws, {"A": 11, "B": 52, "C": 13, "D": 13, "E": 13, "F": 13, "G": 90})


def dref(k, col):
    return f"Drivers!${col}${D[k]}"


# ------------------------------------------------------------------ Forecast
ws = wb.create_sheet("Forecast")
ws["A1"] = "Quarterly forecast, fiscal 2026 (USD thousands)"
ws["A1"].font = TITLE
ROWS = ["Quarter number", "Customers, start", "Net new customers", "Customers, end", "Average customers",
        "ARPC (USD, annualised)", "Subscription revenue", "Services revenue", "Total revenue", "Gross profit",
        "Sales and marketing", "R&D", "G&A", "Restructuring", "Operating income (GAAP)", "Operating margin"]


def block(top, title, col):
    """Write one forecast block using the driver column col (F = selected, D = base)."""
    ws.cell(top, 1, title).font = BOLD
    header(ws, top + 1, ["Line", "Q1 2026", "Q2 2026", "Q3 2026", "Q4 2026", "FY 2026"])
    R = {name: top + 2 + i for i, name in enumerate(ROWS)}
    for name, row in R.items():
        ws.cell(row, 1, name)
    for j, L in enumerate("BCDE"):
        prev = "BCDE"[j - 1] if j else None
        f = {
            "Quarter number": j + 1,
            "Customers, start": f"={S['customers']}" if j == 0 else f"={prev}{R['Customers, end']}",
            "Net new customers": f"={dref('adds', col)}",
            "Customers, end": f"={L}{R['Customers, start']}+{L}{R['Net new customers']}",
            "Average customers": f"=({L}{R['Customers, start']}+{L}{R['Customers, end']})/2",
            "ARPC (USD, annualised)": f"={S['arpc']}*(1+{dref('arpc_g', col)})^{L}{R['Quarter number']}",
            "Subscription revenue": f"={L}{R['Average customers']}*{L}{R['ARPC (USD, annualised)']}/4/1000",
            "Services revenue": f"={L}{R['Subscription revenue']}*{S['svc']}",
            "Total revenue": f"={L}{R['Subscription revenue']}+{L}{R['Services revenue']}",
            "Gross profit": f"={L}{R['Total revenue']}*{dref('gm', col)}",
            "Sales and marketing": f"={L}{R['Total revenue']}*{dref('sm_pct', col)}",
            "R&D": f"={S['rd']}*(1+{dref('rd_g', col)})^{L}{R['Quarter number']}",
            "G&A": f"={S['ga']}*(1+{dref('ga_g', col)})^{L}{R['Quarter number']}",
            "Restructuring": f"={S['other']}",
            "Operating income (GAAP)": f"={L}{R['Gross profit']}-{L}{R['Sales and marketing']}-{L}{R['R&D']}-{L}{R['G&A']}-{L}{R['Restructuring']}",
            "Operating margin": f"={L}{R['Operating income (GAAP)']}/{L}{R['Total revenue']}",
        }
        for name, fml in f.items():
            c = ws.cell(R[name], 2 + j, fml)
            c.number_format = PCT if name == "Operating margin" else (USD1 if "revenue" in name.lower() or name in ("Gross profit", "Sales and marketing", "R&D", "G&A", "Restructuring", "Operating income (GAAP)") else USD)
    for name in ROWS[6:15]:
        ws.cell(R[name], 6, f"=SUM(B{R[name]}:E{R[name]})").number_format = USD1
    ws.cell(R["Customers, end"], 6, f"=E{R['Customers, end']}").number_format = USD
    ws.cell(R["Operating margin"], 6, f"=F{R['Operating income (GAAP)']}/F{R['Total revenue']}").number_format = PCT
    for name in ("Operating income (GAAP)", "Total revenue"):
        for L in "BCDEF":
            ws[f"{L}{R[name]}"].font = BOLD
    return R


SEL = block(3, '=CONCATENATE("Selected scenario: ",Drivers!C2)', "F")
BUD = block(23, "Budget (Base case, fixed)", "D")
ws["A3"].font = BOLD
widths(ws, {"A": 28, **{c: 14 for c in "BCDEF"}})

# ------------------------------------------------------------------ Variance
ws = wb.create_sheet("Variance")
ws["A1"] = "Budget (Base case) against reported results, Q1 to Q3 2026"
ws["A1"].font = TITLE
ws["A2"] = "Favourable: revenue, customers or ARPC above budget, or a cost below it. Flag: unfavourable by more than the threshold."
ws["H2"], ws["I2"] = "Threshold", 0.05
ws["I2"].font, ws["I2"].number_format = INPUT, PCT1
header(ws, 4, ["Period", "Line", "Budget", "Actual", "Variance", "Variance %", "Cost line", "Favourable", "Flag"])
VLINES = [("Customers, end", "Customers, end", "B"), ("ARPC (USD)", "ARPC (USD, annualised)", "N"),
          ("Subscription revenue", "Subscription revenue", "D"), ("Services revenue", "Services revenue", "E"),
          ("Total revenue", "Total revenue", "F"), ("Gross profit", "Gross profit", "G"),
          ("Sales and marketing", "Sales and marketing", "H"), ("R&D", "R&D", "I"), ("G&A", "G&A", "J"),
          ("Restructuring", "Restructuring", "L"), ("Operating income (GAAP)", "Operating income (GAAP)", "K")]
COST = {"Sales and marketing", "R&D", "G&A", "Restructuring"}
row = 5
VROW = {}
for qi, q in enumerate(["Q1 2026", "Q2 2026", "Q3 2026", "YTD (Q1 to Q3)"]):
    for label, frow, acol in VLINES:
        ws.cell(row, 1, q)
        ws.cell(row, 2, label)
        if qi < 3:
            L = "BCD"[qi]
            ws.cell(row, 3, f"=Forecast!{L}{BUD[frow]}")
            ws.cell(row, 4, f"=Actuals!{acol}{ARow[q]}")
        else:
            a0, a1 = ARow["Q1 2026"], ARow["Q3 2026"]
            if label == "Customers, end":
                ws.cell(row, 3, f"=Forecast!D{BUD[frow]}")
                ws.cell(row, 4, f"=Actuals!B{a1}")
            elif label == "ARPC (USD)":
                ws.cell(row, 3, f"=SUM(Forecast!B{BUD['Subscription revenue']}:D{BUD['Subscription revenue']})*4*1000/SUM(Forecast!B{BUD['Average customers']}:D{BUD['Average customers']})")
                ws.cell(row, 4, f"=SUM(Actuals!D{a0}:D{a1})*4*1000/SUM(Actuals!M{a0}:M{a1})")
            else:
                ws.cell(row, 3, f"=SUM(Forecast!B{BUD[frow]}:D{BUD[frow]})")
                ws.cell(row, 4, f"=SUM(Actuals!{acol}{a0}:{acol}{a1})")
        ws.cell(row, 5, f"=D{row}-C{row}")
        ws.cell(row, 6, f"=IF(C{row}=0,0,E{row}/ABS(C{row}))").number_format = PCT
        ws.cell(row, 7, 1 if label in COST else 0)
        ws.cell(row, 8, f'=IF(G{row}=1,IF(E{row}<=0,"Yes","No"),IF(E{row}>=0,"Yes","No"))')
        ws.cell(row, 9, f'=IF(AND(H{row}="No",ABS(F{row})>$I$2),"Check","")')
        for c in (3, 4, 5):
            ws.cell(row, c).number_format = USD1
        VROW[(q, label)] = row
        row += 1
red = PatternFill("solid", fgColor="F4CCCC")
ws.conditional_formatting.add(f"A5:I{row - 1}", FormulaRule(formula=[f'$I5="Check"'], fill=red))
widths(ws, {"A": 16, "B": 26, "C": 14, "D": 14, "E": 13, "F": 12, "G": 9, "H": 11, "I": 9})
ws.freeze_panes = "C5"

# ------------------------------------------------------------------ Scenarios and sensitivity
ws = wb.create_sheet("Sensitivity")
ws["A1"] = "Scenarios and sensitivity: full year 2026 in closed form (same formulas as the Forecast tab, one row per case)"
ws["A1"].font = TITLE
ws["A2"] = ("Revenue = SUM over quarters q = 1..4 of (start customers + adds x (q - 0.5)) x ARPC x (1 + g)^q / 4, times (1 + services share). "
            "Operating income = revenue x (gross margin - S&M %) - R&D and G&A grown at their rates - restructuring.")
header(ws, 4, ["Case", "Net adds", "ARPC growth", "Gross margin", "S&M %", "R&D growth", "G&A growth",
               "FY revenue", "FY operating income", "Change vs base", "Swing"])
DK = ["adds", "arpc_g", "gm", "sm_pct", "rd_g", "ga_g"]
DL = dict((k, lab) for k, lab, *_ in drivers)


def case(row, name, vals):
    ws.cell(row, 1, name)
    for j, v in enumerate(vals):
        c = ws.cell(row, 2 + j, v)
        c.number_format = USD if j == 0 else PCT
    rev = (f"=SUMPRODUCT(({S['customers']}+B{row}*({{1,2,3,4}}-0.5))*{S['arpc']}*(1+C{row})^{{1,2,3,4}})/4/1000*(1+{S['svc']})")
    ws.cell(row, 8, rev).number_format = USD1
    ws.cell(row, 9, f"=H{row}*(D{row}-E{row})-{S['rd']}*SUMPRODUCT((1+F{row})^{{1,2,3,4}})-{S['ga']}*SUMPRODUCT((1+G{row})^{{1,2,3,4}})-4*{S['other']}").number_format = USD1
    ws.cell(row, 10, f"=I{row}-$I$6").number_format = USD1


SCROW = {}
for i, (name, col) in enumerate([("Worst", "C"), ("Base", "D"), ("Best", "E")]):
    case(5 + i, name, [f"={dref(k, col)}" for k in DK])
    SCROW[name] = 5 + i
ws["A9"], ws["A9"].font = "Each driver alone to its worst and best value (realistic ranges)", BOLD
TR = {}
row = 10
for k in DK:
    for side, col in (("worst", "C"), ("best", "E")):
        vals = [f"={dref(x, col if x == k else 'D')}" for x in DK]
        case(row, f"{DL[k]}: {side}", vals)
        TR[(k, side)] = row
        row += 1
    ws.cell(row - 1, 11, f"=ABS(J{row - 1}-J{row - 2})").number_format = USD1
row += 1
ws.cell(row, 1, "Each driver alone +/- 10% of its own value (the textbook tornado)").font = BOLD
row += 1
TP = {}
for k in DK:
    for side, fac in (("-10%", 0.9), ("+10%", 1.1)):
        vals = [f"={dref(x, 'D')}*{fac}" if x == k else f"={dref(x, 'D')}" for x in DK]
        case(row, f"{DL[k]}: {side}", vals)
        TP[(k, side)] = row
        row += 1
    ws.cell(row - 1, 11, f"=ABS(J{row - 1}-J{row - 2})").number_format = USD1
widths(ws, {"A": 48, **{c: 13 for c in "BCDEFGHIJK"}})

# ------------------------------------------------------------------ Rolling forecast
ws = wb.create_sheet("Rolling forecast")
ws["A1"] = "Rolling forecast: Q1 to Q3 actuals plus a Q4 reforecast from Q3 drivers"
ws["A1"].font = TITLE
q2, q3 = ARow["Q2 2026"], ARow["Q3 2026"]
rf = [
    ("Q4 net new customers (Q3 pace)", f"=Actuals!B{q3}-Actuals!B{q2}", USD),
    ("Q4 average customers", f"=Actuals!B{q3}+B3/2", USD1),
    ("Q4 ARPC (Q3 implied, held flat)", f"=Actuals!N{q3}", USD1),
    ("Services share (Q3)", f"=Actuals!E{q3}/Actuals!D{q3}", PCT),
    ("Gross margin (Q3)", f"=Actuals!G{q3}/Actuals!F{q3}", PCT),
    ("S&M % of revenue (Q3)", f"=Actuals!H{q3}/Actuals!F{q3}", PCT),
    ("Q4 subscription revenue", "=B4*B5/4/1000", USD1),
    ("Q4 total revenue, reforecast", "=B9*(1+B6)", USD1),
    ("Q4 operating income, reforecast", f"=B10*(B7-B8)-Actuals!I{q3}-Actuals!J{q3}-Actuals!L{q3}", USD1),
    ("FY 2026 revenue (Q1 to Q3 actual + Q4 reforecast)", f"=SUM(Actuals!F{ARow['Q1 2026']}:F{q3})+B10", USD1),
    ("FY 2026 operating income (GAAP)", f"=SUM(Actuals!K{ARow['Q1 2026']}:K{q3})+B11", USD1),
]
for i, (label, fml, fmt) in enumerate(rf):
    ws.cell(3 + i, 1, label)
    ws.cell(3 + i, 2, fml).number_format = fmt
header(ws, 16, ["Issued", "With results for", "Period", "Revenue low", "Revenue high", "Midpoint", "Actual", "Actual vs midpoint"])
with open(DATA / "guidance.csv") as f:
    guides = list(csv.DictReader(f))
GR = {}
for i, g in enumerate(guides):
    r = 17 + i
    ws.cell(r, 1, g["issued"])
    ws.cell(r, 2, g["with_results_for"])
    ws.cell(r, 3, g["period"])
    for j, k in enumerate(("revenue_low", "revenue_high")):
        c = ws.cell(r, 4 + j, float(g[k]))
        c.font, c.number_format = INPUT, USD
    ws.cell(r, 6, f"=(D{r}+E{r})/2").number_format = USD1
    if g["period"] in ARow:
        ws.cell(r, 7, f"=Actuals!F{ARow[g['period']]}").number_format = USD
        ws.cell(r, 8, f"=G{r}/F{r}-1").number_format = PCT
    GR[(g["issued"], g["period"])] = r
q4g = GR[("2026-11-04", "Q4 2026")]
ws.cell(27, 1, "Q4 2026 guidance midpoint against the reforecast").font = BOLD
tail = [
    ("Reforecast minus guidance midpoint", f"=B10-F{q4g}", USD1),
    ("ARPC the guidance midpoint implies (Q3 pace of adds)", f"=F{q4g}/(1+B6)*4*1000/B4", USD1),
    ("Change against Q3 ARPC", "=B29/B5-1", PCT),
    ("ARPC the guidance midpoint implies with no net adds", f"=F{q4g}/(1+B6)*4*1000/Actuals!B{q3}", USD1),
    ("Change against Q3 ARPC", "=B31/B5-1", PCT),
    ("Smallest 2026 beat of the quarterly revenue guidance midpoint", "=MIN(H18,H20,H22)", PCT),
    ("Largest 2026 beat", "=MAX(H18,H20,H22)", PCT),
    ("Q4 guidance midpoint plus the smallest beat", f"=F{q4g}*(1+B33)", USD1),
    ("Q4 guidance midpoint plus the largest beat", f"=F{q4g}*(1+B34)", USD1),
]
for i, (label, fml, fmt) in enumerate(tail):
    ws.cell(28 + i, 1, label)
    ws.cell(28 + i, 2, fml).number_format = fmt
widths(ws, {"A": 58, "B": 16, "C": 10, "D": 13, "E": 13, "F": 13, "G": 13, "H": 16})

# ------------------------------------------------------------------ Check figures
ws = wb.create_sheet("Check figures")
ws["A1"] = "Check figures: the model against an independent Python calculation (checks.py)"
ws["A1"].font = TITLE
ws["A2"] = "Python values are written by checks.py. Status is Ties when the two agree within 0.01%."
header(ws, 4, ["Check", "Model", "Python", "Status"])
CHECKS = [
    ("Worst FY revenue", f"=Sensitivity!H{SCROW['Worst']}"),
    ("Base FY revenue", f"=Sensitivity!H{SCROW['Base']}"),
    ("Best FY revenue", f"=Sensitivity!H{SCROW['Best']}"),
    ("Worst FY operating income", f"=Sensitivity!I{SCROW['Worst']}"),
    ("Base FY operating income", f"=Sensitivity!I{SCROW['Base']}"),
    ("Best FY operating income", f"=Sensitivity!I{SCROW['Best']}"),
    ("Budget FY revenue (Forecast tab)", f"=Forecast!F{BUD['Total revenue']}"),
    ("Budget FY operating income (Forecast tab)", f"=Forecast!F{BUD['Operating income (GAAP)']}"),
    ("Budget customers at year end", f"=Forecast!F{BUD['Customers, end']}"),
    ("YTD budget revenue", f"=Variance!C{VROW[('YTD (Q1 to Q3)', 'Total revenue')]}"),
    ("YTD actual revenue", f"=Variance!D{VROW[('YTD (Q1 to Q3)', 'Total revenue')]}"),
    ("YTD revenue variance %", f"=Variance!F{VROW[('YTD (Q1 to Q3)', 'Total revenue')]}"),
    ("YTD budget operating income", f"=Variance!C{VROW[('YTD (Q1 to Q3)', 'Operating income (GAAP)')]}"),
    ("YTD actual operating income", f"=Variance!D{VROW[('YTD (Q1 to Q3)', 'Operating income (GAAP)')]}"),
    ("YTD sales and marketing variance", f"=Variance!E{VROW[('YTD (Q1 to Q3)', 'Sales and marketing')]}"),
    ("YTD gross profit variance", f"=Variance!E{VROW[('YTD (Q1 to Q3)', 'Gross profit')]}"),
    ("Q3 customers variance", f"=Variance!E{VROW[('Q3 2026', 'Customers, end')]}"),
    ("Q3 ARPC variance %", f"=Variance!F{VROW[('Q3 2026', 'ARPC (USD)')]}"),
    ("Swing, S&M % (realistic range)", f"=Sensitivity!K{TR[('sm_pct', 'best')]}"),
    ("Swing, net new customers (realistic range)", f"=Sensitivity!K{TR[('adds', 'best')]}"),
    ("Swing, gross margin (+/- 10%)", f"=Sensitivity!K{TP[('gm', '+10%')]}"),
    ("Q4 reforecast revenue", "='Rolling forecast'!B10"),
    ("FY 2026 rolling revenue", "='Rolling forecast'!B12"),
    ("ARPC implied by Q4 guidance", "='Rolling forecast'!B29"),
]
for i, (label, fml) in enumerate(CHECKS):
    r = 5 + i
    ws.cell(r, 1, label)
    ws.cell(r, 2, fml).number_format = '#,##0.0000'
    ws.cell(r, 3).number_format = '#,##0.0000'
    ws.cell(r, 4, f'=IF(ISNUMBER(C{r}),IF(ABS(B{r}-C{r})<=0.0001*MAX(1,ABS(C{r})),"Ties","Check"),"Run checks.py")')
widths(ws, {"A": 46, "B": 18, "C": 18, "D": 14})

wb.save(OUT)
print("wrote", OUT.name)
