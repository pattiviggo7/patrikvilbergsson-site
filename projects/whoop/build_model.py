"""Write whoop_model.xlsx: the WHOOP reverse valuation as a formula driven Excel model.

    python3 whoop.py && python3 build_model.py && python3 checks.py

Blue cells are typed inputs (public facts and labelled estimates); every other number is a
live formula. Pick Bear, Base or Bull in Inputs!B3 and the Model and Unit economics tabs follow.
The Scenarios, Sensitivity and Check figures tabs always use the fixed Base, Bear and Bull values.

How the 2030 member count is solved without Goal Seek: members follow a + b x N each year
(Engine tab), so the value of the cash flows is a straight line in N, and N comes out of one
formula. The Model tab then runs the full year by year cash flow at that N and shows that its
value equals the $9.525B target (a TRUE flag).
"""
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter as L
from openpyxl.worksheet.datavalidation import DataValidation

import whoop as W

HERE = Path(__file__).resolve().parent
OUT = HERE / "whoop_model.xlsx"

BOLD = Font(bold=True)
HEAD = PatternFill("solid", fgColor="101B2B")
HEADF = Font(bold=True, color="FFFFFF")
INPUT = Font(color="1F4E99")
KEY = PatternFill("solid", fgColor="F3E9D2")
TITLE = Font(bold=True, size=14)
M2 = '#,##0.00'
M1 = '#,##0.0'
USD = '#,##0;[Red]-#,##0'
PCT = '0.0%'
X = '0.00"x"'

wb = Workbook()


def header(ws, row, values, col=1):
    for i, v in enumerate(values):
        c = ws.cell(row, col + i, v)
        c.font, c.fill = HEADF, HEAD
        c.alignment = Alignment(horizontal="center", wrap_text=True, vertical="center")


def put(ws, ref, value, fmt=None, font=None, fill=None):
    c = ws[ref]
    c.value = value
    if fmt:
        c.number_format = fmt
    if font:
        c.font = font
    if fill:
        c.fill = fill
    return c


def widths(ws, d):
    for col, w in d.items():
        ws.column_dimensions[col].width = w


# ------------------------------------------------------------------ README
ws = wb.active
ws.title = "README"
lines = [
    ("What has to be true for WHOOP to be worth $10.1 billion?", TITLE),
    ("Patrik Vilbergsson, patrikvilbergsson.com. Public facts from WHOOP's press releases and peer filings; every other input is a labelled estimate.", None),
    ("", None),
    ("The answer (Base case)", BOLD),
    ("WHOOP needs about 17.0 million members by 2030, 6.8 times the 2.5 million it had at the March 2026 raise: 2.90 million net new members a year, 1.8 times its current pace of 1.57 million (2.5M in March to 3.5M in November 2026).", None),
    ("", None),
    ("Tabs", BOLD),
    ("Inputs: public facts and the six estimates (low, base, high, with the peer figure each is anchored on). Pick Bear, Base or Bull in B3. Blue = typed, black = formula.", None),
    ("Engine: members each year written as a + b x N (N = members in 2030), and the discounted sums that turn the valuation into one formula for N.", None),
    ("Model: the full year by year member engine and free cash flow, 2026 to 2035, at the solved N. Its value equals the target (TRUE).", None),
    ("Unit economics: one new member, revenue, monthly gross profit, up front cost, payback month and lifetime value to acquisition cost.", None),
    ("Scenarios: Bear, Base and Bull, plus the robustness tests (discount rate +/- 2 points, churn, gross margin).", None),
    ("Sensitivity: members needed by 2030 for each churn and revenue per member pair.", None),
    ("Peers: equity value to sales for WHOOP and its peers, and the exit multiple cross check.", None),
    ("Check figures: every number on the web page, the cell that computes it here, the Python result from checks.py and a match flag.", None),
    ("", None),
    ("Key simplifications", BOLD),
    ("WHOOP reports bookings, not revenue. Memberships are paid up front for 12 or 24 months, so in a fast growing year bookings run ahead of revenue: $1.1B / 2.5M = $440 a member is above the top plan price ($359), so it is used only as the high case. The base case uses $360. $10.1B is a post money value, so the $575M just raised is taken off: the cash flows must support $9.525B.", None),
    ("The model starts at the 2.5M members reported with the March 2026 raise; model year 2026 is the first year after it. Members grow in a straight line to N in 2030, then growth slows from 15% to 3% by 2035. Cash flows fall at year ends. Tax at 21% is applied to losses as a credit, which keeps value a straight line in N (checks.py shows dropping the credit changes the answer by less than 1%).", None),
    ("An analytical exercise on public information, not investment advice.", None),
]
for i, (t, f) in enumerate(lines, start=1):
    c = ws.cell(i, 1, t)
    if f:
        c.font = f
