"""Writes sports_teams_model.xlsx: the same model as model.py with live formulas and a case selector.

    python3 build_model.py

Change Inputs!B3 to 1 (bear), 2 (base) or 3 (bull) and every sheet recalculates. The wait each price assumes has a closed
form (a ratio of logarithms), so no Goal Seek or macro is involved.
"""
import importlib.util as _u
import os, shutil, subprocess, sys, tempfile

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.worksheet.datavalidation import DataValidation

import model as M

_m = sys.modules.pop("model")  # the cell styles are the ones of the bank model
B = os.path.join(os.path.dirname(M.HERE), "big-banks")
_s = _u.spec_from_file_location("model", os.path.join(B, "model.py"))
sys.modules["model"] = _u.module_from_spec(_s); _s.loader.exec_module(sys.modules["model"])
_s = _u.spec_from_file_location("bank_book", os.path.join(B, "build_model.py"))
S = _u.module_from_spec(_s); _s.loader.exec_module(S)
sys.modules["model"] = _m

FMT = {**S.FMT, "n": "0.0"}
FILE = "sports_teams_model.xlsx"
COL = dict(zip(M.COS, "CDEF"))
MONEY = "#,##0;(#,##0)"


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
    S.widths(ws, [10, 10, 52, 7, 11, 11, 11, 12, 18, 100])
    ws.freeze_panes = "C6"
    return ref


def teams_sheet(wb, ref):
    ws = wb.create_sheet("Teams")
    S.title(ws, "From share price to team value, and back", "$ millions unless stated. Top: what the price says the team is worth. Bottom: what a share is worth if the team is sold after a wait.")
    S.head(ws, 4, ["Line", "How"] + [M.NAMES[c] for c in M.COS])
    R, st = {}, {"r": 5}

    def row(key, label, note, f, fmt=MONEY, bold=False):
        r = st["r"]
        R[key] = r
        ws.cell(r, 1, label).font = S.BOLD if bold else Font()
        ws.cell(r, 2, note).font = S.ITAL
        for co, col in COL.items():
            I = lambda k: ref[("ALL", k)] if ("ALL", k) in ref else ref[(co, k)]  # noqa: E731,B023
            x = ws[f"{col}{r}"]
            x.value, x.number_format = "=" + f(I, lambda k: f"{col}{R[k]}"), fmt  # noqa: B023
            if bold:
                x.font, x.border = S.BOLD, S.LINE
        st["r"] += 1

    row("price", "Share price, 31 Dec 2026", "", lambda I, c: I("price"), "$0.00")
    row("mcap", "Market value", "Price x shares of every class", lambda I, c: f"{c('price')}*{I('shares')}")
    row("debt", "Plus debt and other claims", "", lambda I, c: I("debt"))
    row("cash", "Less cash", "", lambda I, c: f"-{I('cash')}")
    row("prop", "Less property", "The Battery Atlanta for the Braves", lambda I, c: f"-{I('property')}")
    row("implied", "Team value inside the share price", "", lambda I, c: f"SUM({c('mcap')}:{c('prop')})", bold=True)
    row("team", "Published value of the team", "", lambda I, c: I("team"))
    row("gap", "Share price against the published value", "", lambda I, c: f"{c('implied')}/{c('team')}-1", "+0.0%;-0.0%", True)
    st["r"] += 1
    row("r", "Discount rate", "Treasury + beta x equity risk premium", lambda I, c: f"{I('rf')}+{I('beta')}*{I('erp')}+{I('shift')}", "0.00%")
    row("step", "Value left after one year of waiting", "(1 + growth) / (1 + discount rate)", lambda I, c: f"(1+{I('g')})/(1+{c('r')})", "0.0000")
    row("wait", "Years until a sale that the price assumes", "ln(implied / published) / ln(value left after a year)", lambda I, c: f"LN({c('implied')}/{c('team')})/LN({c('step')})", "0.0", True)
    st["r"] += 1
    row("now", "Team value today, with the wait on Inputs", "Published value x (value left after a year) ^ years", lambda I, c: f"{c('team')}*{c('step')}^{I('wait')}")
    row("eq", "Value for shareholders", "Plus property and cash, less debt", lambda I, c: f"{c('now')}+{I('property')}-{I('debt')}+{I('cash')}")
    row("fv", "Fair value a share", "", lambda I, c: f"{c('eq')}/{I('shares')}", "$0.00", True)
    row("up", "Fair value against the price", "", lambda I, c: f"{c('fv')}/{c('price')}-1", "+0.0%;-0.0%", True)
    row("sold", "A share if the team were sold today at its published value", "Before tax and deal costs", lambda I, c: f"({c('team')}+{I('property')}-{I('debt')}+{I('cash')})/{I('shares')}", "$0.00")
    S.widths(ws, [52, 50] + [20] * 4)
    ws.freeze_panes = "C5"
    return R


