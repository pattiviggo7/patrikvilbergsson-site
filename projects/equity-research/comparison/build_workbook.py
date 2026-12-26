"""Writes comparison/nee_vs_duk.xlsx: the NEE vs DUK comparison with live formulas.

Inputs holds the figures taken from the two approved company models (bear, base and bull), each with the
cell it comes from in nextera_model.xlsx or duke_model.xlsx. Two selectors pick a case for each company,
and every comparison metric, the cross scenario matrix and the checks are Excel formulas on top.

    python3 comparison/build_workbook.py
"""
import json, os, sys
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.worksheet.datavalidation import DataValidation

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "shared"))
import compare as C  # noqa: E402
from xlsx_helpers import BOLD, BLUE, GREEN, ITAL, head, title  # noqa: E402

SCEN = C.SCEN
CM_N = json.load(open(os.path.join(os.path.dirname(HERE), "nextera", "data", "cellmap.json")))
CM_D = json.load(open(os.path.join(os.path.dirname(HERE), "duke", "data", "cellmap.json")))


def yc(cm, key, y):
    return cm[key][str(y)] if isinstance(cm.get(key), dict) else None


def raw_rows():
    """(key, label, unit, NEE getter, DUK getter, NEE source cell, DUK source cell)."""
    s5 = lambda k: (lambda o, I: sum(o[k][y] for y in C.YEARS))
    return [
        ("price", "Share price, close 18 Dec 2026", "$", lambda o, I: I["price"], lambda o, I: I["price"], CM_N["val.price"], "Inputs (price)"),
        ("eps_2025", "Adjusted EPS 2025 (reported)", "$", lambda o, I: I["eps_2025"], lambda o, I: I["eps_2025"], "Inputs (eps_2025)", "Inputs (eps_2025)"),
        ("eps_2027", "EPS 2027E", "$", lambda o, I: o["eps"][2027], lambda o, I: o["eps"][2027], yc(CM_N, "model.eps", 2027), yc(CM_D, "model.eps", 2027)),
        ("eps_2030", "EPS 2030E", "$", lambda o, I: o["eps"][2030], lambda o, I: o["eps"][2030], yc(CM_N, "model.eps", 2030), yc(CM_D, "model.eps", 2030)),
        ("dps_2026", "Dividend per share 2026", "$", lambda o, I: o["dps"][2026], lambda o, I: o["dps"][2026], yc(CM_N, "model.dps", 2026), yc(CM_D, "model.dps", 2026)),
        ("dps_2027", "Dividend per share 2027E", "$", lambda o, I: o["dps"][2027], lambda o, I: o["dps"][2027], yc(CM_N, "model.dps", 2027), yc(CM_D, "model.dps", 2027)),
        ("dps_2030", "Dividend per share 2030E", "$", lambda o, I: o["dps"][2030], lambda o, I: o["dps"][2030], yc(CM_N, "model.dps", 2030), yc(CM_D, "model.dps", 2030)),
        ("ppe_2025", "Regulated utility net plant 2025 (FPL; Duke utilities)", "$m", lambda o, I: o["fpl_ppe"][2025], lambda o, I: o["util_ppe"][2025], yc(CM_N, "model.fpl_ppe", 2025), yc(CM_D, "model.ppe", 2025)),
        ("ppe_2030", "Regulated utility net plant 2030E", "$m", lambda o, I: o["fpl_ppe"][2030], lambda o, I: o["util_ppe"][2030], yc(CM_N, "model.fpl_ppe", 2030), yc(CM_D, "model.ppe", 2030)),
        ("reg_ni_2025", "Regulated utility net income 2025", "$m", lambda o, I: I["fpl_ni_2025"], lambda o, I: I["util_ni_2025"], "Inputs (fpl_ni_2025)", "Inputs (util_ni_2025)"),
        ("reg_ni_2030", "Regulated utility net income 2030E (Duke after Brookfield's share)", "$m", lambda o, I: o["fpl_ni"][2030], lambda o, I: o["util_ni"][2030] - o["nci"][2030], yc(CM_N, "model.fpl_ni", 2030), "Model util_ni less nci, 2030"),
        ("reg_ni_2027", "Regulated utility net income 2027E", "$m", lambda o, I: o["fpl_ni"][2027], lambda o, I: o["util_ni"][2027] - o["nci"][2027], yc(CM_N, "model.fpl_ni", 2027), "Model util_ni less nci, 2027"),
        ("seg_ni_2027", "Segment net income 2027E (NEE: FPL plus NEER; Duke: utilities)", "$m", lambda o, I: o["fpl_ni"][2027] + o["neer_ni"][2027], lambda o, I: o["util_ni"][2027] - o["nci"][2027], "Model fpl_ni plus neer_ni, 2027", "Model util_ni less nci, 2027"),
        ("ni_2025", "Adjusted net income 2025", "$m", lambda o, I: o["ni_2025"], lambda o, I: o["ni_2025"], "eps_2025 x dil_2025", "eps_2025 x dil_2025"),
        ("ni_2030", "Net income 2030E", "$m", lambda o, I: o["ni"][2030], lambda o, I: o["ni"][2030], yc(CM_N, "model.ni", 2030), yc(CM_D, "model.ni", 2030)),
        ("fair_value", "Fair value (weighted)", "$", lambda o, I: o["fair_value"], lambda o, I: o["fair_value"], CM_N["val.fair_value"], CM_D["val.fair_value"]),
        ("fv_low", "Fair value range low", "$", lambda o, I: o["fv_low"], lambda o, I: o["fv_low"], CM_N["val.fv_low"], CM_D["val.fv_low"]),
        ("fv_high", "Fair value range high", "$", lambda o, I: o["fv_high"], lambda o, I: o["fv_high"], CM_N["val.fv_high"], CM_D["val.fv_high"]),
        ("ddm", "DDM value", "$", lambda o, I: o["ddm"], lambda o, I: o["ddm"], CM_N["val.ddm"], CM_D["val.ddm"]),
        ("pe_value", "P/E value", "$", lambda o, I: o["pe_value"], lambda o, I: o["pe_value"], CM_N["val.pe_value"], CM_D["val.pe_value"]),
        ("sotp", "Sum of the parts value", "$", lambda o, I: o["sotp"], lambda o, I: o["sotp"], CM_N["val.sotp"], CM_D["val.sotp"]),
        ("dcf", "FCFE DCF value (cross check)", "$", lambda o, I: o["dcf"], lambda o, I: o["dcf"], CM_N["val.dcf"], CM_D["val.dcf"]),
        ("pb_value", "Justified P/B value (cross check)", "$", lambda o, I: o["pb_value"], lambda o, I: o["pb_value"], CM_N["val.pb_value"], CM_D["val.pb_value"]),
        ("implied_coe", "Return implied by today's price (DDM, solved)", "%", lambda o, I: o["implied_coe"], lambda o, I: o["implied_coe"], "model.py (bisection)", "model.py (bisection)"),
        ("coe", "Cost of equity", "%", lambda o, I: o["coe"], lambda o, I: o["coe"], CM_N["val.coe"], CM_D["val.coe"]),
        ("bvps_2026", "Book value per share 2026E", "$", lambda o, I: o["bvps_2026"], lambda o, I: o["bvps_2026"], CM_N["val.bvps_2026"], CM_D["val.bvps_2026"]),
        ("ev", "Enterprise value (price x shares + debt + minorities + preferred less cash)", "$m", lambda o, I: o["ev"], lambda o, I: o["ev"], CM_N["val.ev"], CM_D["val.ev"]),
        ("ebitda_2026", "EBITDA 2026E", "$m", lambda o, I: o["ebitda"][2026], lambda o, I: o["ebitda"][2026], yc(CM_N, "model.ebitda", 2026), yc(CM_D, "model.ebitda", 2026)),
        ("ebitda_2027", "EBITDA 2027E", "$m", lambda o, I: o["ebitda"][2027], lambda o, I: o["ebitda"][2027], yc(CM_N, "model.ebitda", 2027), yc(CM_D, "model.ebitda", 2027)),
        ("ebitda_2030", "EBITDA 2030E", "$m", lambda o, I: o["ebitda"][2030], lambda o, I: o["ebitda"][2030], yc(CM_N, "model.ebitda", 2030), yc(CM_D, "model.ebitda", 2030)),
        ("debt_2025", "Debt 2025", "$m", lambda o, I: o["debt"][2025], lambda o, I: o["debt"][2025], yc(CM_N, "model.debt", 2025), yc(CM_D, "model.debt", 2025)),
        ("debt_2026", "Debt 2026E", "$m", lambda o, I: o["debt"][2026], lambda o, I: o["debt"][2026], yc(CM_N, "model.debt", 2026), yc(CM_D, "model.debt", 2026)),
        ("debt_2030", "Debt 2030E", "$m", lambda o, I: o["debt"][2030], lambda o, I: o["debt"][2030], yc(CM_N, "model.debt", 2030), yc(CM_D, "model.debt", 2030)),
        ("cfo_2026", "Operating cash flow 2026E", "$m", lambda o, I: o["cfo"][2026], lambda o, I: o["cfo"][2026], yc(CM_N, "model.cfo", 2026), yc(CM_D, "model.cfo", 2026)),
        ("cfo_2030", "Operating cash flow 2030E", "$m", lambda o, I: o["cfo"][2030], lambda o, I: o["cfo"][2030], yc(CM_N, "model.cfo", 2030), yc(CM_D, "model.cfo", 2030)),
        ("capex_sum", "Capex 2026 to 2030", "$m", s5("capex"), s5("capex"), "Model capex, sum 2026 to 2030", "Model capex, sum 2026 to 2030"),
        ("cfo_sum", "Operating cash flow 2026 to 2030", "$m", s5("cfo"), s5("cfo"), "Model cfo, sum", "Model cfo, sum"),
        ("nnd_sum", "Net new debt 2026 to 2030", "$m", s5("net_new_debt"), s5("net_new_debt"), "Model nnd, sum", "Model nnd, sum"),
        ("eq_sum", "New equity 2026 to 2030 (units, forwards, other)", "$m", s5("equity_cash"), s5("equity_cash"), "Model eq_cash, sum", "Model eq_cash, sum"),
        ("mcap", "Market value (price x shares end 2026)", "$m", lambda o, I: o["mcap"], lambda o, I: o["mcap"], CM_N["val.mcap"], CM_D["val.mcap"]),
        ("sh_2025", "Shares end 2025", "m", lambda o, I: o["sh_end"][2025], lambda o, I: o["sh_end"][2025], yc(CM_N, "model.sh_end", 2025), yc(CM_D, "model.sh_end", 2025)),
        ("sh_2030", "Shares end 2030E", "m", lambda o, I: o["sh_end"][2030], lambda o, I: o["sh_end"][2030], yc(CM_N, "model.sh_end", 2030), yc(CM_D, "model.sh_end", 2030)),
        ("cost_2030", "Average cost of debt 2030E", "%", lambda o, I: o["cost"][2030], lambda o, I: o["cost"][2030], yc(CM_N, "model.cost", 2030), yc(CM_D, "model.cost", 2030)),
        ("interest_2030", "Interest 2030E", "$m", lambda o, I: o["interest"][2030], lambda o, I: o["interest"][2030], yc(CM_N, "model.interest", 2030), yc(CM_D, "model.interest", 2030)),
    ]