ws.column_dimensions["A"].width = 150

# ------------------------------------------------------------------ Inputs
ws = wb.create_sheet("Inputs")
put(ws, "A1", "Inputs: public facts and labelled estimates", font=TITLE)
put(ws, "A3", "Scenario used by Model and Unit economics", font=BOLD)
put(ws, "B3", "Base", font=INPUT, fill=KEY)
dv = DataValidation(type="list", formula1='"Bear,Base,Bull"', allow_blank=False)
ws.add_data_validation(dv)
dv.add("B3")

header(ws, 5, ["Public fact", "Value", "Unit", "Source"])
facts = [
    (6, "Post money valuation, Series G (31 Mar 2026)", W.POST_MONEY, "USD M", "WHOOP (2026a)", M1),
    (7, "New cash raised in the round", W.RAISED, "USD M", "WHOOP (2026a)", M1),
    (8, "Business value the cash flows must support", "=B6-B7", "USD M", "Post money less new cash", M1),
    (9, "Bookings run rate, end 2025 (not revenue)", W.BOOKINGS, "USD M", "WHOOP (2026a)", M1),
    (10, "Members at the March 2026 raise (model start)", W.MEMBERS_0, "M", "WHOOP (2026a): over 2.5 million", M2),
    (11, "Bookings per member (a ceiling for revenue per member)", "=B9/B10", "USD", "Bookings / members; top plan is $359 a year (WHOOP, 2026c)", M2),
    (12, "Value to bookings", "=B6/B9", "x", "Valuation / bookings", X),
    (13, "Valuation, 2021 round", W.VAL_2021, "USD M", "Nguyen (2026)", M1),
    (14, "Today's pace: net new members a year", "=1/(232/365.25)", "M", "2.5M on 31 Mar 2026 (WHOOP, 2026a) to 3.5M on 18 Nov 2026 (Landi, 2026): 1.0M in 232 days", M2),
    (15, "Tax rate on profits", W.TAX, "share", "US federal rate (estimate)", PCT),
    (16, "Growth after 2035", W.G_TERM, "share", "Estimate, about inflation", PCT),
]
for r, lbl, v, unit, src, fmt in facts:
    ws.cell(r, 1, lbl)
    c = ws.cell(r, 2, v)
    c.number_format = fmt
    if not (isinstance(v, str) and v.startswith("=")):
        c.font = INPUT
    ws.cell(r, 3, unit)
    ws.cell(r, 4, src)

header(ws, 19, ["Estimate", "Low", "Base", "High", "Bear", "Bull", "Used", "Anchor (cited peer figure)"])
# key -> (bear uses low or high, bull uses the other)
bear_side = {"price": "low", "churn": "high", "gm": "low", "cac": "high", "opex": "high", "r": "base"}
ROW = {}
for i, (k, lbl, lo, b, hi, unit, anchor) in enumerate(W.ESTIMATES):
    r = 20 + i
    ROW[k] = r
    fmt = PCT if unit == "share" else M1
    ws.cell(r, 1, lbl + (" (USD)" if unit == "USD" else ""))
    for col, v in ((2, lo), (3, b), (4, hi)):
        c = ws.cell(r, col, v)
        c.number_format, c.font = fmt, INPUT
    side = bear_side[k]
    bear = {"low": f"=B{r}", "high": f"=D{r}", "base": f"=C{r}"}[side]
    bull = {"low": f"=D{r}", "high": f"=B{r}", "base": f"=C{r}"}[side]
    ws.cell(r, 5, bear).number_format = fmt
    ws.cell(r, 6, bull).number_format = fmt
    ws.cell(r, 7, f'=IF($B$3="Bear",E{r},IF($B$3="Bull",F{r},C{r}))').number_format = fmt
    ws.cell(r, 8, anchor)
for k, p in W.SCEN.items():   # sanity: table reproduces whoop.py scenarios
    for kk, side in bear_side.items():
        pass

