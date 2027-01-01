"""Writes nextera_dominion_model.xlsx: the same model as model.py with live formulas and a case selector.

    python3 build_model.py

Inputs!B3 picks the case: 1 cautious, 2 base, 3 company forecast. Change any blue cell and every sheet recalculates.
"""
import importlib.util, os, shutil, subprocess, sys, tempfile

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.worksheet.datavalidation import DataValidation

import model as M

# Cell styles are the ones of the bank model, which imports its own model.py, so it is loaded under that name for a moment.
BANK = os.path.join(os.path.dirname(M.HERE), "big-banks")


def _load(name, path):
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    sys.modules[name] = m
    s.loader.exec_module(m)
    return m


_mine = sys.modules.pop("model")
_load("model", os.path.join(BANK, "model.py"))
S = _load("bank_book", os.path.join(BANK, "build_model.py"))
sys.modules["model"] = _mine

FILE = "nextera_dominion_model.xlsx"
FMT = {"$m": "#,##0;(#,##0)", "m": "#,##0.0", "x": "0.0000", "$": "$#,##0.00", "%": "0.0%", "years": "0"}
SP, PE, M0 = "+0.0%;-0.0%;0.0%", '0.0"x"', "#,##0;(#,##0)"
COL = dict(zip(M.YEARS, "CDE"))


def inputs_sheet(wb):
    ws = wb.create_sheet("Inputs")
    S.title(ws, "Inputs", "One row per input with three cases, a label and a source. Column G feeds the model. Blue cells can be changed.")
    ws["A3"], ws["B3"], ws["C3"] = "Case (1 cautious, 2 base, 3 company forecast)", 2, '=CHOOSE(B3,"Cautious","Base","Company forecast")'
    ws["A3"].font, ws["B3"].font, ws["B3"].fill = S.BOLD, Font(color="1F4E9E", bold=True), S.KEY
    dv = DataValidation(type="list", formula1='"1,2,3"', allow_blank=False)
    ws.add_data_validation(dv)
    dv.add("B3")
    S.head(ws, 5, ["Key", "Description", "Unit", "Cautious", "Base", "Company", "Live", "Label", "Source"])
    ref = {}
    for r, row in enumerate(M.rows(), 6):
        ws.cell(r, 1, row["key"]), ws.cell(r, 2, row["description"]), ws.cell(r, 3, row["unit"])
        for j, c in enumerate(M.CASES):
            x = ws.cell(r, 4 + j, float(row[c]))
            x.font, x.number_format = S.BLUE, FMT[row["unit"]]
        x = ws.cell(r, 7, f"=CHOOSE($B$3,D{r},E{r},F{r})")
        x.number_format, x.fill = FMT[row["unit"]], S.KEY
        ws.cell(r, 8, row["label"]), ws.cell(r, 9, row["source"])
        ref[row["key"]] = f"Inputs!$G${r}"
    S.widths(ws, [16, 58, 8, 12, 12, 12, 12, 26, 110])
    ws.freeze_panes = "C6"
    return ref


class Sheet:
    """Label, how it works, then values. Remembers each line's row by key."""
    def __init__(self, wb, name, title, note, headers, widths):
        self.ws, self.r, self.at = wb.create_sheet(name), 5, {}
        S.title(self.ws, title, note)
        S.head(self.ws, 4, headers)
        S.widths(self.ws, widths)
        self.ws.freeze_panes = "C5"

    def line(self, key, label, how, cells, fmt=M0, bold=False):
        r = self.r
        self.ws.cell(r, 1, label).font = S.BOLD if bold else Font()
        self.ws.cell(r, 2, how).font = S.ITAL
        for i, f in enumerate(cells if isinstance(cells, list) else [cells]):
            x = self.ws.cell(r, 3 + i, f)
            x.number_format = fmt
            if bold:
                x.font, x.border = S.BOLD, S.LINE
        self.at[key] = r
        self.r += 1

    def gap(self, text=None):
        if text:
            self.r += 1
            self.ws.cell(self.r, 1, text).font = S.BOLD
        self.r += 1