def deals_sheet(wb):
    ws = wb.create_sheet("Team sales")
    S.title(ws, "What buyers of whole teams paid against Forbes", "Sales of control agreed since October 2024 in the NBA, NHL and MLB that I could find, $ millions. Forbes's latest value before the agreement.")
    S.head(ws, 4, ["Team", "League", "Agreed", "Price", "Forbes before", "Price against Forbes", "Note"])
    D = M.deals()
    for r, d in enumerate(D, 5):
        for j, k in enumerate(("team", "league", "agreed", "price", "forbes"), 1):
            ws.cell(r, j, d[k])
        ws.cell(r, 6, f"=D{r}/E{r}-1").number_format = "+0.0%;-0.0%"
        ws.cell(r, 7, d["note"])
    r = 5 + len(D)
    ws.cell(r, 1, "Median").font = S.BOLD
    ws.cell(r, 6, f"=MEDIAN(F5:F{r - 1})").number_format = "+0.0%;-0.0%"
    S.widths(ws, [28, 9, 11, 11, 14, 20, 46])
    return f"F{r}"


def history_sheet(wb, R):
    ws = wb.create_sheet("MSG history")
    S.title(ws, "MSG Sports against Forbes's value of its two teams", "It owned the Knicks and the Rangers until October 2026. $ millions, 30 June. Last row: both new companies together.")
    S.head(ws, 4, ["Date", "Market value", "Debt", "Cash", "Implied value of both teams", "Forbes, Knicks", "Forbes, Rangers", "Gap"])
    H = M.read("history.csv")
    for r, h in enumerate(H, 5):
        ws.cell(r, 1, h["date"])
        for j, k in ((2, "market_value"), (3, "debt"), (4, "cash"), (6, "forbes_knicks"), (7, "forbes_rangers")):
            ws.cell(r, j, float(h[k])).number_format = MONEY
        ws.cell(r, 5, f"=B{r}+C{r}-D{r}").number_format = MONEY
    r, E = 5 + len(H), M.estimates()
    ws.cell(r, 1, "2026-12-31")
    ws.cell(r, 5, f"=Teams!C{R['implied']}+Teams!D{R['implied']}").number_format = MONEY
    ws.cell(r, 6, E["MSGK"]["Forbes"]), ws.cell(r, 7, E["MSGR"]["Forbes"])
    for q in range(5, r + 1):
        ws.cell(q, 8, f"=E{q}/(F{q}+G{q})-1").number_format = "+0.0%;-0.0%"
    S.widths(ws, [14, 14, 10, 10, 28, 16, 16, 10])


def estimates_sheet(wb):
    ws = wb.create_sheet("Published values")
    S.title(ws, "Published estimates used", "Whole team values by three publishers, $ millions. Estimates, not prices.")
    S.head(ws, 4, ["Company", "Publisher", "Date", "Value"])
    for r, e in enumerate(M.read("estimates.csv"), 5):
        for j, v in enumerate((M.NAMES[e["company"]], e["publisher"], e["date"], float(e["value"])), 1):
            ws.cell(r, j, v)
    S.widths(ws, [24, 14, 14, 12])


def summary(wb, R, med):
    ws = wb.create_sheet("Summary", 0)
    S.title(ws, "What does the stock market say a sports team is worth?", "Live: follows the case chosen on Inputs. Analytical study, not investment advice.")
    ws["A3"], ws["B3"] = "Case shown", "=Inputs!C3"
    S.head(ws, 5, [""] + [M.NAMES[c] for c in M.COS])
    for i, (lab, k, f) in enumerate([("Share price, 31 Dec 2026", "price", "$0.00"), ("Team value inside the price, $m", "implied", MONEY), ("Published value, $m", "team", MONEY), ("Gap", "gap", "+0.0%;-0.0%"),
                                     ("Years until a sale the price assumes", "wait", "0.0"), ("Fair value a share", "fv", "$0.00"), ("Fair value against the price", "up", "+0.0%;-0.0%")]):
        ws.cell(6 + i, 1, lab)
        for j, c in enumerate(M.COS):
            ws.cell(6 + i, 2 + j, f"=Teams!{COL[c]}{R[k]}").number_format = f
    ws.cell(14, 1, "Buyers of whole teams paid, against Forbes (median)")
    ws.cell(14, 2, f"='Team sales'!{med}").number_format = "+0.0%;-0.0%"
    S.widths(ws, [52] + [20] * 4)


def build(path):
    wb = Workbook()
    wb.remove(wb.active)
    ref = inputs_sheet(wb)
    R = teams_sheet(wb, ref)
    med = deals_sheet(wb)
    history_sheet(wb, R)
    estimates_sheet(wb)
    summary(wb, R, med)
    wb.save(path)
    return R, med


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as t:   # through LibreOffice once, so previews show values
        build(os.path.join(t, FILE))
        subprocess.run(["soffice", "--headless", "--convert-to", "xlsx", "--outdir", t + "/out", os.path.join(t, FILE)], check=True, capture_output=True)
        print("wrote", shutil.copy(os.path.join(t, "out", FILE), os.path.join(M.HERE, FILE)))
