"""Write hubspot_model.xlsx: the filings, the 10-K metrics and a formula driven annual model.

    python3 build.py && python3 build_model.py && python3 checks.py

Every derived number in the Annual model tab is an Excel formula over the Filings and
KPIs tabs (blue = typed in from a filing, black = formula). The Check figures tab
compares the Excel answer with the independent Python answer that checks.py writes in.
Recalculate with LibreOffice (or open in Excel) to see the formula values.
"""
from pathlib import Path
import csv
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

HERE = Path(__file__).resolve().parent
YEARS = list(range(2013, 2026))
BLUE, BOLD = Font(name="Arial", color="0000FF", size=10), Font(name="Arial", bold=True, size=10)
BASE, GREY = Font(name="Arial", size=10), Font(name="Arial", size=9, color="666666")
HEAD = PatternFill("solid", fgColor="E3ECF6")
M, P, N = '#,##0.0;(#,##0.0);"-"', '0.0%;(0.0%);"-"', '#,##0;(#,##0);"-"'

wb = Workbook()

# ------------------------------------------------------------------ Filings
f = wb.active
f.title = "Filings"
f["A1"], f["A1"].font = "HubSpot, Inc. (CIK 1404655): facts from SEC XBRL companyfacts API, retrieved 1 Nov 2026", BOLD
f["A2"], f["A2"].font = "Source: https://data.sec.gov/api/xbrl/companyfacts/CIK0001404655.json. Latest filed value kept.", GREY
heads = ["key", "us_gaap_concept", "period_start", "period_end", "value_usd_or_shares", "lookup"]
for i, h in enumerate(heads, 1):
    c = f.cell(4, i, h); c.font, c.fill = BOLD, HEAD
with open(HERE / "data/raw_xbrl_facts.csv") as fh:
    for r, row in enumerate(csv.DictReader(fh), 5):
        for i, k in enumerate(["key", "us_gaap_concept", "period_start", "period_end"], 1):
            f.cell(r, i, row[k]).font = BLUE
        c = f.cell(r, 5, float(row["value"])); c.font, c.number_format = BLUE, N
        f.cell(r, 6, f'=A{r}&"|"&C{r}&"|"&D{r}').font = BASE
LAST_F = r
for col, w in zip("ABCDEF", (14, 52, 13, 13, 20, 40)):
    f.column_dimensions[col].width = w

# ------------------------------------------------------------------ KPIs
k = wb.create_sheet("KPIs")
k["A1"], k["A1"].font = "Key business metrics from HubSpot Form 10-K filings (latest 10-K reporting each year)", BOLD
k["A2"], k["A2"].font = "2017 and 2018 use the older Total Customers definition; 2019 onward counts business entities.", GREY
kh = ["year", "customers", "avg_subscription_revenue_per_customer_usd", "net_revenue_retention", "retention_metric",
      "source_10k_fiscal_year"]
for i, h in enumerate(kh, 1):
    c = k.cell(4, i, h); c.font, c.fill = BOLD, HEAD
with open(HERE / "data/kpi_10k.csv") as fh:
    for r, row in enumerate(csv.DictReader(fh), 5):
        k.cell(r, 1, row["year"]).font = BLUE
        for i, (key, fmt) in enumerate([("customers", N), ("avg_subscription_revenue_per_customer_usd", N)], 2):
            c = k.cell(r, i, float(row[key])); c.font, c.number_format = BLUE, fmt
        c = k.cell(r, 4, float(row["net_revenue_retention_pct"]) / 100); c.font, c.number_format = BLUE, P
        k.cell(r, 5, row["retention_metric"]).font = BLUE
        k.cell(r, 6, row["source_10k_fiscal_year"]).font = BLUE
LAST_K = r
for col, w in zip("ABCDEF", (8, 12, 22, 14, 30, 12)):
    k.column_dimensions[col].width = w

# ------------------------------------------------------------------ Annual model
a = wb.create_sheet("Annual model")
a["A1"], a["A1"].font = "HubSpot annual model, fiscal years 2013 to 2025 ($M unless stated)", BOLD
a["A2"], a["A2"].font = "Black cells are formulas over the Filings and KPIs tabs. FCF = cash from operations - capex - capitalised software.", GREY
a.cell(4, 1, "Line").font = BOLD
a.cell(4, 1).fill = HEAD
for j, y in enumerate(YEARS, 2):
    c = a.cell(4, j, str(y)); c.font, c.fill, c.alignment = BOLD, HEAD, Alignment(horizontal="right")
a.column_dimensions["A"].width = 44
for j in range(2, 2 + len(YEARS)):
    a.column_dimensions[get_column_letter(j)].width = 10

FR = f"Filings!$F$5:$F${LAST_F}"
FV = f"Filings!$E$5:$E${LAST_F}"