def deal_sheet(wb, I):
    s = Sheet(wb, "Deal", "What NextEra pays", "Priced at the close of 15 May 2026, the last trading day before the announcement.", ["Line", "How", "Value"], [44, 66, 16])
    c = lambda k: f"$C${s.at[k]}"  # noqa: E731
    s.line("d_sh", "Dominion shares at closing, millions", "2027 net income / 2027 EPS, both from Dominion's own forecast", f"={I['d_ni_2027']}/{I['d_eps_2027']}", "#,##0.0")
    s.line("new_sh", "New NextEra shares, millions", "Dominion shares x exchange ratio, plus any extra shares", f"={c('d_sh')}*{I['ratio']}+{I['extra_sh']}", "#,##0.0", True)
    s.line("offer", "Offer per Dominion share", "Exchange ratio x NextEra price, plus cash", f"={I['ratio']}*{I['nee_price']}+{I['cash_ps']}", "$0.00", True)
    s.line("premium", "Premium over Dominion's price", "", f"={c('offer')}/{I['d_price']}-1", "0.0%")
    s.line("d_eps", "Dominion EPS 2028", "2028 net income / shares at closing", f"={I['d_ni_2028']}*{I['d_real']}/{c('d_sh')}", "$0.00")
    s.line("pe_nee", "NextEra: price / 2028 EPS", "", f"={I['nee_price']}/({I['nee_ni_2028']}/{I['nee_sh_2028']})", PE)
    s.line("pe_d", "Dominion before the deal: price / 2028 EPS", "", f"={I['d_price']}/{c('d_eps')}", PE)
    s.line("pe_offer", "Dominion at the offer: price / 2028 EPS", "Below NextEra's own multiple, so earnings per share rise", f"={c('offer')}/{c('d_eps')}", PE, True)
    s.line("up", "Cash and deal costs paid at closing, after tax, $m", "", f"={I['cash']}+{I['costs']}-{I['costs_tax']}")
    s.line("one_off", "All one time costs, after tax, $m", "Cash, deal costs and the full bill credits", f"={c('up')}+{I['credits']}*(1-{I['tax']})")
    s.gap("Cross check with the companies' own pro forma accounts (joint proxy statement, year 2025, GAAP)")
    s.line("g_ni", "Combined net income, $m", "NextEra 6,835 + Dominion 3,012 - adjustments 897", "=6835+3012-897")
    s.line("g_sh", "Combined diluted shares, millions", "2,070.6 + 731.1 new", "=2070.6+731.1", "#,##0.0")
    s.line("g_eps", "Combined EPS", "The proxy prints $3.19", f"={c('g_ni')}/{c('g_sh')}", "$0.00")
    s.line("g_acc", "Against NextEra alone ($3.30)", "GAAP 2025, with one year of bill credits and all deal costs", f"={c('g_eps')}/3.3-1", SP, True)
    s.line("g_price", "Accounting purchase price, $m", "731.1m shares x $84.84 (11 June 2026) + $360m cash. The proxy prints 62,387", "=731.1*84.84+360")
    s.line("g_gw", "Goodwill, $m", "Purchase price 62,387 - net assets 24,514. Not written off against earnings", "=62387-24514")
    return s


def eps_sheet(wb, I, D):
    s = Sheet(wb, "EPS", "Earnings per share with and without Dominion", "$ millions unless stated. Closing assumed at the end of 2027, so 2028 is the first full year.",
              ["Line", "How"] + [str(y) for y in M.YEARS], [44, 66, 14, 14, 14])
    d = lambda k: f"Deal!$C${D.at[k]}"  # noqa: E731
    c = lambda k, y: f"{COL[y]}{s.at[k]}"  # noqa: E731
    Y = M.YEARS
    s.line("nee", "NextEra net income, adjusted", "My NextEra report, or management's forecast in case 3", [f"={I[f'nee_ni_{y}']}" for y in Y])
    s.line("nee_sh", "NextEra average diluted shares, millions", "", [f"={I[f'nee_sh_{y}']}" for y in Y], "#,##0.0")
    s.line("eps0", "NextEra alone: EPS", "", [f"={c('nee', y)}/{c('nee_sh', y)}" for y in Y], "$0.00", True)
    s.gap()
    s.line("d_ni", "Dominion net income, adjusted", "Dominion management forecast x share delivered", [f"={I[f'd_ni_{y}']}*{I['d_real']}" for y in Y])
    s.line("save", "Cost savings, after tax", "", [f"={I['savings']}*(1-{I['tax']})" for y in Y])
    s.line("credit", "Customer bill credits, after tax", "Total / years, while they last", [f"=IF({i}<{I['credit_years']},{I['credits']}/{I['credit_years']}*(1-{I['tax']}),0)" for i, y in enumerate(Y)])
    spent = lambda i: "+".join([d("up")] + [c("credit", y) for y in Y[:i]])  # noqa: E731
    s.line("fund", "Interest on cash the deal uses, after tax", "Cash spent before the year, plus half of this year's credits", [f"=({spent(i)}+{c('credit', y)}/2)*{I['rate']}*(1-{I['tax']})" for i, y in enumerate(Y)])
    s.line("ni_adj", "Combined net income, before credits", "", [f"={c('nee', y)}+{c('d_ni', y)}+{c('save', y)}-{c('fund', y)}" for y in Y], M0, True)
    s.line("sh", "Combined shares, millions", "", [f"={c('nee_sh', y)}+{d('new_sh')}" for y in Y], "#,##0.0")
    s.line("eps_adj", "Combined EPS, before credits", "", [f"={c('ni_adj', y)}/{c('sh', y)}" for y in Y], "$0.00", True)
    s.line("acc_adj", "Change against NextEra alone", "", [f"={c('eps_adj', y)}/{c('eps0', y)}-1" for y in Y], SP, True)
    s.line("eps_all", "Combined EPS, after credits", "", [f"=({c('ni_adj', y)}-{c('credit', y)})/{c('sh', y)}" for y in Y], "$0.00", True)
    s.line("acc_all", "Change against NextEra alone", "", [f"={c('eps_all', y)}/{c('eps0', y)}-1" for y in Y], SP, True)
    s.gap()
    s.line("ratio_even", "Highest exchange ratio that still adds to 2028 EPS", "Before credits. The deal uses 0.8138", f"=(C{s.at['ni_adj']}/C{s.at['eps0']}-C{s.at['nee_sh']}-{I['extra_sh']})/{d('d_sh')}", "0.000", True)
    return s


