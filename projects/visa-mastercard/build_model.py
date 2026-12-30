"""Writes visa_mastercard_model.xlsx: the same model as model.py with live formulas and a case selector.

    python3 build_model.py

Change Inputs!B3 to 1 (bear), 2 (base) or 3 (bull) and every sheet recalculates. The growth each price needs is found on the
Needed growth sheet by secant steps written as ordinary formulas, so no Goal Seek or macro is involved.
"""
import os, shutil, subprocess, sys, tempfile

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter as L
from openpyxl.worksheet.datavalidation import DataValidation

import model as M

sys.path.insert(0, os.path.join(os.path.dirname(M.HERE), "big-banks"))
_m = sys.modules.pop("model")
import importlib.util as _u  # noqa: E402  (the cell styles are the ones of the bank model)
_s = _u.spec_from_file_location("model", os.path.join(os.path.dirname(M.HERE), "big-banks", "model.py"))
sys.modules["model"] = _u.module_from_spec(_s); _s.loader.exec_module(sys.modules["model"])
_s = _u.spec_from_file_location("bank_book", os.path.join(os.path.dirname(M.HERE), "big-banks", "build_model.py"))
S = _u.module_from_spec(_s); _s.loader.exec_module(S)
sys.modules["model"] = _m
sys.path.pop(0)

FMT = {**S.FMT, "n": "0.00"}
C = [L(3 + t) for t in range(M.N)]     # years 1 to 10 in C to L
STEPS = 9
FILE = "visa_mastercard_model.xlsx"


def inputs_sheet(wb):
    ws = wb.create_sheet("Inputs")
    S.title(ws, "Inputs", "One row per input, with a bear, base and bull value, a label and a source. Column H feeds the model.")
    ws["A3"], ws["B3"], ws["C3"] = "Case (1 bear, 2 base, 3 bull)", 2, '=CHOOSE(B3,"Bear","Base","Bull")'
    ws["A3"].font, ws["B3"].font, ws["B3"].fill = S.BOLD, Font(color="1F4E9E", bold=True), S.KEY
    dv = DataValidation(type="list", formula1='"1,2,3"', allow_blank=False)
    ws.add_data_validation(dv)
    dv.add("B3")
    S.head(ws, 5, ["Company", "Key", "Description", "Unit", "Bear", "Base", "Bull", "Live", "Label", "Source"])
    ref = {}
    for r, row in enumerate(M.rows(), 6):
        for j, k in enumerate(("company", "key", "description", "unit"), 1):
            ws.cell(r, j, row[k])
        for j, s in enumerate(M.SCEN):
            c = ws.cell(r, 5 + j, float(row[s]))
            c.font, c.number_format = S.BLUE, FMT[row["unit"]]
        c = ws.cell(r, 8, f"=CHOOSE($B$3,E{r},F{r},G{r})")
        c.number_format, c.fill = FMT[row["unit"]], S.KEY
        ws.cell(r, 9, row["label"])
        ws.cell(r, 10, row["source"])
        ref[(row["company"], row["key"])] = f"Inputs!$H${r}"
    S.widths(ws, [10, 10, 58, 7, 11, 11, 11, 12, 14, 100])
    ws.freeze_panes = "C6"
    return ref


