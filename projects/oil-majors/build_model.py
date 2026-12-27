"""Writes oil_majors_model.xlsx: the same model as model.py with live formulas and a case selector.

    python3 build_model.py

Change Inputs!B3 to 1 (bear), 2 (base) or 3 (bull) and every sheet recalculates. checks.py recalculates the workbook in
LibreOffice in all three cases and compares every line with the Python engine.
"""
import os

from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as L
from openpyxl.worksheet.datavalidation import DataValidation

import model as M

FOREST, IVORY, SAND = "12291F", "F9F5EC", "E9E2D3"
HEAD, SUB, KEY = (PatternFill("solid", fgColor=c) for c in (FOREST, SAND, "DFE6DB"))
WHITE, BOLD, BLUE, GREEN, ITAL = (Font(color="FFFFFF", bold=True), Font(bold=True), Font(color="1F4E9E"), Font(color="1E6B3A"),
                                  Font(italic=True, color="555555"))
LINE = Border(top=Side(style="thin", color="8A8F86"))
YC = {y: L(3 + i) for i, y in enumerate(M.YEARS)}   # 2027 -> C ... 2035 -> K
FMT = {"%": "0.00%", "$": "$#,##0.00", "$m": "#,##0", "m": "#,##0.0", "x": "0.00", "year": "0"}


def title(ws, text, note):
    ws["A1"], ws["A2"] = text, note
    ws["A1"].font, ws["A2"].font = Font(bold=True, size=14, color=FOREST), ITAL
    ws.sheet_view.showGridLines = False


def head(ws, r, vals):
    for i, v in enumerate(vals, 1):
        c = ws.cell(r, i, v)
        c.font, c.fill = WHITE, HEAD
        c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="left" if i < 3 else "right")


def widths(ws, w):
    for i, x in enumerate(w, 1):
        ws.column_dimensions[L(i)].width = x


def inputs_sheet(wb):
    ws = wb.create_sheet("Inputs")
    title(ws, "Inputs", "One row per input, with a bear, base and bull value, a label and a source. Column H feeds the model.")
    ws["A3"], ws["B3"] = "Case (1 bear, 2 base, 3 bull)", 2
    ws["A3"].font, ws["B3"].font, ws["B3"].fill = BOLD, Font(color="1F4E9E", bold=True), KEY
    dv = DataValidation(type="list", formula1='"1,2,3"', allow_blank=False)
    ws.add_data_validation(dv)
    dv.add("B3")
    ws["C3"] = '=CHOOSE(B3,"Bear","Base","Bull")'
    for i, v in enumerate(["Company", "Key", "Description", "Unit", "Bear", "Base", "Bull", "Live", "Label", "Source"], 1):
        c = ws.cell(5, i, v)
        c.font, c.fill = WHITE, HEAD
    ref = {}
    r = 6
    for row in M.rows():
        ws.cell(r, 1, row["company"])
        ws.cell(r, 2, row["key"])
        ws.cell(r, 3, row["description"])
        ws.cell(r, 4, row["unit"])
        for j, s in enumerate(M.SCEN):
            c = ws.cell(r, 5 + j, float(row[s]))
            c.font, c.number_format = BLUE, FMT[row["unit"]]
        c = ws.cell(r, 8, f"=CHOOSE($B$3,E{r},F{r},G{r})")
        c.number_format, c.fill = FMT[row["unit"]], KEY
        ws.cell(r, 9, row["label"])
        ws.cell(r, 10, row["source"])
        ref[(row["company"], row["key"])] = f"Inputs!$H${r}"
        r += 1
    widths(ws, [10, 15, 58, 7, 11, 11, 11, 12, 20, 110])
    ws.freeze_panes = "C6"
    return ref