def flow(key, col):
    return f'SUMIFS({FV},{FR},"{key}|"&{col}$4&"-01-01|"&{col}$4&"-12-31")'


def has(key, col):
    return f'COUNTIFS({FR},"{key}|"&{col}$4&"-01-01|"&{col}$4&"-12-31")'


def yend(key, col):
    return f'SUMIFS({FV},{FR},"{key}||"&{col}$4&"-12-31")'


def kpi(col_letter, col):
    return f'IFERROR(INDEX(KPIs!${col_letter}$5:${col_letter}${LAST_K},MATCH({col}$4,KPIs!$A$5:$A${LAST_K},0)),"")'


rows = {}
spec = [
    ("Revenue", lambda c: f"=IF({has('rev2', c)}>0,{flow('rev2', c)},{flow('rev1', c)})/1e6", M),
    ("Gross profit", lambda c: f"={flow('gp', c)}/1e6", M),
    ("Sales and marketing", lambda c: f"={flow('sm', c)}/1e6", M),
    ("Research and development", lambda c: f"={flow('rd', c)}/1e6", M),
    ("General and administrative", lambda c: f"={flow('ga', c)}/1e6", M),
    ("Operating income (GAAP)", lambda c: f"={flow('oi', c)}/1e6", M),
    ("Net income (GAAP)", lambda c: f"={flow('ni', c)}/1e6", M),
    ("Cash from operations", lambda c: f"=IF({has('cfo', c)}>0,{flow('cfo', c)},{flow('cfo_cont', c)})/1e6", M),
    ("Capital expenditure", lambda c: f"={flow('capex', c)}/1e6", M),
    ("Capitalised software", lambda c: f"={flow('capsw', c)}/1e6", M),
    ("Free cash flow", lambda c: f"={c}{{cfo}}-{c}{{capex}}-{c}{{capsw}}", M),
    ("Stock based compensation", lambda c: f"={flow('sbc', c)}/1e6", M),
    ("Free cash flow after stock pay", lambda c: f"={c}{{fcf}}-{c}{{sbc}}", M),
    ("Share buybacks", lambda c: f"={flow('buyback', c)}/1e6", M),
    ("Shares outstanding, year end (M)", lambda c: f"={yend('shares_out', c)}/1e6", M),
    ("Customers, year end", lambda c: f"={kpi('B', c)}", N),
    ("Revenue per customer ($)", lambda c: f"={kpi('C', c)}", N),
    ("Net revenue retention", lambda c: f"={kpi('D', c)}", P),
    ("", None, None),
    ("Revenue growth", lambda c, p: f"=IFERROR({c}{{rev}}/{p}{{rev}}-1,\"\")", P),
    ("Customer growth", lambda c, p: f"=IFERROR({c}{{cust}}/{p}{{cust}}-1,\"\")", P),
    ("Revenue per customer growth", lambda c, p: f"=IFERROR({c}{{arpc}}/{p}{{arpc}}-1,\"\")", P),
    ("Gross margin", lambda c: f"={c}{{gp}}/{c}{{rev}}", P),
    ("Operating margin (GAAP)", lambda c: f"={c}{{oi}}/{c}{{rev}}", P),
    ("Operating margin, stock pay added back", lambda c: f"=({c}{{oi}}+{c}{{sbc}})/{c}{{rev}}", P),
    ("Free cash flow margin", lambda c: f"={c}{{fcf}}/{c}{{rev}}", P),
    ("Free cash flow after stock pay margin", lambda c: f"={c}{{fcfa}}/{c}{{rev}}", P),
    ("Stock pay as % of revenue", lambda c: f"={c}{{sbc}}/{c}{{rev}}", P),
    ("Stock pay as % of free cash flow", lambda c: f"=IF({c}{{fcf}}>0,{c}{{sbc}}/{c}{{fcf}},\"\")", P),
    ("Sales and marketing % of revenue", lambda c: f"={c}{{sm}}/{c}{{rev}}", P),
    ("Rule of 40 (growth + FCF margin)", lambda c, p: f"=IFERROR({c}{{rev}}/{p}{{rev}}-1+{c}{{fcf}}/{c}{{rev}},\"\")", P),
    ("Rule of 40 after stock pay", lambda c, p: f"=IFERROR({c}{{rev}}/{p}{{rev}}-1+{c}{{fcfa}}/{c}{{rev}},\"\")", P),
    ("Rebuilt subscription revenue / revenue", lambda c, p: f"=IFERROR(({c}{{cust}}+{p}{{cust}})/2*{c}{{arpc}}/1e6/{c}{{rev}},\"\")", P),
]
tags = {"Revenue": "rev", "Gross profit": "gp", "Sales and marketing": "sm", "Operating income (GAAP)": "oi",
        "Cash from operations": "cfo", "Capital expenditure": "capex", "Capitalised software": "capsw",
        "Free cash flow": "fcf", "Stock based compensation": "sbc", "Free cash flow after stock pay": "fcfa",
        "Customers, year end": "cust", "Revenue per customer ($)": "arpc"}