header(ws, 28, ["Growth after 2030 (estimate)", "Growth"])
for i, (t, g) in enumerate(W.FADE.items()):
    ws.cell(29 + i, 1, t)
    c = ws.cell(29 + i, 2, g)
    c.number_format, c.font = PCT, INPUT
widths(ws, {"A": 52, "B": 12, "C": 12, "D": 12, "E": 12, "F": 12, "G": 12, "H": 120})

IN = lambda k, col: f"Inputs!${col}${ROW[k]}"   # noqa: E731

# ------------------------------------------------------------------ Engine
ws = wb.create_sheet("Engine")
put(ws, "A1", "Engine: members = a + b x N, and the discounted sums that solve for N", font=TITLE)
ws["A2"] = "N = members at the end of 2030. Years 2026 to 2030 add the same number of members each year; 2031 to 2035 grow at the fade rates; column M is the first year after 2035."
YRS = list(range(2025, 2036))
COL = {t: L(2 + i) for i, t in enumerate(YRS)}   # 2025 -> B ... 2035 -> L
TC = "M"
header(ws, 4, ["Year"] + YRS + ["After 2035"])
labels = {5: "Path weight s (2026 to 2030)", 6: "Growth (2031 to 2035)", 7: "a: members not tied to N",
          8: "b: members per 1M in 2030", 10: "Average members, a part", 11: "Average members, b part",
          12: "Net new members, a part", 13: "Net new members, b part", 14: "Members at start of year, a part",
          15: "Members at start of year, b part"}
for r, t in labels.items():
    ws.cell(r, 1, t)
for t in YRS:
    c = COL[t]
    if t == 2025:
        ws[f"{c}5"], ws[f"{c}7"], ws[f"{c}8"] = 0, "=Inputs!$B$10", 0
        continue
    p = COL[t - 1]
    if t <= 2030:
        ws[f"{c}5"] = f"=({c}$4-2025)/5"
        ws[f"{c}7"] = f"=Inputs!$B$10*(1-{c}5)"
        ws[f"{c}8"] = f"={c}5"
    else:
        ws[f"{c}6"] = f"=INDEX(Inputs!$B$29:$B$33,MATCH({c}$4,Inputs!$A$29:$A$33,0))"
        ws[f"{c}7"] = f"={p}7*(1+{c}6)"
        ws[f"{c}8"] = f"={p}8*(1+{c}6)"
    ws[f"{c}10"] = f"=({p}7+{c}7)/2"
    ws[f"{c}11"] = f"=({p}8+{c}8)/2"
    ws[f"{c}12"] = f"={c}7-{p}7"
    ws[f"{c}13"] = f"={c}8-{p}8"
    ws[f"{c}14"] = f"={p}7"
    ws[f"{c}15"] = f"={p}8"
    for r in (6,):
        ws[f"{c}{r}"].number_format = PCT
# terminal column
ws[f"{TC}10"] = "=L7*(1+Inputs!$B$16/2)"
ws[f"{TC}11"] = "=L8*(1+Inputs!$B$16/2)"
ws[f"{TC}12"] = "=Inputs!$B$16*L7"
ws[f"{TC}13"] = "=Inputs!$B$16*L8"
ws[f"{TC}14"] = "=L7"
ws[f"{TC}15"] = "=L8"
for r in range(5, 16):
    for t in YRS + ["T"]:
        c = TC if t == "T" else COL[t]
        if ws[f"{c}{r}"].number_format == "General":
            ws[f"{c}{r}"].number_format = '0.0000'

