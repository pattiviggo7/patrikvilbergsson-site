"""Write duke_model.xlsx: the integrated Duke Energy model with live formulas (same layout as NextEra).

Scenario selector on Inputs!G2 (1 bear, 2 base, 3 bull). model.py holds the same logic in Python and
checks_duke.py compares the recalculated workbook with it. Cell addresses go to data/cellmap.json.

    python3 build_model.py
"""
import csv, json, os, sys
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.utils import get_column_letter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(1, os.path.join(HERE, "..", "shared"))
import model  # noqa: E402  (duke engine)
from xlsx_helpers import Sheet, head, title, COL, HEAD, SUB, WHITE, BOLD, BLUE, ITAL, NAVY  # noqa: E402

YEARS = model.YEARS
ALL = [2025] + YEARS
CELLMAP = {}


def load_csv(name):
    return list(csv.DictReader(open(os.path.join(HERE, "data", name))))


def build():
    inputs, series = load_csv("inputs.csv"), load_csv("series.csv")
    wb = Workbook()
    ws = wb.active
    ws.title = "README"
    notes = [
        ("Duke Energy (DUK): integrated forecast and valuation model", True),
        ("Research cutoff 19 Dec 2026. Prices are the 18 Dec 2026 close. Stage 4 of the NEE vs DUK research platform.", False),
        ("FY2026 is NOT a reported year: it is set from management guidance ($6.80 adjusted EPS, top of the $6.70 to $6.80 range).", False),
        ("Scenario selector: Inputs!G2 (1 = bear, 2 = base, 3 = bull). Every sheet recalculates from it.", False),
        ("Labels on every input: Reported, Reported (non-GAAP), Guidance, Market, Assumption. Duke publishes no multi year forecast, so", False),
        ("the five year path is built from the $103bn capital plan (total = guidance, yearly split = assumption) and earned returns.", False),
        ("No consensus estimates are used. Colours: blue = typed number, green = formula reading an input, black = formula.", False),
        ("Units: $ millions and millions of shares unless stated; per share in dollars.", False),
        ("", False),
        ("Sheets: Inputs, Series, Model (utilities = net PP&E x equity share x ROE, less Brookfield's share of Duke Energy Florida;", False),
        ("parent cost grows with parent debt; funding plan with debt as the balancing item), Valuation, Sensitivity, Scenarios, Peers, Checks, Sources.", False),
        ("", False),
        ("Neutral research: the model gives a fair value range, not a rating or a price target.", False),
    ]
    for i, (t, b) in enumerate(notes, 1):
        ws.cell(i, 1, t).font = Font(bold=b, size=13 if i == 1 else 11, color=NAVY if b else None)
    ws.column_dimensions["A"].width = 130

    wi = wb.create_sheet("Inputs")
    title(wi, "Inputs", "Pick the scenario in G2. Column G is the live value every formula uses.")
    wi["F2"], wi["G2"] = "Scenario (1 bear, 2 base, 3 bull):", 2
    wi["F2"].font = BOLD
    wi["G2"].font = Font(bold=True, color="1F4E9E", size=12)
    wi["G2"].fill = PatternFill("solid", fgColor="FFF2CC")
    wb.defined_names["scenario"] = DefinedName("scenario", attr_text="Inputs!$G$2")
    head(wi, 4, ["Key", "Description", "Unit", "Bear", "Base", "Bull", "Live", "Label", "Source"], [18, 62, 7, 10, 10, 10, 11, 22, 90])
    r = 5
    for row in inputs:
        wi.cell(r, 1, row["key"]); wi.cell(r, 2, row["description"]); wi.cell(r, 3, row["unit"])
        for j, s in enumerate(model.SCEN):
            wi.cell(r, 4 + j, float(row[s])).font = BLUE
        wi.cell(r, 7, f"=CHOOSE(scenario,D{r},E{r},F{r})").font = BOLD
        fmt = "0.00%" if row["unit"] == "%" else ("#,##0.0000" if row["unit"] in ("sh", "x", "$") else "#,##0.###")
        for j in range(4, 8):
            wi.cell(r, j).number_format = fmt
        wi.cell(r, 8, row["label"]); wi.cell(r, 9, row["source"])
        wb.defined_names[f"in_{row['key']}"] = DefinedName(f"in_{row['key']}", attr_text=f"Inputs!$G${r}")
        r += 1
    wi.freeze_panes = "A5"

    wsr = wb.create_sheet("Series")
    title(wsr, "Year by year inputs")
    head(wsr, 4, ["Key", "Description", "", "2026", "2027", "2028", "2029", "2030", "Label", "Source"], [18, 52, 4, 11, 11, 11, 11, 11, 14, 90])
    SR, r = {}, 5
    for row in series:
        wsr.cell(r, 1, row["key"]); wsr.cell(r, 2, row["description"])
        for y in YEARS:
            c = wsr.cell(r, ord(COL[y]) - 64, float(row[str(y)]))
            c.font, c.number_format = BLUE, ("0.00%" if row["key"] == "nci_avg" else "#,##0")
        wsr.cell(r, 9, row["label"]); wsr.cell(r, 10, row["source"])
        SR[row["key"]] = r
        r += 1

    def ser(key, y):
        return f"Series!{COL[y]}{SR[key]}"

    wm = wb.create_sheet("Model")
    title(wm, "Duke Energy: five year model", "2025 = reported. 2026 = guidance year. 2027 to 2030 = forecast. $ millions.")
    head(wm, 4, ["Line", "Type", "2025A", "2026G", "2027E", "2028E", "2029E", "2030E"], [52, 20, 11, 11, 11, 11, 11, 11])
    M = Sheet(wm, 4)
    M.section("Regulated utilities (Carolinas, Progress, Florida, Ohio, Indiana, Piedmont)")
    M.line("capex", "Capital expenditure", "Guidance total / Assumption",
           {2025: "=in_nee_capex_2025", **{y: (f"={ser('capex_plan', y)}" if y == 2026 else f"={ser('capex_plan', y)}*in_capex_real") for y in YEARS}})
    ppe_row = M.r + 1
    M.line("dep", "Utility depreciation (rate x opening net PP&E)", "Forecast",
           {2025: "=in_util_da_2025", **{y: f"=in_util_dep_rate*{COL[y - 1]}{ppe_row}" for y in YEARS}})
    M.line("ppe", "Utility net PP&E (rate base proxy)", "Forecast",
           {2025: "=in_util_ppe_2025", **{y: f"={COL[y - 1]}{ppe_row}+{M.ref('capex', y)}*in_util_capex_share-{M.ref('dep', y)}" for y in YEARS}})
    M.line("eq", "Utility common equity (equity share x net PP&E)", "Forecast",
           {2025: "=in_util_eq_2025", **{y: f"=in_util_eq_share*{M.ref('ppe', y)}" for y in YEARS}})
    roe25 = M.single("roe25", "Utility ROE earned in 2025 (used for 2026)", "Derived", "=in_util_ni_2025/AVERAGE(in_util_eq_2024,in_util_eq_2025)", "0.00%")
    M.line("util_ni", "Utility net income", "Forecast",
           {2025: "=in_util_ni_2025", **{y: f"={roe25 if y == 2026 else 'in_util_roe'}*AVERAGE({M.ref('eq', y - 1)},{M.ref('eq', y)})" for y in YEARS}}, bold=True)
    M.line("nci_avg", "Brookfield average stake in Florida Progress", "Reported schedule", {y: f"={ser('nci_avg', y)}" for y in YEARS}, fmt="0.0%")
    M.line("nci", "Less: Brookfield share of Duke Energy Florida income", "Forecast",
           {y: f"=in_def_share*{M.ref('util_ni', y)}*{M.ref('nci_avg', y)}" for y in YEARS})
    eui = M.single("eui_share", "Electric share of utility income (FY2025)", "Derived", "=in_eui_ni_2025/(in_eui_ni_2025+in_gas_ni_2025)", "0.0%")
    M.line("eui_ni", "Electric Utilities and Infrastructure (after Brookfield share)", "Forecast",
           {y: f"={M.ref('util_ni', y)}*{eui}-{M.ref('nci', y)}" for y in YEARS})
    M.line("gas_ni", "Gas Utilities and Infrastructure", "Forecast", {y: f"={M.ref('util_ni', y)}*(1-{eui})" for y in YEARS})

    M.section("Shares and dividends")
    ush = M.single("u_sh", "Shares from August 2026 equity units at today's price (m)", "Derived",
                   "=in_u_notional/50*IF(in_price<=in_u_ref,in_u_max,IF(in_price>=in_u_cap,in_u_min,50/in_price))")
    M.line("new_sh", "Forward and unit settlements (shares)", "Reported terms",
           {y: {2027: "=in_fwd_shares", 2029: f"={ush}"}.get(y, "=0") for y in YEARS}, fmt="#,##0.00")
    M.line("other_eq", "Other new common equity", "Assumption", {y: ("=0" if y == 2026 else "=in_other_eq") for y in YEARS})
    M.line("eq_cash", "Total new equity (cash)", "Forecast",
           {y: f"={M.ref('other_eq', y)}+{ {2027: 'in_fwd_cash', 2029: 'in_u_notional'}.get(y, '0') }" for y in YEARS})
    sh_row = M.r
    M.line("sh_end", "Shares outstanding, year end (m)", "Forecast",
           {2025: "=in_shares_end2025", 2026: "=in_shares_end2026",
            **{y: f"={COL[y - 1]}{sh_row}+{M.ref('new_sh', y)}+{M.ref('other_eq', y)}/in_price" for y in YEARS[1:]}}, fmt="#,##0.0")
    M.line("avg_dil", "Average diluted shares (m)", "Forecast",
           {2025: "=in_dil_2025", **{y: f"=AVERAGE({M.ref('sh_end', y - 1)},{M.ref('sh_end', y)})+in_dil_securities" for y in YEARS}}, fmt="#,##0.0")
    dps_row = M.r
    M.line("dps", "Dividend per share ($)", "Reported / Assumption",
           {2026: "=in_dps_2026", **{y: f"={COL[y - 1]}{dps_row}*(1+in_dps_g)" for y in YEARS[1:]}}, fmt="0.000")
    M.line("div_paid", "Dividends paid", "Forecast", {y: f"={M.ref('dps', y)}*({M.ref('avg_dil', y)}-in_dil_securities)" for y in YEARS})

    M.section("Earnings")
    newrate = M.single("new_rate", "Cost of new debt (base + scenario shock)", "Assumption", "=in_new_debt_rate+in_rate_shock", "0.00%")
    other_row = M.r
    M.line("other", "Other (parent interest, preferred, corporate)", "Forecast", {2025: "=in_other_2025", **{y: "" for y in YEARS}})
    M.line("ni", "Adjusted net income to common", "Forecast",
           {2025: "=in_eps_2025*in_dil_2025", 2026: "=in_eps_2026*" + M.ref("avg_dil", 2026),
            **{y: f"={M.ref('util_ni', y)}-{M.ref('nci', y)}+{M.ref('other', y)}" for y in YEARS[1:]}}, bold=True)
    M.line("eps", "Adjusted EPS ($)", "Forecast", {2025: "=in_eps_2025", **{y: f"={M.ref('ni', y)}/{M.ref('avg_dil', y)}" for y in YEARS}}, fmt="0.00", bold=True)
    M.line("eps_g", "EPS growth", "Derived", {y: f"={M.ref('eps', y)}/{M.ref('eps', y - 1)}-1" for y in YEARS}, fmt="0.0%")
    M.line("payout", "Payout ratio (DPS / EPS)", "Derived", {y: f"={M.ref('dps', y)}/{M.ref('eps', y)}" for y in YEARS}, fmt="0.0%")

    M.section("Cash flow and funding")
    M.line("da", "Depreciation and amortization", "Forecast", {y: f"={M.ref('dep', y)}*in_da_other_ratio" for y in YEARS})
    M.line("cfo", "Operating cash flow (conversion x (NI + D&A))", "Forecast", {y: f"=in_cfo_conv*({M.ref('ni', y)}+{M.ref('da', y)})" for y in YEARS})
    M.line("recycling", "Brookfield investment and asset sales", "Reported schedule",
           {y: f"={ser('brookfield_cash', y)}+{ser('asset_sales', y)}" for y in YEARS})
    M.line("nnd", "Net new debt (funding gap)", "Forecast",
           {y: f"={M.ref('capex', y)}+{M.ref('div_paid', y)}-{M.ref('cfo', y)}-{M.ref('recycling', y)}-{M.ref('eq_cash', y)}" for y in YEARS}, bold=True)
    M.line("sources_uses", "Check: sources less uses (must be 0)", "Check",
           {y: f"={M.ref('cfo', y)}+{M.ref('recycling', y)}+{M.ref('eq_cash', y)}+{M.ref('nnd', y)}-{M.ref('capex', y)}-{M.ref('div_paid', y)}" for y in YEARS})
    # parent cost uses last year's net new debt (avoids a circular reference)
    for y in YEARS:
        f = (f"={M.ref('ni', 2026)}-{M.ref('util_ni', 2026)}+{M.ref('nci', 2026)}" if y == 2026 else
             f"={COL[y - 1]}{other_row}-{newrate.replace('$C$', '$C$')}*in_parent_share*{M.ref('nnd', y - 1)}*(1-in_tax_rate)")
        c = wm[f"{COL[y]}{other_row}"]
        c.value, c.number_format = f, "#,##0;(#,##0)"

    M.section("Debt schedule")
    M.line("mat", "Scheduled long term debt maturities", "Reported", {y: f"={ser('maturities', y)}" for y in YEARS})
    debt_row = M.r
    M.line("debt", "Total debt, year end", "Forecast", {2025: "=in_debt_2025", **{y: f"={COL[y - 1]}{debt_row}+{M.ref('nnd', y)}" for y in YEARS}}, bold=True)
    M.line("gross", "Gross debt issuance", "Forecast", {y: f"={M.ref('nnd', y)}+{M.ref('mat', y)}" for y in YEARS})
    cost_row = M.r
    M.line("cost", "Average cost of debt", "Forecast",
           {2025: "=in_interest_paid_2025/AVERAGE(in_debt_2024,in_debt_2025)",
            **{y: f"=({COL[y - 1]}{cost_row}*({COL[y - 1]}{debt_row}-{M.ref('mat', y)})+{newrate}*{M.ref('gross', y)})/{M.ref('debt', y)}" for y in YEARS}}, fmt="0.00%")
    M.line("interest", "Interest cost", "Forecast",
           {y: f"=AVERAGE({COL[y - 1]}{cost_row},{M.ref('cost', y)})*AVERAGE({COL[y - 1]}{debt_row},{M.ref('debt', y)})" for y in YEARS})

    M.section("Credit and balance sheet")
    M.line("ebitda", "EBITDA (FY2025 ratio x utility net income)", "Forecast", {y: f"=in_ebitda_ratio*{M.ref('util_ni', y)}" for y in YEARS})
    M.line("debt_ebitda", "Debt / EBITDA (x)", "Derived", {y: f"={M.ref('debt', y)}/{M.ref('ebitda', y)}" for y in YEARS}, fmt="0.00")
    M.line("cfo_debt", "Operating cash flow / debt", "Derived", {y: f"={M.ref('cfo', y)}/{M.ref('debt', y)}" for y in YEARS}, fmt="0.0%")
    book_row = M.r
    M.line("book", "Common equity (book), year end", "Forecast",
           {2025: "=in_equity_book_2025",
            2026: f"=in_book_q3+{M.ref('ni', 2026)}-in_adj_eps_9m26*in_dil_9m26-(in_dps_2026-3.215)*in_shares_end2026",
            **{y: f"={COL[y - 1]}{book_row}+{M.ref('ni', y)}-{M.ref('div_paid', y)}+{M.ref('eq_cash', y)}" for y in YEARS[1:]}})
    wm.freeze_panes = "C5"
    for name in M.rows:
        CELLMAP[f"model.{name}"] = {str(y): f"Model!{COL[y]}{M.rows[name]}" for y in ALL}

    def m(name, y):
        return f"Model!{COL[y]}{M.rows[name]}"

    # Valuation
    wv = wb.create_sheet("Valuation")
    title(wv, "Valuation", "Valuation date 31 Dec 2026. Fair value range = lowest to highest primary method; central value = weighted.")
    wv.column_dimensions["A"].width = 58
    for c_ in "BCDEF":
        wv.column_dimensions[c_].width = 13
    V, r = {}, 4

    def vline(key, label, formula, fmt="#,##0.00", bold=False, kind="Derived"):
        nonlocal r
        wv.cell(r, 1, label).font = BOLD if bold else Font()
        c = wv.cell(r, 2, formula)
        c.number_format = fmt
        if bold:
            c.font = BOLD
        wv.cell(r, 3, kind).font = ITAL
        V[key] = f"Valuation!$B${r}"
        CELLMAP[f"val.{key}"] = f"Valuation!B{r}"
        r += 1
        return f"$B${r - 1}"

    def vhead(text):
        nonlocal r
        r += 1
        wv.cell(r, 1, text).font = BOLD
        for j in range(1, 7):
            wv.cell(r, j).fill = SUB
        r += 1

    vhead("Cost of equity (CAPM plus company premium)")
    k = vline("coe", "Cost of equity", "=in_rf+in_beta*in_erp+in_coe_premium", "0.00%", True)
    vhead("1. Three stage dividend discount model")
    for j, h in enumerate(["Year", "DPS ($)", "Years from valuation date", "Discount factor", "PV ($)"], 1):
        c = wv.cell(r, j, h)
        c.font, c.fill = WHITE, HEAD
    r += 1
    ddm_first = r
    for i, y in enumerate(range(2027, 2036), start=1):
        wv.cell(r, 1, y)
        wv.cell(r, 2, f"={m('dps', y)}" if y <= 2030 else f"=B{r - 1}*(1+in_g2)").number_format = "0.000"
        wv.cell(r, 3, i)
        wv.cell(r, 4, f"=1/(1+{k})^C{r}").number_format = "0.0000"
        wv.cell(r, 5, f"=B{r}*D{r}").number_format = "0.00"
        r += 1
    ddm_last = r - 1
    tv = vline("ddm_tv", "Terminal value at 2035 ($)", f"=B{ddm_last}*(1+in_g_term)/({k}-in_g_term)")
    vline("ddm", "DDM value per share", f"=SUM(E{ddm_first}:E{ddm_last})+{tv}*D{ddm_last}", bold=True)
    vhead("2. Forward P/E")
    vline("eps27", "2027E adjusted EPS ($)", f"={m('eps', 2027)}")
    vline("pe_value", "P/E value per share (2027E EPS x multiple)", f"={V['eps27']}*in_pe_mult", bold=True)
    vhead("3. Sum of the parts (2027E)")
    vline("sotp_eui", "Electric utilities x electric P/E, per share", f"={m('eui_ni', 2027)}*in_eui_pe/{m('avg_dil', 2027)}")
    vline("sotp_gas", "Gas utilities x gas P/E, per share", f"={m('gas_ni', 2027)}*in_gas_pe/{m('avg_dil', 2027)}")
    vline("sotp_other", "Parent and other x group P/E, per share", f"={m('other', 2027)}*in_pe_mult/{m('avg_dil', 2027)}")
    vline("sotp", "Sum of the parts value per share", f"={V['sotp_eui']}+{V['sotp_gas']}+{V['sotp_other']}", bold=True)
    vhead("Fair value (primary methods)")
    vline("fair_value", "Weighted fair value per share", f"=(in_w_ddm*{V['ddm']}+in_w_pe*{V['pe_value']}+in_w_sotp*{V['sotp']})/(in_w_ddm+in_w_pe+in_w_sotp)", bold=True)
    vline("fv_low", "Range low (lowest primary method)", f"=MIN({V['ddm']},{V['pe_value']},{V['sotp']})", bold=True)
    vline("fv_high", "Range high (highest primary method)", f"=MAX({V['ddm']},{V['pe_value']},{V['sotp']})", bold=True)
    vline("upside", "Weighted fair value vs price", f"={V['fair_value']}/in_price-1", "0.0%", True)
    vhead("Cross check A: FCFE DCF")
    f_first = r
    for i, y in enumerate(YEARS[1:], start=1):
        wv.cell(r, 1, y)
        wv.cell(r, 2, f"={m('cfo', y)}-{m('capex', y)}+{m('recycling', y)}+{m('nnd', y)}").number_format = "#,##0;(#,##0)"
        wv.cell(r, 3, i)
        wv.cell(r, 4, f"=1/(1+{k})^C{r}").number_format = "0.0000"
        wv.cell(r, 5, f"=B{r}*D{r}").number_format = "#,##0;(#,##0)"
        r += 1
    f_last = r - 1
    fc31 = vline("fcfe31", "2031 FCFE = NI x (1 + g) x (1 - g / long run ROE) ($m)", f"={m('ni', 2030)}*(1+in_g_term)*(1-in_g_term/in_roe_long)", "#,##0")
    vline("dcf", "FCFE DCF value per share", f"=(SUM(E{f_first}:E{f_last})+{fc31}/({k}-in_g_term)*D{f_last})/{m('sh_end', 2026)}", bold=True)
    vhead("Cross check B: justified P/B")
    vline("roe_2027", "2027E return on average book equity", f"={m('ni', 2027)}/AVERAGE({m('book', 2026)},{m('book', 2027)})", "0.0%")
    vline("g_sustain", "Sustainable growth (ROE x retention)", f"={V['roe_2027']}*(1-{m('payout', 2027)})", "0.0%")
    vline("bvps_2026", "Book value per share, end 2026E ($)", f"={m('book', 2026)}/{m('sh_end', 2026)}")
    vline("pb_justified", "Justified P/B (x)", f"=IF({k}>{V['g_sustain']},({V['roe_2027']}-{V['g_sustain']})/({k}-{V['g_sustain']}),NA())", "0.00")
    vline("pb_value", "Justified P/B value per share", f"={V['pb_justified']}*{V['bvps_2026']}", bold=True)
    vhead("Cross check C: market multiples and a private market data point")
    vline("mcap", "Market value of equity ($m)", f"=in_price*{m('sh_end', 2026)}", "#,##0")
    vline("ev", "EV: equity + debt + NCI + preferred - cash, Q3 2026 ($m)", f"={V['mcap']}+in_debt_q3+in_nci_q3+in_pref_q3-in_cash_q3", "#,##0")
    vline("ev_ebitda_2027", "EV / 2027E EBITDA (x)", f"={V['ev']}/{m('ebitda', 2027)}", "0.0")
    vline("pe_2026", "P/E on 2026 guidance (x)", f"=in_price/{m('eps', 2026)}", "0.0")
    vline("pe_2027", "P/E on 2027E (x)", f"=in_price/{m('eps', 2027)}", "0.0")
    vline("div_yield", "Forward dividend yield (2027 DPS)", f"={m('dps', 2027)}/in_price", "0.00%")
    vline("brookfield_def_value", "Brookfield price implies Duke Energy Florida equity of ($m)", "=in_brookfield_total/in_nci_final", "#,##0", kind="Reported terms")
    vline("brookfield_def_pe_2025", "That is a P/E on Florida's FY2025 net income of (x)", f"={V['brookfield_def_value']}/in_def_ni_2025", "0.0")

    # Sensitivity
    wsn = wb.create_sheet("Sensitivity")
    title(wsn, "Sensitivity grids (live formulas)")
    wsn.column_dimensions["A"].width = 30
    ks, gs = [0.070, 0.075, 0.080, 0.085, 0.090], [0.030, 0.035, 0.040, 0.045, 0.050]
    wsn["A4"] = "DDM value ($/share): cost of equity (rows) x long run growth (columns)"
    wsn["A4"].font = BOLD
    for j, g in enumerate(gs):
        c = wsn.cell(5, 2 + j, g)
        c.number_format, c.font, c.fill = "0.0%", WHITE, HEAD
    dps_rng, yrs_rng = f"Valuation!$B${ddm_first}:$B${ddm_last}", f"Valuation!$C${ddm_first}:$C${ddm_last}"
    for i, kk in enumerate(ks):
        c = wsn.cell(6 + i, 1, kk)
        c.number_format, c.font = "0.0%", BOLD
        for j in range(len(gs)):
            col = get_column_letter(2 + j)
            wsn.cell(6 + i, 2 + j, f"=SUMPRODUCT({dps_rng}/(1+$A{6 + i})^{yrs_rng})+Valuation!$B${ddm_last}*(1+{col}$5)/($A{6 + i}-{col}$5)/(1+$A{6 + i})^9").number_format = "0.00"
    CELLMAP["sens.ddm"] = {"rows": [6, 10], "cols": [2, 6], "k": ks, "g": gs}
    mults, epsf = [15, 16, 17, 18, 19, 20, 21], [0.90, 0.95, 1.00, 1.05, 1.10]
    wsn["A13"] = "P/E value ($/share): 2027E EPS vs model (rows) x P/E multiple (columns)"
    wsn["A13"].font = BOLD
    for j, mu in enumerate(mults):
        c = wsn.cell(14, 2 + j, mu)
        c.font, c.fill = WHITE, HEAD
    for i, f_ in enumerate(epsf):
        c = wsn.cell(15 + i, 1, f_)
        c.number_format, c.font = "0%", BOLD
        for j in range(len(mults)):
            wsn.cell(15 + i, 2 + j, f"={V['eps27']}*$A{15 + i}*{get_column_letter(2 + j)}$14").number_format = "0.00"
    CELLMAP["sens.pe"] = {"rows": [15, 19], "cols": [2, 8], "f": epsf, "m": mults}

    # Scenarios
    wsc = wb.create_sheet("Scenarios")
    title(wsc, "Bear, base and bull results (values written by model.py)")
    head(wsc, 4, ["Output", "Bear", "Base", "Bull", "Live", "Unit"], [46, 12, 12, 12, 12, 10])
    R = model.results()
    outs = [("EPS 2027", lambda o: o["eps"][2027], V["eps27"], "$"),
            ("EPS 2030", lambda o: o["eps"][2030], m("eps", 2030), "$"),
            ("EPS CAGR 2025 to 2030", lambda o: (o["eps"][2030] / 6.31) ** 0.2 - 1, f"=({m('eps', 2030)}/in_eps_2025)^0.2-1", "%"),
            ("Debt / EBITDA 2030", lambda o: o["debt_to_ebitda"][2030], m("debt_ebitda", 2030), "x"),
            ("Cost of equity", lambda o: o["coe"], V["coe"], "%"),
            ("DDM", lambda o: o["ddm"], V["ddm"], "$"),
            ("P/E value", lambda o: o["pe_value"], V["pe_value"], "$"),
            ("Sum of the parts", lambda o: o["sotp"], V["sotp"], "$"),
            ("Weighted fair value", lambda o: o["fair_value"], V["fair_value"], "$"),
            ("Range low", lambda o: o["fv_low"], V["fv_low"], "$"),
            ("Range high", lambda o: o["fv_high"], V["fv_high"], "$"),
            ("FCFE DCF (cross check)", lambda o: o["dcf"], V["dcf"], "$"),
            ("Justified P/B value (cross check)", lambda o: o["pb_value"], V["pb_value"], "$"),
            ("DDM cost of equity implied by today's price", lambda o: o["implied_coe"], None, "%")]
    live_rows = []
    for i, (lab, fn, live, unit) in enumerate(outs):
        rr = 5 + i
        wsc.cell(rr, 1, lab)
        for j, s in enumerate(model.SCEN):
            c = wsc.cell(rr, 2 + j, round(fn(R[s]), 6))
            c.font, c.number_format = BLUE, ("0.0%" if unit == "%" else "0.00")
        if live:
            live_rows.append(rr)
            c = wsc.cell(rr, 5, live if live.startswith("=") else f"={live}")
            c.number_format = "0.0%" if unit == "%" else "0.00"
        wsc.cell(rr, 6, unit)

    # Peers (same table as the NextEra workbook)
    wp = wb.create_sheet("Peers")
    title(wp, "Peer multiples on company guidance (18 Dec 2026 prices)", "No consensus feed is used; 2027 basis is labelled per company.")
    head(wp, 4, ["Ticker", "Group", "Price", "2026 EPS", "2026 basis", "P/E 2026", "2027 EPS", "2027 basis", "P/E 2027", "LT EPS growth", "Source"],
         [8, 26, 9, 9, 44, 9, 9, 44, 9, 12, 40])
    shared = os.path.join(HERE, "..", "shared", "data")
    prices = {x["ticker"]: float(x["value"]) for x in csv.DictReader(open(os.path.join(shared, "market_inputs.csv"))) if x["item"] == "share_price_close"}
    peers = list(csv.DictReader(open(os.path.join(shared, "peer_guidance.csv"))))
    rr = 5
    for p in peers:
        if p["ticker"] == "DUK":
            p = dict(p, eps_2026="6.80", eps_2026_basis="Guidance (top of $6.70 to $6.80; near the top end)")
        wp.cell(rr, 1, p["ticker"]); wp.cell(rr, 2, p["group"]); wp.cell(rr, 3, prices[p["ticker"]]).font = BLUE
        wp.cell(rr, 4, float(p["eps_2026"])).font = BLUE
        wp.cell(rr, 5, p["eps_2026_basis"]); wp.cell(rr, 6, f"=C{rr}/D{rr}").number_format = "0.0"
        if p["eps_2027"]:
            wp.cell(rr, 7, float(p["eps_2027"])).font = BLUE
            wp.cell(rr, 9, f"=C{rr}/G{rr}").number_format = "0.0"
        wp.cell(rr, 8, p["eps_2027_basis"])
        if p["lt_growth"]:
            wp.cell(rr, 10, float(p["lt_growth"])).number_format = "0%"
        wp.cell(rr, 11, f"{p['source']} ({p['accession']})")
        rr += 1

    # Checks
    wc = wb.create_sheet("Checks")
    title(wc, "Model checks (all must be TRUE)")
    head(wc, 3, ["Check", "Result"], [90, 12])
    mr = M.rows
    checks = [
        ("Sources equal uses every year", f"=SUMPRODUCT(ABS(Model!D{mr['sources_uses']}:H{mr['sources_uses']}))<0.001"),
        ("Debt rolls forward", f"=ABS(Model!H{mr['debt']}-Model!C{mr['debt']}-SUM(Model!D{mr['nnd']}:H{mr['nnd']}))<0.001"),
        ("2026 EPS equals guidance ($6.80)", f"=ABS(Model!D{mr['eps']}-in_eps_2026)<0.00001"),
        ("2026 parts add up to net income", f"=ABS(Model!D{mr['util_ni']}-Model!D{mr['nci']}+Model!D{mr['other']}-Model!D{mr['ni']})<0.001"),
        ("Electric + gas = utility income less Brookfield share", f"=ABS(SUM(Model!D{mr['eui_ni']}:H{mr['eui_ni']})+SUM(Model!D{mr['gas_ni']}:H{mr['gas_ni']})-SUM(Model!D{mr['util_ni']}:H{mr['util_ni']})+SUM(Model!D{mr['nci']}:H{mr['nci']}))<0.001"),
        ("Brookfield cash adds to $6bn including the $2.8bn first closing", f"=ABS(SUM(Series!D{SR['brookfield_cash']}:H{SR['brookfield_cash']})-in_brookfield_total)<0.001"),
        ("Capex plan adds to $103bn in the base case", f"=ABS(SUM(Series!D{SR['capex_plan']}:H{SR['capex_plan']})-103000)<0.001"),
        ("Cost of equity above long run growth", f"={V['coe']}>in_g_term"),
        ("Valuation weights sum to 100%", "=ABS(in_w_ddm+in_w_pe+in_w_sotp-1)<0.00001"),
        ("Fair value inside the range", f"=AND({V['fair_value']}>={V['fv_low']},{V['fair_value']}<={V['fv_high']})"),
        ("Book equity rolls 2026 to 2030", f"=ABS(Model!H{mr['book']}-Model!D{mr['book']}-SUM(Model!E{mr['ni']}:H{mr['ni']})+SUM(Model!E{mr['div_paid']}:H{mr['div_paid']})-SUM(Model!E{mr['eq_cash']}:H{mr['eq_cash']}))<0.001"),
        ("Live scenario column matches the chosen scenario",
         "=AND(" + ",".join(f"ABS(Scenarios!E{x}-CHOOSE(scenario,Scenarios!B{x},Scenarios!C{x},Scenarios!D{x}))<0.001" for x in live_rows) + ")"),
    ]
    for i, (lab, f) in enumerate(checks):
        wc.cell(4 + i, 1, lab); wc.cell(4 + i, 2, f)
    n = len(checks)
    wc.cell(5 + n, 1, "All checks pass").font = BOLD
    wc.cell(5 + n, 2, f"=AND(B4:B{3 + n})").font = BOLD
    CELLMAP["checks.all"] = f"Checks!B{5 + n}"

    wso = wb.create_sheet("Sources")
    title(wso, "References (APA 7th edition)")
    wso.column_dimensions["A"].width = 160
    refs = [
        "Damodaran, A. (2026). Betas by sector (US) [Data set]. NYU Stern School of Business. https://pages.stern.nyu.edu/~adamodar/New_Home_Page/datafile/Betas.html",
        "Damodaran, A. (2026). Implied equity risk premium, December 1, 2026 [Data set]. NYU Stern School of Business. https://pages.stern.nyu.edu/~adamodar/New_Home_Page/home.htm",
        "Duke Energy Corporation. (2026a). Annual report on Form 10-K for the fiscal year ended December 31, 2025 (accession 0001326160-26-000014). U.S. Securities and Exchange Commission. https://www.sec.gov/",
        "Duke Energy Corporation. (2026b). Quarterly report on Form 10-Q for the quarter ended September 30, 2026 (accession 0001326160-26-000051). U.S. Securities and Exchange Commission. https://www.sec.gov/",
        "Duke Energy Corporation. (2026c). Duke Energy reports third-quarter 2026 financial results (Form 8-K, Exhibit 99, accession 0001326160-26-000048). U.S. Securities and Exchange Commission. https://www.sec.gov/",
        "Duke Energy Corporation. (2026d). Duke Energy reports fourth-quarter and full-year 2025 financial results (Form 8-K, Exhibit 99, accession 0001326160-26-000007). U.S. Securities and Exchange Commission. https://www.sec.gov/",
        "U.S. Department of the Treasury. (2026). Daily Treasury par yield curve rates, December 18, 2026 [Data set]. https://home.treasury.gov/",
        "Peer earnings releases (Form 8-K, Exhibit 99.1), Q3 2026: see the Peers sheet for accession numbers.",
        "Share prices: StockAnalysis. (2026). Historical stock prices, close of December 18, 2026. https://stockanalysis.com/",
    ]
    for i, t in enumerate(refs, 3):
        wso.cell(i, 1, t).alignment = Alignment(wrap_text=True)

    out = os.path.join(HERE, "duke_model.xlsx")
    wb.save(out)
    json.dump(CELLMAP, open(os.path.join(HERE, "data", "cellmap.json"), "w"), indent=1)
    print("wrote", out)


if __name__ == "__main__":
    build()