# metric key -> Excel formula over raw keys in braces
FORMULAS = {
    "eps_cagr_25_30": "({eps_2030}/{eps_2025})^(1/5)-1",
    "eps_2027": "{eps_2027}",
    "dps_cagr_26_30": "({dps_2030}/{dps_2026})^(1/4)-1",
    "ratebase_cagr_25_30": "({ppe_2030}/{ppe_2025})^(1/5)-1",
    "reg_share_ni_growth": "({reg_ni_2030}-{reg_ni_2025})/({ni_2030}-{ni_2025})",
    "price": "{price}", "fair_value": "{fair_value}", "fv_low": "{fv_low}", "fv_high": "{fv_high}",
    "upside": "{fair_value}/{price}-1",
    "pe_2027": "{price}/{eps_2027}",
    "peg": "{price}/{eps_2027}/(100*(({eps_2030}/{eps_2025})^(1/5)-1))",
    "div_yield": "{dps_2027}/{price}",
    "ev_ebitda_2027": "{ev}/{ebitda_2027}",
    "p_book": "{price}/{bvps_2026}",
    "implied_coe": "{implied_coe}", "coe": "{coe}", "return_gap": "{implied_coe}-{coe}",
    "capex_26_30": "{capex_sum}", "capex_to_mcap": "{capex_sum}/{mcap}", "capex_to_cfo": "{capex_sum}/{cfo_sum}",
    "capex_per_ni_gain": "{capex_sum}/({ni_2030}-{ni_2025})",
    "debt_ebitda_2026": "{debt_2026}/{ebitda_2026}", "debt_ebitda_2030": "{debt_2030}/{ebitda_2030}",
    "cfo_debt_2026": "{cfo_2026}/{debt_2026}", "cfo_debt_2030": "{cfo_2030}/{debt_2030}",
    "debt_cagr_25_30": "({debt_2030}/{debt_2025})^(1/5)-1",
    "external_to_mcap": "({nnd_sum}+{eq_sum})/{mcap}", "equity_to_mcap": "{eq_sum}/{mcap}",
    "share_growth_25_30": "{sh_2030}/{sh_2025}-1",
    "cost_debt_2030": "{cost_2030}", "interest_to_ebitda_2030": "{interest_2030}/{ebitda_2030}",
    "reg_share_2027": "{reg_ni_2027}/{seg_ni_2027}",
}
NUMFMT = {"pct": "0.0%", "x": "0.00", "usd": "0.00", "musd": "#,##0"}
CELLMAP = {}