def company_sheet(wb, co, ref):
    ws = wb.create_sheet(M.NAMES[co])
    S.title(ws, f"{M.NAMES[co]}: from revenue growth to value a share", "$ millions unless stated. Year 1 is the twelve months to September 2027.")
    I = lambda k: ref[("ALL", k)] if ("ALL", k) in ref else ref[(co, k)]  # noqa: E731
    S.head(ws, 4, ["Line", "How"] + [f"Year {t}" for t in range(1, M.N + 1)])
    R, st = {}, {"r": 5}

    def row(key, label, note, cells, fmt="#,##0;(#,##0)", bold=False):
        r = st["r"]
        R[key] = r
        ws.cell(r, 1, label).font = S.BOLD if bold else Font()
        ws.cell(r, 2, note).font = S.ITAL
        for i, f in enumerate(cells):
            c = ws[f"{C[i]}{r}"]
            c.value, c.number_format = f, fmt
            if bold:
                c.font, c.border = S.BOLD, S.LINE
        st["r"] += 1

    T = range(1, M.N + 1)
    row("g", "Revenue growth", "Held, then fading in a straight line to the long run rate", [f"=IF({t}<={I('hold')},{I('g')},{I('g')}+({I('gt')}-{I('g')})*({t}-{I('hold')})/({M.N}-{I('hold')}))" for t in T], "0.0%")
    row("rev", "Net revenue", "", [f"={I('rev') if t == 1 else C[t - 2] + str(R['g'] + 1)}*(1+{C[t - 1]}{R['g']})" for t in T])
    row("margin", "Operating margin", "Today's adjusted margin, plus the change, less legal costs", [f"=1-{I('opex')}/{I('rev')}+{I('dm')}*{min(t, 5)}/5-{I('legal')}" for t in T], "0.0%")
    row("fcf", "Free cash flow", "Revenue x margin, after tax, x the share that turns into cash", [f"={c}{R['rev']}*{c}{R['margin']}*(1-{I('tax')})*{I('conv')}" for c in C], bold=True)
    row("df", "Discount factor", "Middle of each year", [f"=(1+$C${st['r'] + 2})^-({t}-0.5)" for t in T], "0.0000")
    st["r"] += 1
    one = lambda k, a, b, f, fmt="#,##0;(#,##0)", bold=False: row(k, a, b, [f], fmt, bold)  # noqa: E731
    c = lambda k: f"$C${R[k]}"  # noqa: E731
    one("r", "Discount rate", "Treasury + beta x equity risk premium", f"={I('rf')}+{I('beta')}*{I('erp')}+{I('shift')}", "0.00%", True)
    assert R["r"] == R["df"] + 2
    one("pv", "Ten years of cash, today", "", f"=SUMPRODUCT(C{R['fcf']}:L{R['fcf']},C{R['df']}:L{R['df']})")
    one("tv", "Everything after year ten, today", "Growing perpetuity", f"=L{R['fcf']}*(1+{I('gt')})/({c('r')}-{I('gt')})*L{R['df']}")
    one("ev", "Value of the business", "Moved from 30 September to the price date", f"=({c('pv')}+{c('tv')})*(1+{c('r')})^{I('roll')}")
    one("eq", "Value for shareholders", "Less debt, plus cash", f"={c('ev')}-{I('debt')}+{I('cash')}")
    one("fv", "Fair value a share", "", f"={c('eq')}/{I('shares')}", "$0.00", True)
    one("price", "Share price, 24 Dec 2026", "", f"={I('price')}", "$0.00")
    one("up", "Fair value against the price", "", f"={c('fv')}/{c('price')}-1", "+0.0%;-0.0%", True)
    S.widths(ws, [36, 56] + [12] * M.N)
    ws.freeze_panes = "C5"
    return R


def needed_sheet(wb, ref, rows):
    ws = wb.create_sheet("Needed growth")
    S.title(ws, "The revenue growth each share price needs", "Each row values the company at one growth rate. The next row moves the rate towards the price (secant steps) until the two meet.")
    out, r = {}, 4
    for co in M.COS:
        I = lambda k: ref[("ALL", k)] if ("ALL", k) in ref else ref[(co, k)]  # noqa: E731,B023
        sh, R = f"'{M.NAMES[co]}'!", rows[co]
        S.head(ws, r, [M.NAMES[co], "Growth"] + [f"Revenue x, year {t}" for t in range(1, M.N + 1)] + ["Value a share", "Less price"])
        for i in range(STEPS):
            q = r + 1 + i
            ws.cell(q, 1, f"Step {i + 1}")
            if i < 2:
                g = 0.10 + 0.05 * i
            else:
                a, b = q - 2, q - 1
                g = f"=IF(ABS(N{b}-N{a})<0.0000001,B{b},B{b}-N{b}*(B{b}-B{a})/(N{b}-N{a}))"
            ws.cell(q, 2, g).number_format = "0.0000%"
            for t in range(1, M.N + 1):
                prev = "1" if t == 1 else f"{C[t - 2]}{q}"
                ws.cell(q, 2 + t, f"={prev}*(1+IF({t}<={I('hold')},$B{q},$B{q}+({I('gt')}-$B{q})*({t}-{I('hold')})/({M.N}-{I('hold')})))").number_format = "0.000"
            mg, df = f"{sh}$C${R['margin']}:$L${R['margin']}", f"{sh}$C${R['df']}:$L${R['df']}"
            cash = f"{I('rev')}*(1-{I('tax')})*{I('conv')}"
            tv = f"L{q}*{sh}$L${R['margin']}*(1+{I('gt')})/({sh}$C${R['r']}-{I('gt')})*{sh}$L${R['df']}"
            ws.cell(q, 13, f"=((SUMPRODUCT(C{q}:L{q},{mg},{df})+{tv})*{cash}*(1+{sh}$C${R['r']})^{I('roll')}-{I('debt')}+{I('cash')})/{I('shares')}").number_format = "$0.00"
            ws.cell(q, 14, f"=M{q}-{I('price')}").number_format = "0.0000"
        out[co] = f"B{r + STEPS}"
        ws[out[co]].font = S.BOLD
        r += STEPS + 3
    ws.cell(r, 1, "Lead Mastercard's price needs, points of growth a year").font = S.BOLD
    ws.cell(r, 2, f"=({out['MA']}-{out['V']})*100").number_format = "0.00"
    ws.cell(r, 2).font = S.BOLD
    out["lead"] = f"B{r}"
    S.widths(ws, [30, 12] + [12] * 12)
    return out