def company_sheet(wb, co, ref):
    ws = wb.create_sheet(M.NAMES[co])
    title(ws, f"{M.NAMES[co]}: from the company's plan to value a share",
          "$ millions unless stated. Nominal dollars. Green: from Inputs. Black: calculated here.")
    I = lambda k: ref[("ALL", k)] if ("ALL", k) in ref else ref[(co, k)]  # noqa: E731
    R, st = {}, {"r": 4}

    def sec(t):
        st["r"] += 1
        for j in range(1, 12):
            ws.cell(st["r"], j).fill = SUB
        ws.cell(st["r"], 1, t).font = BOLD
        st["r"] += 1

    def row(key, label, note, cells, fmt="#,##0;(#,##0)", bold=False):
        r = st["r"]
        R[key] = r
        ws.cell(r, 1, label).font = BOLD if bold else Font()
        ws.cell(r, 2, note).font = ITAL
        for y, f in cells.items():
            c = ws[f"{YC[y]}{r}"]
            c.value, c.number_format = f, fmt
            c.font = BOLD if bold else (GREEN if "Inputs!" in f and f.count("Inputs!") == 1 and len(f) < 18 else Font())
            if bold:
                c.border = LINE
        st["r"] += 1

    def one(key, label, note, f, fmt="#,##0;(#,##0)", bold=False):
        row(key, label, note, {2027: f}, fmt, bold)

    A = lambda k, y=2027: f"{YC[y]}{R[k]}"  # noqa: E731
    S = lambda k: f"$C${R[k]}"  # noqa: E731
    head(ws, 4, ["Line", "How"] + M.YEARS)
    P = M.PLAN
    sec("Oil price")
    row("brent", "Brent assumed", "Futures 2027 and 2028, then the long run price with inflation",
        {y: f"={I('brent_%d' % y)}" if y < 2029 else f"={I('brent_lr')}*(1+{I('infl')})^{y - 2026}" for y in P}, "$0.00")
    row("ref", "Brent in the company's plan", "Plan price with the plan's inflation",
        {y: f"={I('ref_price')}*(1+{I('ref_infl')})^({y}-{I('ref_year')})" for y in P}, "$0.00")
    sec("Cash flow")
    row("capex", "Capital expenditure", "Guidance, plus any overrun", {y: f"={I('capex_2027' if y == 2027 else 'capex_lt')}*(1+{I('overrun')})" for y in P})
    g = lambda y: I("capex_2027" if y == 2027 else "capex_lt")  # noqa: E731
    if co == "XOM":
        plan = {y: f"={I('base_cf')}+{I('delivery')}*{I('plan_growth')}*{y - 2024}/6" for y in P}
        how = "2024 cash flow plus the delivered share of planned growth, straight line to 2030"
    elif co == "CVX":
        plan = {y: f"={I('base_cf')}*(1+{I('delivery')}*{I('plan_growth')})^{y - 2025}+{g(y)}" for y in P}
        how = "2025 free cash flow compounding at the delivered share of planned growth, plus guided capex"
    else:
        step = {2027: "2/7", 2028: "3/7", 2029: "1", 2030: "1"}
        plan = {y: f"=({I('base_cf')}+{I('delivery')}*{I('plan_growth')}*{step[y]}){'*(1+' + I('infl') + ')' if y == 2030 else ''}+{g(y)}" for y in P}
        how = "2025 free cash flow plus planned steps ($1bn a year, then Willow), plus guided capex"
    row("plan", "Operating cash flow at the plan's oil price", how, plan)
    row("sens", "Cash flow per $1 of Brent", "Guidance or measured, growing with volumes", {y: f"={I('sens')}*(1+{I('sens_g')})^{y - 2026}" for y in P})
    row("oil", "Effect of the oil price", "Sensitivity x (Brent less plan price)", {y: f"={A('sens', y)}*({A('brent', y)}-{A('ref', y)})" for y in P})
    row("wind", "Extra refining cash flow", "2027 only", {y: f"={I('windfall_2027')}" if y == 2027 else "=0" for y in P})
    row("cfo", "Operating cash flow", "Sum", {y: f"={A('plan', y)}+{A('oil', y)}+{A('wind', y)}" for y in P}, bold=True)
    row("fcf", "Free cash flow", "Less capital expenditure", {y: f"={A('cfo', y)}-{A('capex', y)}" for y in P}, bold=True)
    row("iat", "Interest after tax", "Added back: the value is for debt and equity holders together", {y: f"={I('interest')}*(1-{I('tax')})" for y in P})
    fcff = {y: f"={A('fcf', y)}+{A('iat', y)}" for y in P}
    R["fcff"] = st["r"]
    for y in range(2031, 2036):
        fcff[y] = f"={YC[y - 1]}{R['fcff']}*(1+{I('g2')})"
    row("fcff", "Free cash flow to the firm", "Grows at the fade rate from 2031", fcff, bold=True)
    sec("Discount rate")
    one("mcap", "Market value of equity", "Price x shares", f"={I('price')}*{I('shares')}")
    one("ke", "Cost of equity", "Treasury + beta x equity risk premium", f"={I('rf')}+{I('beta')}*{I('erp')}", "0.00%")
    one("wd", "Debt share", "Debt / (debt + market value)", f"={I('debt')}/({I('debt')}+{S('mcap')})", "0.0%")
    one("wacc", "Discount rate (WACC)", "Weighted, debt after tax", f"=(1-{S('wd')})*{S('ke')}+{S('wd')}*{I('kd')}*(1-{I('tax')})+{I('wacc_shift')}", "0.00%", True)
    row("df", "Discount factor", "End of year, from the end of 2026", {y: f"=(1+{S('wacc')})^-{y - 2026}" for y in M.YEARS}, "0.0000")
    sec("Value")
    row("pv", "Present value of cash flow", "", {y: f"={A('fcff', y)}*{A('df', y)}" for y in M.YEARS})
    one("tv", "Terminal value in 2035", "Growing perpetuity", f"={YC[2035]}{R['fcff']}*(1+{I('g_term')})/({S('wacc')}-{I('g_term')})")
    one("pvtv", "Present value of the terminal value", "", f"={S('tv')}*{YC[2035]}{R['df']}")
    one("ev", "Enterprise value", "", f"=SUM({YC[2027]}{R['pv']}:{YC[2035]}{R['pv']})+{S('pvtv')}", bold=True)
    one("nd", "Net debt", "", f"={I('debt')}-{I('cash')}")
    one("nci", "Noncontrolling interests", "Higher of book value and 15 x their earnings", f"=MAX({I('nci_book')},15*{I('nci_earn')})")
    one("eq", "Equity value", "", f"={S('ev')}-{S('nd')}-{S('nci')}")
    one("fv", "Fair value a share", "", f"={S('eq')}/{I('shares')}", "$0.00", True)
    one("price", "Share price, 18 Dec 2026", "", f"={I('price')}", "$0.00")
    one("up", "Fair value against the price", "", f"={S('fv')}/{S('price')}-1", "+0.0%;-0.0%", True)
    one("tvs", "Terminal value share of enterprise value", "", f"={S('pvtv')}/{S('ev')}", "0%")
    sec("The oil price in the share price")
    one("m30", "Value today of $1 of 2030 cash flow after 2030", "Fade years and terminal value",
        "=" + "+".join(f"(1+{I('g2')})^{y - 2030}*{YC[y]}{R['df']}" for y in range(2031, 2036)) +
        f"+(1+{I('g2')})^5*(1+{I('g_term')})/({S('wacc')}-{I('g_term')})*{YC[2035]}{R['df']}", "0.000")
    one("slope", "Value a share of $1 more on long run Brent", "Closed form, because cash flow is linear in the oil price",
        f"=({A('sens', 2029)}*(1+{I('infl')})^3*{A('df', 2029)}+{A('sens', 2030)}*(1+{I('infl')})^4*({A('df', 2030)}+{S('m30')}))/{I('shares')}", "$0.00")
    one("imp", "Long run Brent the share price needs (2026 dollars)", "Base price + (share price less fair value) / slope",
        f"={I('brent_lr')}+({S('price')}-{S('fv')})/{S('slope')}", "$0.00", True)
    row("be", "Brent at which free cash flow is zero", "Nominal",
        {y: f"={A('ref', y)}-({A('plan', y)}+{A('wind', y)}-{A('capex', y)})/{A('sens', y)}" for y in P}, "$0.00")
    row("dbe", "Brent at which free cash flow pays the dividend", "Nominal, today's dividend and share count",
        {y: f"={A('be', y)}+{I('dps')}*{I('shares')}/{A('sens', y)}" for y in P}, "$0.00")
    row("dber", "The same in 2026 dollars", "", {y: f"={A('dbe', y)}/(1+{I('infl')})^{y - 2026}" for y in P}, "$0.00")
    # two way table, every cell its own formula
    st["r"] += 1
    r0 = st["r"]
    ws.cell(r0, 1, "Fair value a share: long run Brent (across) and discount rate (down)").font = BOLD
    for j, p in enumerate((55, 60, 65, 70, 75, 80, 85)):
        c = ws.cell(r0 + 1, 3 + j, p)
        c.font, c.fill, c.number_format = WHITE, HEAD, "$0"
    for i, dw in enumerate((-0.01, -0.005, 0, 0.005, 0.01)):
        r = r0 + 2 + i
        ws.cell(r, 1, "Shift in the discount rate")
        c = ws.cell(r, 2, dw)
        c.number_format, c.font = "+0.0%;-0.0%;0.0%", BLUE
        w = f"({S('wacc')}+$B{r})"
        q = f"((1+{I('g2')})/(1+{w}))"
        mult = "(1+" + "+".join(f"{q}^{k}" for k in range(1, 6)) + f"+{q}^5*(1+{I('g_term')})/({w}-{I('g_term')}))"
        for j in range(7):
            P_ = f"{L(3 + j)}${r0 + 1}"
            f29 = f"({A('fcff', 2029)}+{A('sens', 2029)}*(1+{I('infl')})^3*({P_}-{I('brent_lr')}))"
            f30 = f"({A('fcff', 2030)}+{A('sens', 2030)}*(1+{I('infl')})^4*({P_}-{I('brent_lr')}))"
            f = (f"=({A('fcff', 2027)}/(1+{w})+{A('fcff', 2028)}/(1+{w})^2+{f29}/(1+{w})^3+{f30}/(1+{w})^4*{mult}"
                 f"-{S('nd')}-{S('nci')})/{I('shares')}")
            c = ws.cell(r, 3 + j, f)
            c.number_format = "$0"
    ws.conditional_formatting.add(f"C{r0 + 2}:I{r0 + 6}", CellIsRule(operator="greaterThanOrEqual", formula=[S("price")], fill=KEY))
    ws.cell(r0 + 7, 1, "Shaded cells are at or above the share price.").font = ITAL
    R["grid"] = r0 + 2
    widths(ws, [54, 58] + [12] * 9)
    ws.freeze_panes = "C5"
    return R