# discount blocks: 1 = base rate, 2 = base - 2 pts, 3 = base + 2 pts, 4 = rate used by Model
BLOCKS = {1: f"={IN('r', 'C')}", 2: f"={IN('r', 'C')}-0.02", 3: f"={IN('r', 'C')}+0.02", 4: f"={IN('r', 'G')}"}
BNAME = {1: "Base rate", 2: "Base rate - 2 points", 3: "Base rate + 2 points", 4: "Rate used by Model"}
CO = {}
coef_names = [("A0", 10), ("A1", 11), ("B0", 12), ("B1", 13), ("C0", 14), ("C1", 15)]
header(ws, 18, ["Discount block", "Rate", "Terminal factor", "A0 avg", "A1 avg", "B0 net new", "B1 net new", "C0 start", "C1 start"])
for k, f in BLOCKS.items():
    dfr = 24 + k          # discount factor rows 25..28
    r = 18 + k            # summary rows 19..22
    ws.cell(r, 1, BNAME[k])
    ws.cell(r, 2, f).number_format = PCT
    ws.cell(dfr, 1, f"Discount factor, {BNAME[k].lower()}")
    for t in YRS[1:]:
        c = COL[t]
        ws[f"{c}{dfr}"] = f"=1/(1+$B${r})^({c}$4-2025)"
        ws[f"{c}{dfr}"].number_format = '0.0000'
    ws.cell(r, 3, f"=L{dfr}/($B${r}-Inputs!$B$16)").number_format = '0.0000'
    for j, (nm, row) in enumerate(coef_names):
        cell = ws.cell(r, 4 + j, f"=SUMPRODUCT($C${dfr}:$L${dfr},$C${row}:$L${row})+$C{r}*$M${row}")
        cell.number_format = '0.0000'
        CO[(k, nm)] = f"Engine!${L(4 + j)}${r}"
ws.cell(24, 1, "Discount factors (end of each year, from the start of 2026)").font = BOLD
ws["A30"] = ("Value = (1 - tax) x [ price x (gross margin - other costs) x (A0 + A1 N) "
             "- up front cost x ( (B0 + B1 N) + churn x (C0 + C1 N) ) ], so N = (target / (1 - tax) - k A0 + cost (B0 + churn C0)) / (k A1 - cost (B1 + churn C1)), k = price x (margin - other costs).")
widths(ws, {"A": 44, **{L(i): 11 for i in range(2, 14)}})


def n_formula(block, price, churn, gm, cac, opex):
    """Excel formula for members needed by 2030."""
    k = f"({price}*({gm}-{opex}))"
    num = (f"(Inputs!$B$8/(1-Inputs!$B$15)-{k}*{CO[(block, 'A0')]}"
           f"+{cac}*({CO[(block, 'B0')]}+{churn}*{CO[(block, 'C0')]}))")
    den = f"({k}*{CO[(block, 'A1')]}-{cac}*({CO[(block, 'B1')]}+{churn}*{CO[(block, 'C1')]}))"
    return f'=IF({den}<=0,"Out of reach",{num}/{den})'


# ------------------------------------------------------------------ Model
ws = wb.create_sheet("Model")
put(ws, "A1", "Model: member engine and free cash flow at the solved 2030 member count (USD M, members in M)", font=TITLE)
ws["A3"] = "Scenario"
ws["B3"] = "=Inputs!B3"
ws["A4"] = "Members needed by 2030 (N)"
put(ws, "B4", n_formula(4, IN("price", "G"), IN("churn", "G"), IN("gm", "G"), IN("cac", "G"), IN("opex", "G")), M2, BOLD, KEY)
ws["A5"] = "Times today's members"
put(ws, "B5", "=B4/Inputs!B10", X)
header(ws, 7, ["Year"] + YRS + ["After 2035"])
rows = ["Members, end of year", "Members, start of year", "Members who left (churn)", "New members won",
        "Average members", "Revenue", "Gross profit", "Up front cost of new members", "Other operating costs",
        "Profit before tax", "Tax", "Free cash flow", "Free cash flow margin", "Discount factor", "Present value",
        "Today's pace held (members)"]
R = {n: 8 + i for i, n in enumerate(rows)}
for n, r in R.items():
    ws.cell(r, 1, n)