def value_sheet(wb, I, D, E):
    s = Sheet(wb, "Value", "What a NextEra share is worth with Dominion inside", "2028 earnings at the price / earnings multiples of 15 May 2026. Change C5 to value Dominion's earnings differently.",
              ["Line", "How", "Value"], [52, 70, 16])
    d, e, c = (lambda k: f"Deal!$C${D.at[k]}"), (lambda k: f"EPS!$C${E.at[k]}"), (lambda k: f"$C${s.at[k]}")
    s.line("d_pe", "P/E the market puts on Dominion's earnings", "Base: the multiple Dominion had before the deal", f"={d('pe_d')}", PE)
    s.ws["C5"].fill = S.KEY
    s.line("worth", "Value of both companies' earnings, $m", "Each company's 2028 net income x its multiple", f"={d('pe_nee')}*{e('nee')}+{c('d_pe')}*{e('d_ni')}")
    s.line("mix", "Combined P/E", "", f"={c('worth')}/({e('nee')}+{e('d_ni')})", PE)
    s.line("save", "Value of savings, $m", "After tax savings x combined P/E", f"={c('mix')}*{e('save')}")
    s.line("one", "Less one time costs, $m", "", f"={d('one_off')}")
    s.line("value", "Value of a NextEra share", "(Earnings + savings - one time costs) / combined shares", f"=({c('worth')}+{c('save')}-{c('one')})/{e('sh')}", "$0.00", True)
    s.line("effect", "Against the price on 15 May 2026", "", f"={c('value')}/{I['nee_price']}-1", SP, True)
    s.line("d_value", "Value received per Dominion share", "Exchange ratio x value, plus cash", f"={I['ratio']}*{c('value')}+{I['cash_ps']}", "$0.00", True)
    s.line("d_effect", "Against the price on 15 May 2026", "", f"={c('d_value')}/{I['d_price']}-1", SP, True)
    s.gap("What has to be true for a NextEra holder to break even (one lever at a time)")
    s.line("gap", "Short of break even, $m", "", f"={I['nee_price']}*{e('sh')}-({c('worth')}+{c('save')}-{c('one')})")
    s.line("even_pe", "P/E needed on Dominion's earnings", "", f"={c('d_pe')}+{c('gap')}/({e('d_ni')}*(1+{e('save')}/({e('nee')}+{e('d_ni')})))", PE, True)
    s.line("even_save", "Or yearly savings needed, before tax, $m", "", f"={I['savings']}+{c('gap')}/{c('mix')}/(1-{I['tax']})", M0, True)
    s.line("even_lift", "Or lasting EPS above NextEra alone", "At the combined P/E", f"=({I['nee_price']}+{c('one')}/{e('sh')})/({c('mix')}*{e('eps0')})-1", "0.0%", True)
    s.line("years", "Years at 9% growth instead of 8% to get there", "The companies expect 9% or more, against 8% or more for NextEra alone", f"=ROUNDUP(LN(1+{c('even_lift')})/LN(1.09/1.08),0)", "0")
    s.gap("The Dominion holder's side")
    s.line("d_eps_get", "Earnings behind each Dominion share, 2028", "Exchange ratio x combined EPS, against Dominion alone", f"={I['ratio']}*{e('eps_adj')}/{d('d_eps')}-1", SP)
    s.line("d_div_get", "Dividend per Dominion share, 2028", "Exchange ratio x NextEra's dividend, against $2.67", f"={I['ratio']}*{I['nee_dps_2028']}/{I['d_dps']}-1", SP)
    return s