def summary(wb, rows, ref):
    ws = wb.create_sheet("Summary", 0)
    title(ws, "Which long run oil price is each share price paying for?", "Live: follows the case chosen on Inputs. Analytical study, not investment advice.")
    ws["A3"], ws["B3"] = "Case shown", "=Inputs!C3"
    ws["A3"].font = ws["B3"].font = BOLD
    head(ws, 5, ["", ""] + [M.NAMES[c] for c in M.COS])
    out = {}
    lines = [("Share price, 18 Dec 2026", "price", "$0.00"), ("Fair value a share", "fv", "$0.00"), ("Fair value against the price", "up", "+0.0%;-0.0%"),
             ("Long run Brent the price needs (2026 dollars)", "imp", "$0.00"), ("Value a share of $1 on long run Brent", "slope", "$0.00"),
             ("Discount rate", "wacc", "0.00%"), ("Terminal value share", "tvs", "0%")]
    for i, (lab, k, fmt) in enumerate(lines):
        r = 6 + i
        ws.cell(r, 1, lab).font = BOLD if k in ("fv", "imp") else Font()
        for j, c in enumerate(M.COS):
            x = ws.cell(r, 3 + j, f"='{M.NAMES[c]}'!C{rows[c][k]}")
            x.number_format = fmt
            x.font = BOLD if k in ("fv", "imp") else Font()
        out[k] = r
    r = 14
    ws.cell(r, 1, "Fair value at $60 long run Brent")
    ws.cell(r + 1, 1, "Fair value at $76 long run Brent")
    for j, c in enumerate(M.COS):
        n = M.NAMES[c]
        for k, p in enumerate((60, 76)):
            x = ws.cell(r + k, 3 + j, f"='{n}'!C{rows[c]['fv']}+'{n}'!C{rows[c]['slope']}*({p}-{ref[('ALL', 'brent_lr')]})")
            x.number_format = "$0.00"
    r = 17
    ws.cell(r, 1, "Cross checks (not in the fair value)").font = BOLD
    labs = ["Cash flow before interest, 2028 ($m)", "Enterprise value at market ($m)", "Enterprise value / 2028 cash flow", "Average of the other two",
            "Value a share at that multiple", "Proved reserves value less net debt, a share", "Share of the price it covers"]
    for i, t in enumerate(labs):
        ws.cell(r + 1 + i, 1, t)
    for j, c in enumerate(M.COS):
        n, col = f"'{M.NAMES[c]}'!", L(3 + j)
        oth = [L(3 + k) for k in range(3) if k != j]
        G = lambda k: ref[(c, k)]  # noqa: E731,B023
        fs = [f"={n}D{rows[c]['cfo']}+{n}D{rows[c]['iat']}", f"={n}C{rows[c]['mcap']}+{n}C{rows[c]['nd']}+{n}C{rows[c]['nci']}", f"={col}{r + 2}/{col}{r + 1}",
              f"=AVERAGE({oth[0]}{r + 3},{oth[1]}{r + 3})", f"=({col}{r + 4}*{col}{r + 1}-{n}C{rows[c]['nd']}-{n}C{rows[c]['nci']})/{G('shares')}",
              f"=({G('std_measure')}-{n}C{rows[c]['nd']})/{G('shares')}", f"={col}{r + 6}/{G('price')}"]
        for i, (f, fmt) in enumerate(zip(fs, ["#,##0", "#,##0", '0.0"x"', '0.0"x"', "$0.00", "$0.00", "0%"])):
            x = ws.cell(r + 1 + i, 3 + j, f)
            x.number_format = fmt
    out["cross"] = r + 1
    widths(ws, [56, 10, 18, 18, 18])
    return out