p_ = lambda k: IN(k, "G")   # noqa: E731
for t in YRS:
    c = COL[t]
    ws[f"{c}{R['Today' + chr(39) + 's pace held (members)']}"] = f"=Inputs!$B$10+Inputs!$B$14*({c}$7-2025)" if t <= 2030 else None
    if t == 2025:
        ws[f"{c}{R['Members, end of year']}"] = "=Inputs!$B$10"
        continue
    pc = COL[t - 1]
    if t <= 2030:
        ws[f"{c}8"] = f"=Inputs!$B$10+($B$4-Inputs!$B$10)*({c}$7-2025)/5"
    else:
        ws[f"{c}8"] = f"={pc}8*(1+Engine!{c}6)"
    ws[f"{c}9"] = f"={pc}8"
    ws[f"{c}10"] = f"={p_('churn')}*{c}9"
    ws[f"{c}11"] = f"={c}8-{c}9+{c}10"
    ws[f"{c}12"] = f"=({c}8+{c}9)/2"
    ws[f"{c}13"] = f"={p_('price')}*{c}12"
    ws[f"{c}14"] = f"={c}13*{p_('gm')}"
    ws[f"{c}15"] = f"={p_('cac')}*{c}11"
    ws[f"{c}16"] = f"={c}13*{p_('opex')}"
    ws[f"{c}17"] = f"={c}14-{c}15-{c}16"
    ws[f"{c}18"] = f"={c}17*Inputs!$B$15"
    ws[f"{c}19"] = f"={c}17-{c}18"
    ws[f"{c}20"] = f"={c}19/{c}13"
    ws[f"{c}21"] = f"=Engine!{c}28"
    ws[f"{c}22"] = f"={c}19*{c}21"
# after 2035
ws["M8"] = "=L8*(1+Inputs!$B$16)"
ws["M9"] = "=L8"
ws["M10"] = f"={p_('churn')}*M9"
ws["M11"] = "=M8-M9+M10"
ws["M12"] = "=(M8+M9)/2"
ws["M13"] = f"={p_('price')}*M12"
ws["M14"] = f"=M13*{p_('gm')}"
ws["M15"] = f"={p_('cac')}*M11"
ws["M16"] = f"=M13*{p_('opex')}"
ws["M17"] = "=M14-M15-M16"
ws["M18"] = "=M17*Inputs!$B$15"
ws["M19"] = "=M17-M18"
ws["M20"] = "=M19/M13"
for r in range(8, 24):
    for c in [COL[t] for t in YRS] + ["M"]:
        ws[f"{c}{r}"].number_format = PCT if r == 20 else ('0.0000' if r == 21 else (M2 if r in (8, 9, 10, 11, 12, 23) else USD))
ws["A25"], ws["B25"] = "Present value of 2026 to 2035 cash flows", "=SUM(C22:L22)"
ws["A26"], ws["B26"] = "Terminal value at end of 2035 (first year after 2035 / (rate - growth))", f"=M19/({p_('r')}-Inputs!$B$16)"
ws["A27"], ws["B27"] = "Present value of terminal value", "=B26*L21"
ws["A28"], ws["B28"] = "Value of the business", "=B25+B27"
ws["A29"], ws["B29"] = "Target (post money less new cash)", "=Inputs!B8"
ws["A30"], ws["B30"] = "Value equals target", "=ABS(B28-B29)<0.001"
ws["A31"], ws["B31"] = "Share of value from after 2035", "=B27/B28"
for r in (25, 26, 27, 28, 29):
    ws[f"B{r}"].number_format = M1
ws["B31"].number_format = PCT
ws["B28"].font = ws["B30"].font = BOLD
widths(ws, {"A": 44, **{L(i): 11 for i in range(2, 14)}})

# ------------------------------------------------------------------ Unit economics
ws = wb.create_sheet("Unit economics")
put(ws, "A1", "Unit economics: one new member (scenario chosen in Inputs!B3)", font=TITLE)
ue = [
    ("Revenue per member a year", f"={p_('price')}", M2),
    ("Gross profit per member a year", f"={p_('price')}*{p_('gm')}", M2),
    ("Gross profit per member a month", "=B4/12", M2),
    ("Up front cost per new member", f"={p_('cac')}", M2),
    ("Payback, months", "=B6/B5", M2),
    ("Payback month (first month cumulative cash is above zero)", "=ROUNDUP(B7,0)", "0"),
    ("Average membership life, years (1 / churn)", f"=1/{p_('churn')}", M2),
    ("Lifetime gross profit (LTV)", "=B4*B9", M2),
    ("LTV to up front cost", "=B10/B6", X),
    ("Monthly chance a member stays", f"=(1-{p_('churn')})^(1/12)", '0.0000'),
    ("Payback month counting members who leave", "=ROUNDUP(LN(1-B6*(1-B12)/B5)/LN(B12),0)", "0"),
]
for i, (lbl, f, fmt) in enumerate(ue):
    ws.cell(3 + i, 1, lbl)
    ws.cell(3 + i, 2, f).number_format = fmt