GR = (0.70, 0.75, 0.8138, 0.87, 0.95)
GS = (0, 500, 1000, 1500, 2000)
GP = (14, 15.5, 17, 18.5, 20, 21.5)


def sens_sheet(wb, I, D, E, V):
    ws = wb.create_sheet("Sensitivity")
    S.title(ws, "Sensitivity", "Live formulas, no data tables. The first grid is earnings, the second is value.")
    d, e, v = (lambda k: f"Deal!$C${D.at[k]}"), (lambda k: f"EPS!$C${E.at[k]}"), (lambda k: f"Value!$C${V.at[k]}")
    at = f"(1-{I['tax']})"
    ws["A4"] = "Change in 2028 EPS before credits: exchange ratio (down) x yearly savings, $m (across)"
    ws["A13"] = "Value of a NextEra share against 15 May 2026: P/E on Dominion's earnings (down) x yearly savings, $m (across)"
    ws["A4"].font = ws["A13"].font = S.BOLD
    S.head(ws, 5, [""] + list(GS))
    S.head(ws, 14, [""] + list(GS))
    for i, x in enumerate(GR, 6):
        ws.cell(i, 1, x).number_format = "0.0000"
        for j in range(5):
            c = "BCDEF"[j]
            ws.cell(i, 2 + j, f"=(({e('ni_adj')}-{e('save')}+{c}$5*{at})/({e('nee_sh')}+{d('d_sh')}*$A{i}+{I['extra_sh']}))/{e('eps0')}-1").number_format = SP
    for i, x in enumerate(GP, 15):
        ws.cell(i, 1, x).number_format = PE
        w = f"({d('pe_nee')}*{e('nee')}+$A{i}*{e('d_ni')})"
        for j in range(5):
            c = "BCDEF"[j]
            ws.cell(i, 2 + j, f"=({w}*(1+{c}$14*{at}/({e('nee')}+{e('d_ni')}))-{v('one')})/{e('sh')}/{I['nee_price']}-1").number_format = SP
    S.widths(ws, [22] + [14] * 5)


def summary(wb, D, E, V):
    ws = wb.create_sheet("Summary", 0)
    S.title(ws, "Does the Dominion deal pay off for NextEra's own shareholders?", "Live: follows the case chosen on Inputs. Analytical study, not investment advice.")
    ws["A3"], ws["B3"] = "Case shown", "=Inputs!C3"
    S.head(ws, 5, ["Question", "Answer"])
    for i, (lab, f, fmt) in enumerate([
        ("2028 EPS against NextEra alone, before bill credits", f"=EPS!C{E.at['acc_adj']}", SP), ("2028 EPS, after bill credits", f"=EPS!C{E.at['acc_all']}", SP),
        ("2030 EPS, credits over", f"=EPS!E{E.at['acc_all']}", SP), ("Value of a NextEra share against 15 May 2026", f"=Value!C{V.at['effect']}", SP),
        ("Value of a Dominion share against 15 May 2026", f"=Value!C{V.at['d_effect']}", SP), ("Dominion's P/E before the deal", f"=Deal!C{D.at['pe_d']}", PE),
        ("P/E Dominion's earnings need for break even", f"=Value!C{V.at['even_pe']}", PE), ("Or yearly savings needed, $m before tax", f"=Value!C{V.at['even_save']}", M0)], 6):
        ws.cell(i, 1, lab)
        ws.cell(i, 2, f).number_format = fmt
        ws.cell(i, 2).font = S.BOLD
    S.widths(ws, [56, 18])


def build(path):
    wb = Workbook()
    wb.remove(wb.active)
    I = inputs_sheet(wb)
    D = deal_sheet(wb, I)
    E = eps_sheet(wb, I, D)
    V = value_sheet(wb, I, D, E)
    sens_sheet(wb, I, D, E, V)
    summary(wb, D, E, V)
    wb.save(path)
    return D.at, E.at, V.at


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as t:   # through LibreOffice once, so previews show values
        build(os.path.join(t, FILE))
        subprocess.run(["soffice", "--headless", "--convert-to", "xlsx", "--outdir", t + "/out", os.path.join(t, FILE)], check=True, capture_output=True)
        print("wrote", shutil.copy(os.path.join(t, "out", FILE), os.path.join(M.HERE, FILE)))