def backtest_sheet(wb, ref):
    ws = wb.create_sheet("Backtest")
    title(ws, "Does the plan plus the oil sensitivity explain the cash the companies actually made?",
          "Operating cash flow before working capital. 2026 is nine months x 4/3. $ millions. Base case delivery.")
    head(ws, 4, ["Company", "Period", "Brent", "Plan price", "Cash flow reported", "Capex", "Plan", "Oil price effect", "Refining above 2025", "Model", "Gap", "Gap %"])
    r = 5
    pos = {}
    base = {(x["company"], x["key"]): f"Inputs!$F${6 + i}" for i, x in enumerate(M.rows())}
    for b in M.read("backtest.csv"):
        c, y = b["company"], 2025 if b["period"] == "FY2025" else 2026
        I = lambda k: base.get(("ALL", k)) or base[(c, k)]  # noqa: E731,B023
        k = "" if y == 2025 else "*4/3"
        plan = {"XOM": f"={I('base_cf')}+{I('delivery')}*{I('plan_growth')}*{y - 2024}/6",
                "CVX": f"={I('base_cf')}*(1+{I('delivery')}*{I('plan_growth')})^{y - 2025}+F{r}",
                "COP": f"={I('base_cf')}+{I('delivery')}*{I('plan_growth')}*{y - 2025}/7+F{r}"}[c]
        vals = [M.NAMES[c], b["period"], float(b["brent"]), f"={I('ref_price')}*(1+{I('ref_infl')})^({y}-{I('ref_year')})", f"={b['cfo_ex_wc']}{k}", f"={b['capex']}{k}",
                plan, f"={I('sens')}*(1+{I('sens_g')})^({y}-2026)*(C{r}-D{r})", f"={b['refining_excess']}{k}", f"=G{r}+H{r}+I{r}", f"=E{r}-J{r}", f"=E{r}/J{r}-1"]
        for i, v in enumerate(vals, 1):
            x = ws.cell(r, i, v)
            x.number_format = "$0.00" if i in (3, 4) else "+0.0%;-0.0%" if i == 12 else "#,##0;(#,##0)"
        pos[(c, y)] = r
        r += 1
    widths(ws, [16, 11] + [14] * 10)
    r += 2
    ws.cell(r, 1, "ConocoPhillips: what $1 of Brent is worth, measured from its own quarters").font = BOLD
    head(ws, r + 1, ["Quarter", "Brent", "Operating cash flow before working capital ($m)"])
    q = M.read("quarterly.csv")
    for i, x in enumerate(q):
        ws.cell(r + 2 + i, 1, x["quarter"])
        ws.cell(r + 2 + i, 2, float(x["brent"])).font = BLUE
        ws.cell(r + 2 + i, 3, float(x["cop_cfo_ex_wc"])).font = BLUE
    a, b = r + 2, r + 1 + len(q)
    ws.cell(b + 1, 1, "Slope a year ($m per $1)")
    ws.cell(b + 1, 3, f"=4*SLOPE(C{a}:C{b},B{a}:B{b})").number_format = "0"
    ws.cell(b + 2, 1, "R squared")
    ws.cell(b + 2, 3, f"=RSQ(C{a}:C{b},B{a}:B{b})").number_format = "0.00"
    pos["slope"] = b + 1
    return pos