def build():
    R_n = {s: C.NEE.run(s) for s in SCEN}
    R_d = {s: C.DUK.run(s) for s in SCEN}
    I_n = {s: C.inputs(C.NEE, s) for s in SCEN}
    I_d = {s: C.inputs(C.DUK, s) for s in SCEN}
    CC = C.build()
    wb = Workbook()

    # ---------------------------------------------------------------- README
    ws = wb.active
    ws.title = "README"
    title(ws, "NextEra Energy (NEE) vs Duke Energy (DUK): comparison workbook",
          "Research cutoff 19 Dec 2026; prices close 18 Dec 2026. Neutral fair value ranges; no rating or price target.")
    lines = [
        "How it works",
        "Inputs: figures from the two approved company models for each case, with the cell they come from. Pick a case for each company in Inputs!C3 (NEE) and Inputs!F3 (DUK): 1 bear, 2 base, 3 bull.",
        "Compare: every comparison metric is a formula on the selected cases; 'Edge' names the stock the metric favours (within 2% is Even).",
        "Matrix: fair value vs price for each NEE case against each DUK case.",
        "Shocks and Breakevens: equal shocks applied to both engines (values from the Python engines, checked in checks.py).",
        "Dominion: NEE standalone vs pro forma if the combination closes. The combination is pending and is never treated as completed.",
        "Regulatory: allowed returns, rate plans, ratings and approvals from SEC filings.",
        "History: reported 2021 to 2025 figures from the Stage 2 database.",
        "Labels: Reported, Reported (non-GAAP), Guidance, Market, Management forecast, Assumption. Model outputs are estimates built on those inputs.",
        "Colour: blue = taken from the company models; black = formula; green = check.",
    ]
    for i, t in enumerate(lines, 4):
        ws.cell(i, 1, t).font = BOLD if i == 4 else Font()
    ws.column_dimensions["A"].width = 150

    # ---------------------------------------------------------------- Inputs
    wi = wb.create_sheet("Inputs")
    title(wi, "Figures from the company models", "Blue values come from nextera_model.xlsx and duke_model.xlsx (cells in columns K and L).")
    wi["A3"], wi["B3"], wi["C3"], wi["E3"], wi["F3"] = "Case (1 bear, 2 base, 3 bull)", "NEE", 2, "DUK", 2
    for c in ("A3", "B3", "E3"):
        wi[c].font = BOLD
    dv = DataValidation(type="whole", operator="between", formula1="1", formula2="3")
    wi.add_data_validation(dv)
    dv.add("C3")
    dv.add("F3")
    head(wi, 5, ["Key", "Item", "Unit", "NEE bear", "NEE base", "NEE bull", "DUK bear", "DUK base", "DUK bull",
                 "NEE selected", "DUK selected", "NEE source", "DUK source"],
         [16, 58, 6, 12, 12, 12, 12, 12, 12, 13, 13, 30, 30])
    # columns: D,E,F NEE; G,H,I DUK; J,K selected; L,M source
    ROW = {}
    for r, (k, lab, unit, gn, gd, sn, sd) in enumerate(raw_rows(), 6):
        ROW[k] = r
        wi.cell(r, 1, k)
        wi.cell(r, 2, lab)
        wi.cell(r, 3, unit)
        for j, s in enumerate(SCEN):
            wi.cell(r, 4 + j, gn(R_n[s], I_n[s])).font = BLUE
            wi.cell(r, 7 + j, gd(R_d[s], I_d[s])).font = BLUE
        wi.cell(r, 10, f"=CHOOSE($C$3,D{r},E{r},F{r})")
        wi.cell(r, 11, f"=CHOOSE($F$3,G{r},H{r},I{r})")
        wi.cell(r, 12, sn or "")
        wi.cell(r, 13, sd or "")
        fmt = "0.00%" if unit == "%" else ("#,##0" if unit in ("$m", "m") else "0.00")
        for c in range(4, 12):
            wi.cell(r, c).number_format = fmt
    CELLMAP["inputs.rows"] = ROW

    # ---------------------------------------------------------------- Compare
    wc = wb.create_sheet("Compare")
    title(wc, "NEE vs DUK on six dimensions (selected cases)",
          "Edge = the stock the metric favours on its own; it is not a rating. Within 2% (relative) is Even.")
    wc["A3"] = '="Cases: NEE "&CHOOSE(Inputs!C3,"bear","base","bull")&", DUK "&CHOOSE(Inputs!F3,"bear","base","bull")'
    wc["A3"].font = BOLD
    head(wc, 5, ["Dimension", "Metric", "NEE", "DUK", "Better", "Edge"], [20, 64, 12, 12, 9, 8])
    for r, (dim, k, lab, unit, better) in enumerate(C.TABLE, 6):
        wc.cell(r, 1, dim)
        wc.cell(r, 2, lab)
        for col, src in ((3, "J"), (4, "K")):
            f = FORMULAS[k]
            for rk, rr in ROW.items():
                f = f.replace("{" + rk + "}", f"Inputs!{src}{rr}")
            c = wc.cell(r, col, "=" + f)
            c.number_format = NUMFMT[unit]
        wc.cell(r, 5, better or "")
        wc.cell(r, 6, f'=IF(E{r}="","",IF(ABS(C{r}-D{r})/MAX(ABS(C{r}),ABS(D{r}),1E-9)<0.02,"Even",'
                      f'IF(E{r}="higher",IF(C{r}>D{r},"NEE","DUK"),IF(C{r}<D{r},"NEE","DUK"))))')
        CELLMAP[f"compare.{k}"] = r
    last = 5 + len(C.TABLE)
    wc.cell(last + 2, 2, "Metrics favouring NEE").font = BOLD
    wc.cell(last + 2, 3, f'=COUNTIF(F6:F{last},"NEE")')
    wc.cell(last + 3, 2, "Metrics favouring DUK").font = BOLD
    wc.cell(last + 3, 3, f'=COUNTIF(F6:F{last},"DUK")')
    wc.cell(last + 4, 2, "Even").font = BOLD
    wc.cell(last + 4, 3, f'=COUNTIF(F6:F{last},"Even")')
    wc.cell(last + 5, 2, "A count is not a verdict: the metrics overlap and carry different weight. See the comparison report.").font = ITAL
    CELLMAP["compare.counts"] = [last + 2, last + 3, last + 4]

    # ---------------------------------------------------------------- Matrix
    wm = wb.create_sheet("Matrix")
    title(wm, "Cross scenario matrix: NEE fair value vs price minus DUK fair value vs price",
          "Rows: NEE case. Columns: DUK case. Positive = NEE's gap to fair value is better.")
    head(wm, 4, ["", "Fair value vs price", "DUK bear", "DUK base", "DUK bull"], [14, 20, 12, 12, 12])
    fr, pr = ROW["fair_value"], ROW["price"]
    wm["A5"], wm["A6"], wm["A7"] = "NEE bear", "NEE base", "NEE bull"
    wm["A8"] = "DUK fair value vs price"
    for j, (cn, cd) in enumerate(zip("DEF", "GHI")):
        wm.cell(5 + j, 2, f"=Inputs!{cn}{fr}/Inputs!{cn}{pr}-1").number_format = "0.0%"
        wm.cell(8, 3 + j, f"=Inputs!{cd}{fr}/Inputs!{cd}{pr}-1").number_format = "0.0%"
    for i in range(3):
        for j in range(3):
            col = "CDE"[j]
            wm.cell(5 + i, 3 + j, f"=$B{5 + i}-{col}$8").number_format = "+0.0%;-0.0%"
    wm["A10"] = "Pairs where NEE's gap is better"
    wm["C10"] = "=COUNTIF(C5:E7,\">0\")"
    wm["A12"] = "Upside to bull / downside to bear (at today's price)"
    wm["A12"].font = BOLD
    wm["A13"], wm["A14"] = "NEE", "DUK"
    wm["C13"] = f"=(Inputs!F{fr}-Inputs!E{pr})/(Inputs!E{pr}-Inputs!D{fr})"
    wm["C14"] = f"=(Inputs!I{fr}-Inputs!H{pr})/(Inputs!H{pr}-Inputs!G{fr})"
    wm["A15"], wm["A16"] = "NEE bull to bear width / price", "DUK bull to bear width / price"
    wm["C15"] = f"=(Inputs!F{fr}-Inputs!D{fr})/Inputs!E{pr}"
    wm["C16"] = f"=(Inputs!I{fr}-Inputs!G{fr})/Inputs!H{pr}"
    for c in ("C13", "C14"):
        wm[c].number_format = "0.00"
    for c in ("C15", "C16"):
        wm[c].number_format = "0.0%"

    # ---------------------------------------------------------------- Methods
    wmt = wb.create_sheet("Methods")
    title(wmt, "Each valuation method on its own (base cases)", "Fair value vs price by method; does the ranking depend on the method?")
    head(wmt, 4, ["Method", "NEE value", "NEE vs price", "DUK value", "DUK vs price", "Favours"], [32, 12, 13, 12, 13, 10])
    for i, (k, lab) in enumerate([("ddm", "Dividend discount (3 stage)"), ("pe_value", "P/E on 2027E"), ("sotp", "Sum of the parts"),
                                  ("fair_value", "Weighted fair value"), ("dcf", "FCFE DCF (cross check)"),
                                  ("pb_value", "Justified P/B (cross check)")], 5):
        rr = ROW[k]
        wmt.cell(i, 1, lab)
        wmt.cell(i, 2, f"=Inputs!E{rr}").number_format = "0.00"
        wmt.cell(i, 3, f"=B{i}/Inputs!E{pr}-1").number_format = "0.0%"
        wmt.cell(i, 4, f"=Inputs!H{rr}").number_format = "0.00"
        wmt.cell(i, 5, f"=D{i}/Inputs!H{pr}-1").number_format = "0.0%"
        wmt.cell(i, 6, f'=IF(C{i}>E{i},"NEE","DUK")')
    CELLMAP["methods.rows"] = [5, 10]

    # ---------------------------------------------------------------- Shocks
    wsh = wb.create_sheet("Shocks")
    title(wsh, "Equal shocks to both base cases (% change vs the unshocked base)",
          "Values from the Python engines rerun with the shocked input; checks.py confirms each one.")
    head(wsh, 4, ["Shock", "Measure", "NEE", "DUK", "More exposed"], [62, 12, 10, 10, 13])
    for i, s in enumerate(CC["shocks"], 5):
        wsh.cell(i, 1, s["shock"])
        wsh.cell(i, 2, s["measure"])
        wsh.cell(i, 3, s["nee"]).number_format = "+0.0%;-0.0%"
        wsh.cell(i, 4, s["duk"]).number_format = "+0.0%;-0.0%"
        wsh.cell(i, 3).font = wsh.cell(i, 4).font = BLUE
        wsh.cell(i, 5, f'=IF(ABS(C{i})>ABS(D{i}),"NEE","DUK")')
    n = 5 + len(CC["shocks"]) + 1
    wsh.cell(n, 1, "Break evens (base cases)").font = BOLD
    be = CC["breakevens"]
    for j, (lab, v, f) in enumerate([
        ("NEE fair value vs price at DUK's cost of equity (no NEE premium)", be["nee_upside_same_coe_as_duk"], "0.0%"),
        ("NEE fair value at DUK's cost of equity ($)", be["nee_fv_same_coe_as_duk"], "0.00"),
        ("DUK fair value vs price with NEE's 0.5 point premium", be["duk_upside_with_nee_premium"], "0.0%"),
        ("NEE premium over DUK's cost of equity that equalises the two gaps", be["nee_premium_at_parity"], "+0.00%;-0.00%"),
        ("NEE P/E on 2027E that equalises the two gaps (base 19x)", be["nee_pe_at_parity"], "0.0"),
        ("NEE share price that equalises the two gaps (DUK price unchanged, $)", be["nee_price_at_parity"], "0.00"),
        ("Same, as a move from today's NEE price", be["relative_move_at_parity"], "+0.0%;-0.0%"),
    ], n + 1):
        wsh.cell(j, 1, lab)
        c = wsh.cell(j, 3, v)
        c.number_format, c.font = f, BLUE

    # ---------------------------------------------------------------- Dominion
    wd = wb.create_sheet("Dominion")
    title(wd, "NEE standalone vs pro forma for Dominion (pending; not treated as completed)",
          "Pro forma lines apply only if the combination closes (base case: end 2027, 80% probability).")
    d = CC["dominion"]["base"]
    head(wd, 4, ["Line", "2026", "2027", "2028", "2029", "2030"], [44, 11, 11, 11, 11, 11])
    lines = [("NEE standalone EPS", d["sa_eps"], "0.00"), ("NEE pro forma EPS", d["pf_eps"], "0.00"),
             ("NEE standalone debt / EBITDA", d["sa_debt_to_ebitda"], "0.00"), ("Pro forma debt / EBITDA", d["pf_debt_to_ebitda"], "0.00")]
    for i, (lab, ser, f) in enumerate(lines, 5):
        wd.cell(i, 1, lab)
        for j, y in enumerate(C.YEARS):
            v = ser[y]
            c = wd.cell(i, 2 + j, v if v is not None else "")
            c.number_format, c.font = f, BLUE
    wd.cell(9, 1, "Accretion (pro forma / standalone less 1)")
    for j in range(5):
        col = "BCDEF"[j]
        wd.cell(9, 2 + j, f'=IF({col}6="","",{col}6/{col}5-1)').number_format = "+0.0%;-0.0%"
    rows = [("Share of segment earnings from rate regulated utilities, standalone (%d)" % d["reg_share_year"], d["reg_share_sa"], "0.0%"),
            ("Same, pro forma with Dominion (%d)" % d["reg_share_year"], d["reg_share_pf"], "0.0%"),
            ("NEE holders' share of the combined company", d["nee_ownership"], "0.0%"),
            ("Probability of closing (base case assumption)", d["p_close"], "0%"),
            ("Deal value effect if it closes ($ per NEE share)", d["deal_value_effect"], "+0.00;-0.00"),
            ("Probability weighted effect ($ per NEE share)", d["prob_weighted_effect"], "+0.00;-0.00"),
            ("NEE standalone fair value ($)", d["fair_value_sa"], "0.00")]
    for i, (lab, v, f) in enumerate(rows, 11):
        wd.cell(i, 1, lab)
        c = wd.cell(i, 2, v)
        c.number_format, c.font = f, BLUE
    wd.cell(18, 1, "NEE fair value including the probability weighted deal effect ($)").font = BOLD
    wd.cell(18, 2, "=B17+B16").number_format = "0.00"
    CELLMAP["dominion.fv_pw"] = "Dominion!B18"

    # ---------------------------------------------------------------- Regulatory
    wr = wb.create_sheet("Regulatory")
    title(wr, "Regulatory exposure: allowed returns, rate plans, credit ratings, approvals", "From SEC filings up to 19 Dec 2026.")
    head(wr, 4, ["Company", "Jurisdiction", "Item", "Value", "Label", "Date", "Source", "Accession"], [9, 22, 46, 60, 11, 11, 60, 22])
    for i, r in enumerate(CC["reg"], 5):
        for j, k in enumerate(["company", "jurisdiction", "item", "value", "label", "date", "source", "accession"], 1):
            wr.cell(i, j, r[k]).alignment = Alignment(wrap_text=True, vertical="top")

    # ---------------------------------------------------------------- History
    wh = wb.create_sheet("History")
    title(wh, "Reported history, 2021 to 2025", "Stage 2 database (SEC XBRL) and company earnings releases (adjusted EPS).")
    import csv as _csv
    db = {(r["ticker"], r["period"]): r for r in _csv.DictReader(open(os.path.join(os.path.dirname(HERE), "shared", "data", "database.csv")))}
    disc = {(r["ticker"], r["period"], r["metric"]): r["value"]
            for r in _csv.DictReader(open(os.path.join(os.path.dirname(HERE), "shared", "data", "company_disclosures.csv")))}
    head(wh, 4, ["Company", "Line", "2021", "2022", "2023", "2024", "2025", "2021 to 2025"], [9, 36, 11, 11, 11, 11, 11, 13])
    r = 5
    hist_rows = {}
    for t in ("NEE", "DUK"):
        for lab, getter, kind in [("Adjusted EPS ($)", lambda p: float(disc[(t, p, "adjusted_eps")]), "cagr"),
                                  ("Dividend declared per share ($)", lambda p: float(db[(t, p)]["dps_declared"]), "cagr"),
                                  ("Capex ($m)", lambda p: float(db[(t, p)]["capex"]) / 1e6, "sum"),
                                  ("Operating cash flow ($m)", lambda p: float(db[(t, p)]["cfo"]) / 1e6, "sum"),
                                  ("Total debt ($m)", lambda p: float(db[(t, p)]["total_debt"]) / 1e6, "cagr")]:
            wh.cell(r, 1, t)
            wh.cell(r, 2, lab)
            for j, y in enumerate(range(2021, 2026)):
                c = wh.cell(r, 3 + j, getter(f"FY{y}"))
                c.font, c.number_format = BLUE, "0.00" if "$)" in lab else "#,##0"
            if kind == "cagr":
                wh.cell(r, 8, f"=(G{r}/C{r})^(1/4)-1").number_format = "0.0%"
            else:
                wh.cell(r, 8, f"=SUM(C{r}:G{r})").number_format = "#,##0"
            hist_rows[(t, lab)] = r
            r += 1
        wh.cell(r, 2, "Capex / operating cash flow, 2021 to 2025")
        wh.cell(r, 8, f"=H{hist_rows[(t, 'Capex ($m)')]}/H{hist_rows[(t, 'Operating cash flow ($m)')]}").number_format = "0.00"
        hist_rows[(t, "capex_to_cfo")] = r
        r += 2
    CELLMAP["history.rows"] = {f"{k[0]}|{k[1]}": v for k, v in hist_rows.items()}

    # ---------------------------------------------------------------- Checks
    wk = wb.create_sheet("Checks")
    title(wk, "Workbook checks (all should be TRUE)")
    head(wk, 3, ["Check", "Result"], [80, 10])
    rN, rD = CELLMAP["compare.upside"], CELLMAP["compare.upside"]
    checks = [
        ("Selected NEE column equals the chosen case for every input", f"=SUMPRODUCT(ABS(Inputs!J6:J{5 + len(ROW)}-CHOOSE(Inputs!C3,Inputs!D6:D{5 + len(ROW)},Inputs!E6:E{5 + len(ROW)},Inputs!F6:F{5 + len(ROW)})))<1E-9"),
        ("Selected DUK column equals the chosen case for every input", f"=SUMPRODUCT(ABS(Inputs!K6:K{5 + len(ROW)}-CHOOSE(Inputs!F3,Inputs!G6:G{5 + len(ROW)},Inputs!H6:H{5 + len(ROW)},Inputs!I6:I{5 + len(ROW)})))<1E-9"),
        ("Fair value sits inside its range (both, every case)",
         f"=AND(SUMPRODUCT((Inputs!D{fr}:I{fr}<Inputs!D{ROW['fv_low']}:I{ROW['fv_low']}-1E-9)*1)=0,SUMPRODUCT((Inputs!D{fr}:I{fr}>Inputs!D{ROW['fv_high']}:I{ROW['fv_high']}+1E-9)*1)=0)"),
        ("Bear < base < bull fair value for both", f"=AND(Inputs!D{fr}<Inputs!E{fr},Inputs!E{fr}<Inputs!F{fr},Inputs!G{fr}<Inputs!H{fr},Inputs!H{fr}<Inputs!I{fr})"),
        ("Matrix diagonal for the selected pair equals Compare (when both selections are the same case)",
         f"=IF(Inputs!C3=Inputs!F3,ABS(INDEX(Matrix!C5:E7,Inputs!C3,Inputs!F3)-(Compare!C{rN}-Compare!D{rD}))<1E-9,TRUE)"),
        ("Edge counts add up to the metrics that have a direction",
         f"=Compare!C{CELLMAP['compare.counts'][0]}+Compare!C{CELLMAP['compare.counts'][1]}+Compare!C{CELLMAP['compare.counts'][2]}=COUNTIF(Compare!E6:E{last},\"?*\")"),
        ("Dominion accretion equals pro forma EPS / standalone EPS less 1 (2030)", "=ABS(Dominion!F9-(Dominion!F6/Dominion!F5-1))<1E-12"),
    ]
    for i, (lab, f) in enumerate(checks, 4):
        wk.cell(i, 1, lab)
        wk.cell(i, 2, f).font = GREEN
    wk.cell(5 + len(checks), 1, "All checks pass").font = BOLD
    wk.cell(5 + len(checks), 2, f"=AND(B4:B{3 + len(checks)})").font = BOLD
    CELLMAP["checks.all"] = f"Checks!B{5 + len(checks)}"

    # ---------------------------------------------------------------- Sources
    wso = wb.create_sheet("Sources")
    title(wso, "References (APA 7th edition)")
    wso.column_dimensions["A"].width = 160
    refs = [
        "Dominion Energy, Inc., & NextEra Energy, Inc. (2026). Joint proxy statement/prospectus (Form DEFM14A, accession 0001104659-26-087585). U.S. Securities and Exchange Commission. https://www.sec.gov/",
        "Duke Energy Corporation. (2026a). Annual report on Form 10-K for the fiscal year ended December 31, 2025 (accession 0001326160-26-000014). U.S. Securities and Exchange Commission. https://www.sec.gov/",
        "Duke Energy Corporation. (2026b). Quarterly report on Form 10-Q for the quarter ended September 30, 2026 (accession 0001326160-26-000051). U.S. Securities and Exchange Commission. https://www.sec.gov/",
        "Duke Energy Corporation. (2026c). Current report on Form 8-K: North Carolina Utilities Commission orders (accession 0001104659-26-128747). U.S. Securities and Exchange Commission. https://www.sec.gov/Archives/edgar/data/1326160/000110465926128747/tm2629986d1_8k.htm",
        "Duke Energy Corporation. (2026d). Current report on Form 8-K: Duke Energy Indiana rate filing (accession 0001104659-26-132820). U.S. Securities and Exchange Commission. https://www.sec.gov/Archives/edgar/data/1326160/000110465926132820/tm2630694d1_8k.htm",
        "NextEra Energy, Inc. (2026a). Annual report on Form 10-K for the fiscal year ended December 31, 2025 (accession 0000753308-26-000015). U.S. Securities and Exchange Commission. https://www.sec.gov/",
        "NextEra Energy, Inc. (2026b). Rule 425 communication: Regulatory update on the proposed combination with Dominion Energy (accession 0001104659-26-138570). U.S. Securities and Exchange Commission. https://www.sec.gov/Archives/edgar/data/753308/000110465926138570/tm2627455d17_425.htm",
        "Company model sources (10-K, 10-Q, earnings releases, Damodaran, U.S. Treasury, share prices) are listed on the Sources sheet of nextera_model.xlsx and duke_model.xlsx.",
    ]
    for i, t in enumerate(refs, 3):
        wso.cell(i, 1, t).alignment = Alignment(wrap_text=True)

    out = os.path.join(HERE, "nee_vs_duk.xlsx")
    wb.save(out)
    json.dump(CELLMAP, open(os.path.join(HERE, "data", "cellmap.json"), "w"), indent=1)
    C.write(CC)
    print("wrote", out)


if __name__ == "__main__":
    build()