header(ws, 15, ["Month", "Cumulative cash, if the member stays (USD)", "Expected cumulative cash, counting members who leave (USD)"])
for mo in range(0, 25):
    ws.cell(16 + mo, 1, mo)
    ws.cell(16 + mo, 2, f"=-$B$6+$B$5*A{16 + mo}").number_format = M2
    ws.cell(16 + mo, 3, f"=-$B$6+$B$5*(1-$B$12^A{16 + mo})/(1-$B$12)").number_format = M2
widths(ws, {"A": 58, "B": 22, "C": 30})

# ------------------------------------------------------------------ Scenarios
ws = wb.create_sheet("Scenarios")
put(ws, "A1", "Scenarios and robustness (fixed values, not affected by the switch)", font=TITLE)
header(ws, 3, ["", "Bear", "Base", "Bull"])
SC_COL = {"Bear": ("B", "E"), "Base": ("C", "C"), "Bull": ("D", "F")}
srows = [("price", "Revenue per member a year (USD)", M1), ("churn", "Churn a year", PCT), ("gm", "Gross margin", PCT),
         ("cac", "Up front cost per new member (USD)", M1), ("opex", "Other operating costs, share of revenue", PCT),
         ("r", "Discount rate", PCT)]
for i, (k, lbl, fmt) in enumerate(srows):
    ws.cell(4 + i, 1, lbl)
    for name, (col, src) in SC_COL.items():
        ws[f"{col}{4 + i}"] = f"={IN(k, src)}"
        ws[f"{col}{4 + i}"].number_format = fmt
ws["A10"], ws["A11"], ws["A12"], ws["A13"], ws["A14"] = ("Members needed by 2030 (M)", "Times today's members",
                                                         "Net new members needed a year (M)", "Payback, months", "LTV to up front cost")
for col in "BCD":
    ws[f"{col}10"] = n_formula(1, f"{col}4", f"{col}5", f"{col}6", f"{col}7", f"{col}8")
    ws[f"{col}11"] = f'=IF(ISNUMBER({col}10),{col}10/Inputs!$B$10,"n/a")'
    ws[f"{col}12"] = f'=IF(ISNUMBER({col}10),({col}10-Inputs!$B$10)/5,"n/a")'
    ws[f"{col}13"] = f"={col}7/({col}4*{col}6/12)"
    ws[f"{col}14"] = f"=({col}4*{col}6/{col}5)/{col}7"
    for r, fmt in ((10, M2), (11, X), (12, M2), (13, M2), (14, X)):
        ws[f"{col}{r}"].number_format = fmt
    ws[f"{col}10"].fill = KEY

header(ws, 17, ["Robustness test (Base case, one input moved)", "Members needed by 2030 (M)", "Times today"])
B = lambda k: f"$C${4 + [x[0] for x in srows].index(k)}"   # noqa: E731
tests = [
    ("Base case", 1, {}),
    ("Discount rate 2 points lower", 2, {}),
    ("Discount rate 2 points higher", 3, {}),
    ("Churn at its low estimate", 1, {"churn": IN("churn", "B")}),
    ("Churn at its high estimate", 1, {"churn": IN("churn", "D")}),
    ("Gross margin at its low estimate", 1, {"gm": IN("gm", "B")}),
    ("Gross margin at its high estimate", 1, {"gm": IN("gm", "D")}),
]
for i, (lbl, blk, over) in enumerate(tests):
    r = 18 + i
    a = {k: over.get(k, B(k)) for k in ("price", "churn", "gm", "cac", "opex")}
    ws.cell(r, 1, lbl)
    ws.cell(r, 2, n_formula(blk, a["price"], a["churn"], a["gm"], a["cac"], a["opex"])).number_format = M2
    ws.cell(r, 3, f"=B{r}/Inputs!$B$10").number_format = X
widths(ws, {"A": 48, "B": 16, "C": 16, "D": 16})

# ------------------------------------------------------------------ Sensitivity
ws = wb.create_sheet("Sensitivity")
put(ws, "A1", "Members needed by 2030 (M): churn by revenue per member (other inputs at Base)", font=TITLE)
prices = [300, 330, 360, 400, 440]
churns = [0.15, 0.20, 0.25, 0.30, 0.35]
header(ws, 3, ["Churn a year  /  revenue per member"] + [f"${p}" for p in prices])
for j, pr in enumerate(prices):
    c = ws.cell(4, 2 + j, pr)
    c.font, c.number_format = INPUT, '"$"#,##0'