def quarters_sheet(wb):
    ws = wb.create_sheet("Quarters")
    S.title(ws, "Net revenue by quarter and Mastercard's growth lead", "Reported net revenue, $ millions (SEC EDGAR). Growth compares the last four quarters with the four before.")
    S.head(ws, 4, ["Quarter end", "Visa", "Mastercard", "Visa, four quarter growth", "Mastercard, four quarter growth", "Lead, points"])
    for i, q in enumerate(M.read("quarters.csv")):
        r = 5 + i
        ws.cell(r, 1, q["quarter_end"]), ws.cell(r, 2, float(q["visa"])), ws.cell(r, 3, float(q["mastercard"]))
        if i >= 7:
            ws.cell(r, 4, f"=SUM(B{r - 3}:B{r})/SUM(B{r - 7}:B{r - 4})-1").number_format = "0.0%"
            ws.cell(r, 5, f"=SUM(C{r - 3}:C{r})/SUM(C{r - 7}:C{r - 4})-1").number_format = "0.0%"
            ws.cell(r, 6, f"=(E{r}-D{r})*100").number_format = "0.0"
    S.widths(ws, [14, 12, 12, 18, 18, 14])
    return r


def data_sheet(wb, name, file, note):
    ws = wb.create_sheet(name)
    S.title(ws, name, note)
    rs = M.read(file)
    S.head(ws, 4, list(rs[0]))
    for i, x in enumerate(rs):
        for j, (k, v) in enumerate(x.items(), 1):
            try:
                v = float(v) if k != "period" else v
            except ValueError:
                pass
            ws.cell(5 + i, j, v)
    S.widths(ws, [12, 12] + [18] * 6)


def summary(wb, rows, need):
    ws = wb.create_sheet("Summary", 0)
    S.title(ws, "How much faster does Mastercard have to grow?", "Live: follows the case chosen on Inputs. Analytical study, not investment advice.")
    ws["A3"], ws["B3"] = "Case shown", "=Inputs!C3"
    S.head(ws, 5, ["", "Visa", "Mastercard"])
    lines = [("Share price, 24 Dec 2026", "price", "$0.00"), ("Fair value a share", "fv", "$0.00"), ("Fair value against the price", "up", "+0.0%;-0.0%"), ("Discount rate", "r", "0.00%"), ("Operating margin, year 1", "margin", "0.0%")]
    for i, (lab, k, f) in enumerate(lines):
        ws.cell(6 + i, 1, lab)
        for j, c in enumerate(M.COS):
            ws.cell(6 + i, 2 + j, f"='{M.NAMES[c]}'!C{rows[c][k]}").number_format = f
    ws.cell(11, 1, "Growth the share price needs, five years").font = S.BOLD
    for j, c in enumerate(M.COS):
        x = ws.cell(11, 2 + j, f"='Needed growth'!{need[c]}")
        x.number_format, x.font = "0.0%", S.BOLD
    ws.cell(12, 1, "Lead Mastercard's price needs, points a year").font = S.BOLD
    ws.cell(12, 3, f"='Needed growth'!{need['lead']}").number_format = "0.0"
    S.widths(ws, [48, 16, 16])


def build(path):
    wb = Workbook()
    wb.remove(wb.active)
    ref = inputs_sheet(wb)
    rows = {c: company_sheet(wb, c, ref) for c in M.COS}
    need = needed_sheet(wb, ref, rows)
    summary(wb, rows, need)
    last = quarters_sheet(wb)
    data_sheet(wb, "Cash record", "cash.csv", "Operating cash, capital spending, capitalised software and stock pay, $ millions")
    data_sheet(wb, "Legal costs", "legal.csv", "Litigation provisions, which both companies leave out of adjusted expenses, $ millions")
    wb.save(path)
    return rows, need, last


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as t:   # through LibreOffice once, so previews show values
        build(os.path.join(t, FILE))
        subprocess.run(["soffice", "--headless", "--convert-to", "xlsx", "--outdir", t + "/out", os.path.join(t, FILE)], check=True, capture_output=True)
        print("wrote", shutil.copy(os.path.join(t, "out", FILE), os.path.join(M.HERE, FILE)))
