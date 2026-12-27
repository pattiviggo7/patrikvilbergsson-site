"""Writes big_banks_model.xlsx: the same model as model.py with live formulas and a case selector.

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

FOREST, SAND = "12291F", "E9E2D3"
HEAD, SUB, KEY = (PatternFill("solid", fgColor=c) for c in (FOREST, SAND, "DFE6DB"))
WHITE, BOLD, BLUE, GREEN, ITAL = (Font(color="FFFFFF", bold=True), Font(bold=True), Font(color="1F4E9E"), Font(color="1E6B3A"),
                                  Font(italic=True, color="555555"))
LINE = Border(top=Side(style="thin", color="8A8F86"))
YC = {y: L(3 + i) for i, y in enumerate(M.YEARS)}   # 2027 -> C ... 2031 -> G
FMT = {"%": "0.00%", "$": "$#,##0.00", "$m": "#,##0;(#,##0)", "m": "#,##0.0", "x": "0.00"}
ROES = (0.08, 0.10, 0.12, 0.14, 0.16, 0.18, 0.20, 0.22)
KES = (-0.01, -0.005, 0, 0.005, 0.01)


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
    for r, row in enumerate(M.rows(), 6):
        for j, k in enumerate(("company", "key", "description", "unit"), 1):
            ws.cell(r, j, row[k])
        for j, s in enumerate(M.SCEN):
            c = ws.cell(r, 5 + j, float(row[s]))
            c.font, c.number_format = BLUE, FMT[row["unit"]]
        c = ws.cell(r, 8, f"=CHOOSE($B$3,E{r},F{r},G{r})")
        c.number_format, c.fill = FMT[row["unit"]], KEY
        ws.cell(r, 9, row["label"])
        ws.cell(r, 10, row["source"])
        ref[(row["company"], row["key"])] = f"Inputs!$H${r}"
    widths(ws, [10, 12, 62, 7, 11, 11, 11, 12, 20, 110])
    ws.freeze_panes = "C6"
    return ref


def company_sheet(wb, co, ref):
    ws = wb.create_sheet(M.NAMES[co])
    title(ws, f"{M.NAMES[co]}: from return on equity to value a share", "$ millions unless stated. Green: from Inputs. Black: calculated here.")
    I = lambda k: ref[("ALL", k)] if ("ALL", k) in ref else ref[(co, k)]  # noqa: E731
    R, st, Y = {}, {"r": 4}, M.YEARS

    def sec(t):
        st["r"] += 1
        for j in range(1, 11):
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
            c.font = BOLD if bold else (GREEN if f.count("Inputs!") == 1 and len(f) < 18 else Font())
            if bold:
                c.border = LINE
        st["r"] += 1

    def one(key, label, note, f, fmt="#,##0;(#,##0)", bold=False):
        row(key, label, note, {2027: f}, fmt, bold)

    A = lambda k, y=2027: f"{YC[y]}{R[k]}"  # noqa: E731
    S = lambda k: f"$C${R[k]}"  # noqa: E731
    head(ws, 4, ["Line", "How"] + Y)
    sec("Profit in 2027")
    one("nii", "Net interest income", "", f"={I('nii')}")
    one("fees", "Fees and other income", "", f"={I('fees')}")
    one("exp", "Expenses", "", f"={I('exp')}")
    one("prov", "Provision for credit losses", "", f"={I('prov')}")
    one("pretax", "Profit before tax", "", f"={S('nii')}+{S('fees')}-{S('exp')}-{S('prov')}")
    one("common", "Profit for common shareholders", "After tax, preferred dividends and other owners", f"={S('pretax')}*(1-{I('tax')})-{I('pref')}", bold=True)
    one("eps", "Earnings a share", "On today's share count", f"={S('common')}/{I('shares')}", "$0.00")
    sec("Return and cost of equity")
    one("ke", "Cost of equity", "Treasury + beta x equity risk premium", f"={I('rf')}+{I('beta')}*{I('erp')}+{I('ke_shift')}+{I('dy')}", "0.00%", True)
    one("target", "Middle of management's target", "", f"=({I('t_lo')}+{I('t_hi')})/2", "0.0%")
    one("lr", "Long run ROTCE", "Halfway between the ten year average and the target, plus the case shift", f"=({I('avg')}+{S('target')})/2+{I('lr_shift')}", "0.0%", True)
    one("tce", "Tangible common equity at the start", "Tangible book value a share x shares", f"={I('tbvps')}*{I('shares')}")
    row("begin", "Equity, start of year", "Growing at the growth rate", {y: f"={S('tce')}*(1+{I('g')})^{y - 2027}" for y in Y})
    row("avg", "Equity, average of the year", "", {y: f"={A('begin', y)}*(1+{I('g')}/2)" for y in Y})
    one("shock", "Effect of a rate move on the return", "Zero in the three cases",
        f"=IF({I('dy')}>=0,{I('nii_up')},-{I('nii_dn')})*{I('dy')}*100*(1-{I('tax')})/{A('avg')}", "0.0%")
    row("path", "ROTCE", "2027 from the profit above, then a straight line to the long run", {y: f"={S('common')}/$C${R['avg']}+({S('lr')}-{S('common')}/$C${R['avg']})*{y - 2027}/4+{S('shock')}" for y in Y}, "0.0%", True)
    sec("Value")
    row("earn", "Profit for common shareholders", "ROTCE x average equity", {y: f"={A('path', y)}*{A('avg', y)}" for y in Y})
    row("charge", "Cost of the equity used", "Cost of equity x equity at the start of the year", {y: f"={S('ke')}*{A('begin', y)}" for y in Y})
    row("extra", "Excess profit", "Profit above the cost of equity", {y: f"={A('earn', y)}-{A('charge', y)}" for y in Y}, bold=True)
    row("df", "Discount factor", "End of year, from the end of 2026", {y: f"=(1+{S('ke')})^-{y - 2026}" for y in Y}, "0.0000")
    one("pv", "Excess profit 2027 to 2031, today", "", "=SUMPRODUCT(C{0}:G{0},C{1}:G{1})".format(R["extra"], R["df"]))
    one("end", "Equity at the end of 2031", "", f"={A('begin', 2031)}*(1+{I('g')})")
    one("tv", "Excess profit after 2031, today", "Growing perpetuity", f"=({A('path', 2031)}*(1+{I('g')}/2)-{S('ke')})*{S('end')}/({S('ke')}-{I('g')}-{I('fade')})*{A('df', 2031)}")
    one("spare", "Spare capital", "Above requirement plus a 1 point buffer", f"=MAX(0,{I('cet1')}-{I('req')}-0.01)*{I('rwa')}")
    one("pay", "Value of paying it out at once", "Zero in the three cases", f"={I('excess')}*{S('spare')}*(1-{I('cash_yield')}/({S('ke')}-{I('g')}))")
    one("hit", "Cost of the Federal Reserve's severe recession", "Nine quarters of 2027 profit less the Fed's result, after 21% tax", f"=({S('pretax')}*2.25-{I('fed_pretax')})*(1-0.21)")
    one("eq", "Equity value", "Tangible equity + excess profit", f"={S('tce')}+{S('pv')}+{S('tv')}+{S('pay')}-{I('stress')}*{S('hit')}", bold=True)
    one("fv", "Fair value a share", "", f"={S('eq')}/{I('shares')}", "$0.00", True)
    one("price", "Share price, 24 Dec 2026", "", f"={I('price')}", "$0.00")
    one("up", "Fair value against the price", "", f"={S('fv')}/{S('price')}-1", "+0.0%;-0.0%", True)
    one("hps", "The severe recession, dollars a share", "", f"={S('hit')}/{I('shares')}", "$0.00")
    sec("The return in the share price")
    one("ptbv", "Price to tangible book", "", f"={S('price')}/{I('tbvps')}", '0.00"x"')
    one("slope", "Value a share of 1 point on long run ROTCE", "Closed form, because value is linear in ROTCE",
        "=(SUMPRODUCT((C{0}:G{0}),C{1}:G{1},{{0,0.25,0.5,0.75,1}})+(1+{2}/2)*{3}/({4}-{2}-{5})*{6})/{7}/100".format(R["avg"], R["df"], I("g"), S("end"), S("ke"), I("fade"), A("df", 2031), I("shares")), "$0.00")
    one("imp", "Long run ROTCE the share price needs", "Modelled ROTCE + (price less fair value) / slope", f"={A('path', 2031)}+({S('price')}-{S('fv')})/{S('slope')}/100", "0.0%", True)
    one("gap", "Against the middle of the target", "", f"={S('imp')}-{S('target')}", "+0.0%;-0.0%")
    st["r"] += 1
    r0 = st["r"]
    ws.cell(r0, 1, "Fair value a share: long run ROTCE (across) and cost of equity (down)").font = BOLD
    for j, p in enumerate(ROES):
        c = ws.cell(r0 + 1, 3 + j, p)
        c.font, c.fill, c.number_format = WHITE, HEAD, "0%"
    for i, dk in enumerate(KES):
        r = r0 + 2 + i
        ws.cell(r, 1, "Shift in the cost of equity")
        c = ws.cell(r, 2, dk)
        c.number_format, c.font = "+0.0%;-0.0%;0.0%", BLUE
        k = f"({S('ke')}+$B{r})"
        for j in range(len(ROES)):
            P_ = f"{L(3 + j)}${r0 + 1}"
            ann = [f"(({A('path', 2027)}+({P_}+{S('shock')}-{A('path', 2027)})*{y - 2027}/4)*{A('avg', y)}-{k}*{A('begin', y)})/(1+{k})^{y - 2026}" for y in Y]
            tv = f"(({P_}+{S('shock')})*(1+{I('g')}/2)-{k})*{S('end')}/({k}-{I('g')}-{I('fade')})/(1+{k})^5"
            c = ws.cell(r, 3 + j, f"=({S('tce')}+{'+'.join(ann)}+{tv})/{I('shares')}")
            c.number_format = "$0"
    ws.conditional_formatting.add(f"C{r0 + 2}:{L(2 + len(ROES))}{r0 + 6}", CellIsRule(operator="greaterThanOrEqual", formula=[S("price")], fill=KEY))
    ws.cell(r0 + 7, 1, "Shaded cells are at or above the share price.").font = ITAL
    R["grid"] = r0 + 2
    widths(ws, [50, 62] + [12] * 8)
    ws.freeze_panes = "C5"
    return R


def summary(wb, rows, ref):
    ws = wb.create_sheet("Summary", 0)
    title(ws, "Which return on equity is each share price paying for?", "Live: follows the case chosen on Inputs. Analytical study, not investment advice.")
    ws["A3"], ws["B3"] = "Case shown", "=Inputs!C3"
    ws["A3"].font = ws["B3"].font = BOLD
    head(ws, 5, ["", ""] + [M.NAMES[c] for c in M.COS])
    lines = [("Share price, 24 Dec 2026", "price", "$0.00"), ("Price to tangible book", "ptbv", '0.00"x"'), ("Long run ROTCE the price needs", "imp", "0.0%"), ("Middle of management's target", "target", "0.0%"),
             ("Needed less target", "gap", "+0.0%;-0.0%"), ("Long run ROTCE in this case", "lr", "0.0%"), ("Fair value a share", "fv", "$0.00"), ("Fair value against the price", "up", "+0.0%;-0.0%"),
             ("Value a share of 1 point of ROTCE", "slope", "$0.00"), ("The Fed's severe recession, dollars a share", "hps", "$0.00"), ("Cost of equity", "ke", "0.00%")]
    for i, (lab, k, fmt) in enumerate(lines):
        for j, c in enumerate(M.COS):
            x = ws.cell(6 + i, 3 + j, f"='{M.NAMES[c]}'!C{rows[c][k]}")
            x.number_format, x.font = fmt, BOLD if k in ("fv", "imp") else Font()
        ws.cell(6 + i, 1, lab).font = BOLD if k in ("fv", "imp") else Font()
    ws.cell(18, 1, "Ten year average ROTCE, 2016 to 2025")
    for j, c in enumerate(M.COS):
        ws.cell(18, 3 + j, f"={ref[(c, 'avg')]}").number_format = "0.0%"
    widths(ws, [50, 10, 18, 18, 18, 18])


def peers_sheet(wb, ref):
    ws = wb.create_sheet("Peer line")
    title(ws, "Price to tangible book against ROTCE for nine banks", "A cross check with no weight in the fair value. ROTCE: nine months of 2026, see data/peers.csv for the exceptions.")
    head(ws, 4, ["Bank", "Ticker", "Price", "Tangible book a share", "ROTCE", "Price / tangible book", "On the line", "Value at the line"])
    ytd = {r["company"]: float(r["rotce"]) for r in M.read("ytd.csv")}
    r = 5
    for c in M.COS:
        for i, v in enumerate([M.NAMES[c], c, f"={ref[(c, 'price')]}", f"={ref[(c, 'tbvps')]}", ytd[c]], 1):
            ws.cell(r, i, v)
        r += 1
    for p in M.read("peers.csv"):
        for i, v in enumerate([p["name"], p["ticker"], float(p["price"]), float(p["tbvps"]), float(p["rotce"])], 1):
            ws.cell(r, i, v)
        r += 1
    for q in range(5, r):
        ws.cell(q, 6, f"=C{q}/D{q}")
        ws.cell(q, 7, f"=INTERCEPT($F$5:$F${r - 1},$E$5:$E${r - 1})+SLOPE($F$5:$F${r - 1},$E$5:$E${r - 1})*E{q}")
        ws.cell(q, 8, f"=G{q}*D{q}")
        for i, f in ((3, "$0.00"), (4, "$0.00"), (5, "0.0%"), (6, '0.00"x"'), (7, '0.00"x"'), (8, "$0.00")):
            ws.cell(q, i).number_format = f
    ws.cell(r + 1, 1, "R squared")
    ws.cell(r + 1, 6, f"=RSQ($F$5:$F${r - 1},$E$5:$E${r - 1})").number_format = "0.00"
    widths(ws, [22, 10] + [16] * 6)
    return r + 1


def bar_sheet(wb):
    ws = wb.create_sheet("Past prices")
    title(ws, "What did past year end prices need, and what did the bank deliver?", "JPMorgan and Bank of America print their year end market value in the annual report. Beta 1.10, growth of the Treasury yield less 1 point.")
    head(ws, 4, ["Bank", "Year end", "Market value ($m)", "Tangible equity ($m)", "Treasury", "Equity premium", "Price / book", "Cost of equity", "ROTCE needed", "ROTCE that year"])
    mk = {r["year"]: r for r in M.read("market.csv")}
    r = 5
    for h in M.read("history.csv"):
        if not h["mcap"]:
            continue
        m = mk[h["year"]]
        for i, v in enumerate([M.NAMES[h["company"]], int(h["year"]), float(h["mcap"]), float(h["tce"]), float(m["treasury"]), float(m["erp"]), f"=C{r}/D{r}", f"=E{r}+1.1*F{r}",
                               f"=(G{r}*(H{r}-(E{r}-0.01))+E{r}-0.01)/(1+(E{r}-0.01)/2)", float(h["rotce"])], 1):
            c = ws.cell(r, i, v)
            c.number_format = {2: "0", 3: "#,##0", 4: "#,##0", 7: '0.00"x"'}.get(i, "0.0%" if i > 4 else "General")
        r += 1
    widths(ws, [20, 10] + [16] * 8)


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
                v = v or None
            ws.cell(5 + i, j, v)
    widths(ws, [14, 30] + [12] * 12)


def build(path=None):
    wb = Workbook()
    wb.remove(wb.active)
    ref = inputs_sheet(wb)
    rows = {c: company_sheet(wb, c, ref) for c in M.COS}
    summary(wb, rows, ref)
    r2 = peers_sheet(wb, ref)
    bar_sheet(wb)
    data_sheet(wb, "Stress test", "stress.csv", "Federal Reserve 2026 stress test, severely adverse scenario, nine quarters, $ millions")
    data_sheet(wb, "History", "history.csv", "Annual figures from 10-K filings, $ millions except a share. ROTCE as each bank reports it")
    data_sheet(wb, "Segments", "segments.csv", "Net income by segment, nine months to September, $ millions")
    path = path or os.path.join(M.HERE, "big_banks_model.xlsx")
    wb.save(path)
    return path, rows, r2


if __name__ == "__main__":
    # The shipped file goes through LibreOffice once, so previews that do not recalculate still show the values.
    import subprocess, tempfile, shutil
    with tempfile.TemporaryDirectory() as t:
        src = build(os.path.join(t, "big_banks_model.xlsx"))[0]
        subprocess.run(["soffice", "--headless", "--convert-to", "xlsx", "--outdir", t + "/out", src], check=True, capture_output=True)
        print("wrote", shutil.copy(t + "/out/big_banks_model.xlsx", os.path.join(M.HERE, "big_banks_model.xlsx")))