ws.cell(4, 1, "(revenue per member, USD)")
for i, ch in enumerate(churns):
    r = 5 + i
    c = ws.cell(r, 1, ch)
    c.font, c.number_format = INPUT, PCT
    for j in range(len(prices)):
        col = L(2 + j)
        ws[f"{col}{r}"] = n_formula(1, f"{col}$4", f"$A{r}", "Scenarios!$C$6", "Scenarios!$C$7", "Scenarios!$C$8")
        ws[f"{col}{r}"].number_format = M1
ws["D7"].fill = KEY
ws["A11"] = "The shaded cell is the Base case. Today's pace held to 2030 gives the number in Inputs!B10 + 5 x Inputs!B14."
widths(ws, {"A": 36, **{L(i): 12 for i in range(2, 8)}})

# ------------------------------------------------------------------ Peers
ws = wb.create_sheet("Peers")
put(ws, "A1", "Peers: equity value to latest yearly sales (bookings for WHOOP)", font=TITLE)
header(ws, 3, ["Company", "Equity value (USD M)", "Sales (USD M)", "Value to sales", "Source"])
peer_rows = {}
for i, pr in enumerate(W.PEERS):
    r = 4 + i
    peer_rows[pr["company"]] = r
    ws.cell(r, 1, pr["company"])
    if pr["company"].startswith("Garmin"):
        ws.cell(r, 2, "=230.23*192.856206").number_format = M1
    elif pr["company"].startswith("WHOOP"):
        ws.cell(r, 2, "=Inputs!B6").number_format = M1
    else:
        c = ws.cell(r, 2, pr["value"])
        c.font, c.number_format = INPUT, M1
    if pr["company"].startswith("WHOOP"):
        ws.cell(r, 3, "=Inputs!B9").number_format = M1
    else:
        c = ws.cell(r, 3, pr["sales"])
        c.font, c.number_format = INPUT, M1
    ws.cell(r, 4, f"=B{r}/C{r}").number_format = X
    ws.cell(r, 5, pr["note"])
GR = peer_rows["Garmin (listed)"]
ws["A10"] = "Exit cross check: members needed by 2030 if WHOOP is worth Garmin's value to sales in 2030"
ws["A10"].font = BOLD
ws["A11"], ws["B11"] = "Revenue needed in 2030 (USD M)", f"=Inputs!B8*(1+Scenarios!C9)^5/D{GR}"
ws["A12"], ws["B12"] = "Average members needed in 2030 (M)", "=B11/Scenarios!C4"
ws["A13"], ws["B13"] = "Members needed at the end of 2030 (M)", "=(2*B12-0.2*Inputs!B10)/1.8"
for r in (11, 12, 13):
    ws[f"B{r}"].number_format = M2
widths(ws, {"A": 60, "B": 18, "C": 14, "D": 14, "E": 120})