for i, (label, _, _) in enumerate(spec, 5):
    if label in tags:
        rows[tags[label]] = i
for i, (label, fn, fmt) in enumerate(spec, 5):
    a.cell(i, 1, label).font = BOLD if label in ("Revenue", "Free cash flow", "Free cash flow after stock pay") else BASE
    if fn is None:
        continue
    for j, y in enumerate(YEARS, 2):
        col = get_column_letter(j)
        prev = get_column_letter(j - 1)
        if fn.__code__.co_argcount == 2:
            if j == 2:
                continue
            formula = fn(col, prev)
        else:
            formula = fn(col)
        c = a.cell(i, j, formula.format(**rows))
        c.font, c.number_format = BASE, fmt
a.freeze_panes = "B5"
ROW = {label: i for i, (label, _, _) in enumerate(spec, 5)}
COL = {y: get_column_letter(j) for j, y in enumerate(YEARS, 2)}

# ------------------------------------------------------------------ Check figures
ck = wb.create_sheet("Check figures")
ck["A1"], ck["A1"].font = "Check figures: Excel model v independent Python (checks.py) v the dashboard", BOLD
ck["A2"], ck["A2"].font = "Python values are written in by checks.py. Difference should be 0.", GREY
for i, h in enumerate(["Check", "Excel", "Python (checks.py)", "Difference"], 1):
    c = ck.cell(4, i, h); c.font, c.fill = BOLD, HEAD


def ref(label, y, scale=1):
    s = f"'Annual model'!{COL[y]}{ROW[label]}"
    return f"={s}*{scale}" if scale != 1 else f"={s}"


checks = [
    ("Revenue 2025 ($M)", ref("Revenue", 2025)),
    ("Revenue growth 2025 (%)", ref("Revenue growth", 2025, 100)),
    ("Customers 2025", ref("Customers, year end", 2025)),
    ("Customer growth 2025 (%)", ref("Customer growth", 2025, 100)),
    ("Revenue per customer 2025 ($)", ref("Revenue per customer ($)", 2025)),
    ("Revenue per customer growth 2025 (%)", ref("Revenue per customer growth", 2025, 100)),
    ("Free cash flow 2025 ($M)", ref("Free cash flow", 2025)),
    ("Free cash flow margin 2025 (%)", ref("Free cash flow margin", 2025, 100)),
    ("Stock based pay 2025 ($M)", ref("Stock based compensation", 2025)),
    ("Stock based pay as % of free cash flow 2025", ref("Stock pay as % of free cash flow", 2025, 100)),
    ("Free cash flow after stock pay 2025 ($M)", ref("Free cash flow after stock pay", 2025)),
    ("Free cash flow after stock pay margin 2025 (%)", ref("Free cash flow after stock pay margin", 2025, 100)),
    ("Operating income 2025 ($M)", ref("Operating income (GAAP)", 2025)),
    ("Sales and marketing % of revenue 2022", ref("Sales and marketing % of revenue", 2022, 100)),
    ("Sales and marketing % of revenue 2025", ref("Sales and marketing % of revenue", 2025, 100)),
    ("Net revenue retention 2021 (%)", ref("Net revenue retention", 2021, 100)),
    ("Net revenue retention 2025 (%)", ref("Net revenue retention", 2025, 100)),
    ("Share buybacks 2025 ($M)", ref("Share buybacks", 2025)),
    ("Rule of 40, 2025", ref("Rule of 40 (growth + FCF margin)", 2025, 100)),
    ("Rule of 40 after stock pay, 2025", ref("Rule of 40 after stock pay", 2025, 100)),
]
for r, (label, formula) in enumerate(checks, 5):
    ck.cell(r, 1, label).font = BASE
    c = ck.cell(r, 2, formula); c.font, c.number_format = Font(name="Arial", size=10, color="008000"), "#,##0.0000"
    ck.cell(r, 3).number_format = "#,##0.0000"
    ck.cell(r, 3).font = BASE
    c = ck.cell(r, 4, f'=IF(C{r}="","",ROUND(B{r}-C{r},3))'); c.font, c.number_format = BASE, "#,##0.000"
ck.column_dimensions["A"].width = 48
for col in "BCD":
    ck.column_dimensions[col].width = 18

wb.move_sheet("Check figures", offset=-3)
wb.move_sheet("Annual model", offset=-2)
wb.active = 0
wb.save(HERE / "hubspot_model.xlsx")
print("Wrote hubspot_model.xlsx")