def data_sheet(wb, name, file, note):
    ws = wb.create_sheet(name)
    title(ws, name, note)
    rs = M.read(file)
    head(ws, 4, list(rs[0]))
    for i, x in enumerate(rs):
        for j, v in enumerate(x.values(), 1):
            try:
                v = float(v)
            except ValueError:
                pass
            ws.cell(5 + i, j, v)
    widths(ws, [14, 24] + [12] * 10)


def build(path=None):
    wb = Workbook()
    wb.remove(wb.active)
    ref = inputs_sheet(wb)
    rows = {c: company_sheet(wb, c, ref) for c in M.COS}
    s = summary(wb, rows, ref)
    b = backtest_sheet(wb, ref)
    data_sheet(wb, "History", "history.csv", "Annual figures from 10-K filings through SEC XBRL, $ millions except a share")
    data_sheet(wb, "Segments", "segments.csv", "Earnings by segment, $ millions, from earnings releases; ytd is nine months to September")
    path = path or os.path.join(M.HERE, "oil_majors_model.xlsx")
    wb.save(path)
    return path, rows, s, b


if __name__ == "__main__":
    # The shipped file goes through LibreOffice once, so previews that do not recalculate still show the values.
    import subprocess, tempfile, shutil
    with tempfile.TemporaryDirectory() as t:
        src = build(os.path.join(t, "oil_majors_model.xlsx"))[0]
        subprocess.run(["soffice", "--headless", "--convert-to", "xlsx", "--outdir", t + "/out", src], check=True, capture_output=True)
        print("wrote", shutil.copy(t + "/out/oil_majors_model.xlsx", os.path.join(M.HERE, "oil_majors_model.xlsx")))