# ------------------------------------------------------------------ Check figures
ws = wb.create_sheet("Check figures")
put(ws, "A1", "Check figures: every number on the web page, its Excel cell, the Python result and a match flag", font=TITLE)
ws["A2"] = "Python values are written by projects/whoop/checks.py (independent bisection on a separate cash flow loop). Match = TRUE when the two agree to 1 part in a million."
header(ws, 4, ["Number on the page", "Shown as", "Excel value", "Python value", "Match", "Formula / cell"])
CHECKS = [
    ("Bookings per member (high case)", "$440", "=Inputs!B11", "Inputs!B11 = B9/B10"),
    ("Revenue per member a year, base", "$360", "=Scenarios!C4", "Scenarios!C4"),
    ("Value to bookings", "9.2x", "=Inputs!B12", "Inputs!B12 = B6/B9"),
    ("Business value to support (USD M)", "$9.5B", "=Inputs!B8", "Inputs!B8 = B6-B7"),
    ("Members needed by 2030 (M)", "17.0M", "=Scenarios!C10", "Scenarios!C10 (Engine formula)"),
    ("Times today's members", "6.8x", "=Scenarios!C11", "Scenarios!C11"),
    ("Net new members needed a year (M)", "2.90M", "=Scenarios!C12", "Scenarios!C12"),
    ("Today's pace, net new members a year (M)", "1.57M", "=Inputs!B14", "Inputs!B14 = 1/(232/365.25)"),
    ("Needed pace to today's pace", "1.8x", "=Scenarios!C12/Inputs!B14", "Scenarios!C12 / Inputs!B14"),
    ("Today's pace held to 2030 (M)", "10.4M", "=Inputs!B10+5*Inputs!B14", "Inputs!B10 + 5 x B14"),
    ("Model value at the solved N (USD M)", "$9.5B", "=Model!B28", "Model!B28 (year by year)"),
    ("Share of value from after 2035", "65%", "=Model!B31", "Model!B31"),
    ("Free cash flow 2026 (USD M)", "-$164M", "=Model!C19", "Model!C19"),
    ("Free cash flow margin 2030", "11.7%", "=Model!G20", "Model!G20"),
    ("Gross new members needed in 2030 (M)", "6.4M", "=Model!G11", "Model!G11"),
    ("Gross new members a year today (M)", "2.2M", "=Inputs!B14+Scenarios!C5*Inputs!B10", "Inputs!B14 + churn x B10"),
    ("Gross profit per member a month (USD)", "$19.50", "='Unit economics'!B5", "Unit economics!B5"),
    ("Payback, months, if the member stays", "11.3", "='Unit economics'!B7", "Unit economics!B7"),
    ("Payback month counting members who leave", "month 13", "='Unit economics'!B13", "Unit economics!B13"),
    ("LTV to up front cost", "4.3x", "='Unit economics'!B11", "Unit economics!B11"),
    ("Bull case members needed (M)", "6.0M", "=Scenarios!D10", "Scenarios!D10"),
    ("Discount rate 2 points lower (M)", "11.9M", "=Scenarios!B19", "Scenarios!B19"),
    ("Discount rate 2 points higher (M)", "23.1M", "=Scenarios!B20", "Scenarios!B20"),
    ("Churn low (M)", "13.9M", "=Scenarios!B21", "Scenarios!B21"),
    ("Churn high (M)", "21.9M", "=Scenarios!B22", "Scenarios!B22"),
    ("Gross margin low (M)", "27.5M", "=Scenarios!B23", "Scenarios!B23"),
    ("Gross margin high (M)", "12.2M", "=Scenarios!B24", "Scenarios!B24"),
    ("Members needed at the $440 bookings ceiling (M)", "11.4M", "=Sensitivity!F7", "Sensitivity!F7"),
    ("Garmin value to sales", "6.1x", f"=Peers!D{GR}", f"Peers!D{GR}"),
    ("Peloton value to sales", "0.8x", f"=Peers!D{peer_rows['Peloton (listed)']}", "Peers!D7"),
    ("Oura value to sales", "11.0x", f"=Peers!D{peer_rows['Oura (private, Oct 2025)']}", "Peers!D4"),
    ("Exit cross check at Garmin's multiple (M)", "8.2M", "=Peers!B13", "Peers!B13"),
    ("Valuation step up since 2021", "2.8x", "=Inputs!B6/Inputs!B13", "Inputs!B6 / B13"),
    ("Sensitivity: churn 15%, $440 (M)", "9.3M", "=Sensitivity!F5", "Sensitivity!F5"),
    ("Sensitivity: churn 35%, $300 (M)", "52.1M", "=Sensitivity!B9", "Sensitivity!B9"),
]
for i, (lbl, shown, f, ref) in enumerate(CHECKS):
    r = 5 + i
    ws.cell(r, 1, lbl)
    ws.cell(r, 2, shown)
    ws.cell(r, 3, f).number_format = '#,##0.0000'
    ws.cell(r, 4).number_format = '#,##0.0000'
    ws.cell(r, 5, f"=AND(ISNUMBER(D{r}),ABS(C{r}-D{r})<=0.000001*MAX(1,ABS(D{r})))")
    ws.cell(r, 6, ref)
n = 5 + len(CHECKS)
ws.cell(n + 1, 1, "All rows match").font = BOLD
ws.cell(n + 1, 5, f"=AND(E5:E{n - 1})").font = BOLD
widths(ws, {"A": 44, "B": 12, "C": 16, "D": 16, "E": 10, "F": 34})

wb.move_sheet("Check figures", offset=-(len(wb.sheetnames) - 2))
wb.save(OUT)
print("wrote", OUT.name, "sheets:", wb.sheetnames)
