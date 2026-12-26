"""Write nextera_model.xlsx: the integrated NextEra Energy model with live formulas.

Every forecast and valuation cell is an Excel formula that runs off the Inputs sheet, where the
scenario selector (1 bear, 2 base, 3 bull) picks the live column. model.py holds the same logic in
Python; checks.py recalculates this workbook with LibreOffice and compares the two cell by cell.
The cell addresses that checks.py reads are saved to data/cellmap.json.

    python3 build_model.py
"""
import csv, json, os, sys
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.utils import get_column_letter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import model  # noqa: E402

YEARS = model.YEARS
ALL = [2025] + YEARS
COL = {y: get_column_letter(3 + i) for i, y in enumerate(ALL)}  # 2025 -> C ... 2030 -> H
NAVY, GOLD = "101B2B", "C5A46D"
HEAD = PatternFill("solid", fgColor=NAVY)
SUB = PatternFill("solid", fgColor="E8E4DA")
WHITE = Font(color="FFFFFF", bold=True)
BOLD = Font(bold=True)
BLUE = Font(color="1F4E9E")
GREEN = Font(color="1E6B3A")
ITAL = Font(italic=True, color="555555")
CELLMAP = {}


def head(ws, r, vals, widths=None):
    for i, v in enumerate(vals, 1):
        c = ws.cell(r, i, v)
        c.font, c.fill = WHITE, HEAD
    if widths:
        for i, w in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(i)].width = w


def title(ws, text, note=None):
    ws["A1"] = text
    ws["A1"].font = Font(bold=True, size=14, color=NAVY)
    if note:
        ws["A2"] = note
        ws["A2"].font = ITAL


class Sheet:
    """Row registry so formulas can refer to lines by name."""

    def __init__(self, ws, start):
        self.ws, self.r, self.rows = ws, start, {}

    def section(self, text):
        self.r += 1
        c = self.ws.cell(self.r, 1, text)
        c.font, c.fill = BOLD, SUB
        for j in range(2, 9):
            self.ws.cell(self.r, j).fill = SUB
        self.r += 1

    def line(self, name, label, kind, cells, fmt="#,##0;(#,##0)", bold=False):
        """cells: {year: formula or value}. kind goes in column B (Reported, Guidance, Assumption...)."""
        ws, r = self.ws, self.r
        ws.cell(r, 1, label).font = BOLD if bold else Font()
        ws.cell(r, 2, kind).font = ITAL
        for y, f in cells.items():
            c = ws.cell(r, ord(COL[y]) - 64, f)
            c.number_format = fmt
            if not (isinstance(f, str) and f.startswith("=")):
                c.font = BLUE
            elif "Inputs!" in f or "Series!" in f:
                c.font = GREEN
            if bold:
                c.font = Font(bold=True)
        self.rows[name] = r
        self.r += 1
        return r

    def single(self, name, label, kind, formula, fmt="#,##0.000"):
        ws, r = self.ws, self.r
        ws.cell(r, 1, label)
        ws.cell(r, 2, kind).font = ITAL
        c = ws.cell(r, 3, formula)
        c.number_format = fmt
        self.rows[name] = r
        self.r += 1
        return f"$C${r}"

    def ref(self, name, y, absolute=False):
        c = COL[y]
        return f"${c}${self.rows[name]}" if absolute else f"{c}{self.rows[name]}"


def load_csv(name):
    return list(csv.DictReader(open(os.path.join(HERE, "data", name))))


def build():
    inputs = load_csv("inputs.csv")
    series = load_csv("series.csv")
    wb = Workbook()

    # ------------------------------------------------------------------ README
    ws = wb.active
    ws.title = "README"
    notes = [
        ("NextEra Energy (NEE): integrated forecast and valuation model", True),
        ("Research cutoff 19 Dec 2026. Prices are the 18 Dec 2026 close. Stage 3 of the NEE vs DUK research platform.", False),
        ("FY2026 is NOT a reported year: it is set from management guidance ($4.02 adjusted EPS, top of the range).", False),
        ("Scenario selector: Inputs!G2 (1 = bear, 2 = base, 3 = bull). Every sheet recalculates from it.", False),
        ("Labels on every input: Reported (filing), Reported (non-GAAP), Guidance, Management forecast (merger proxy), Market, Assumption.", False),
        ("No consensus estimates are used: the research has no licensed consensus feed. Peer multiples use company guidance.", False),
        ("Colours: blue = typed number, green = formula reading an input, black = formula.", False),
        ("Units: $ millions and millions of shares unless stated; per share in dollars.", False),
        ("", False),
        ("Sheets", True),
        ("Inputs: every assumption with bear, base and bull values, label and source.", False),
        ("Series: year by year inputs (management forecast from the Dominion merger proxy, FPL capital plan, debt maturities).", False),
        ("Model: FPL (rate base x equity x ROE), NEER (management forecast x delivery), corporate, shares, dividends, cash flow, debt, credit.", False),
        ("Valuation: three stage DDM, forward P/E, sum of the parts (primary); FCFE DCF, justified P/B, EV/EBITDA (cross checks).", False),
        ("Dominion: pro forma EPS and accretion, value effect, probability weighted view, pro forma leverage. Kept separate from standalone.", False),
        ("Sensitivity: live grids for DDM (cost of equity x long run growth), P/E (multiple x EPS) and the deal (probability x Dominion P/E).", False),
        ("Scenarios: bear, base and bull outputs from model.py, next to the live column.", False),
        ("Peers: P/E on 2026 and 2027 guidance for regulated and generation peers.", False),
        ("Checks: formula checks that must all be TRUE. checks.py also compares every key cell with the Python engine.", False),
        ("Sources: APA 7th edition references.", False),
        ("", False),
        ("Neutral research: the model gives a fair value range, not a rating or a price target.", False),
    ]
    for i, (t, b) in enumerate(notes, 1):
        ws.cell(i, 1, t).font = Font(bold=b, size=13 if i == 1 else 11, color=NAVY if b else None)
    ws.column_dimensions["A"].width = 130

    # ------------------------------------------------------------------ Inputs
    wi = wb.create_sheet("Inputs")
    title(wi, "Inputs", "Pick the scenario in G2. Column G is the live value every formula uses.")
    wi["F2"] = "Scenario (1 bear, 2 base, 3 bull):"
    wi["F2"].font = BOLD
    wi["G2"] = 2
    wi["G2"].font = Font(bold=True, color="1F4E9E", size=12)
    wi["G2"].fill = PatternFill("solid", fgColor="FFF2CC")
    wb.defined_names["scenario"] = DefinedName("scenario", attr_text="Inputs!$G$2")
    head(wi, 4, ["Key", "Description", "Unit", "Bear", "Base", "Bull", "Live", "Label", "Source"],
         [18, 62, 7, 10, 10, 10, 11, 22, 90])
    r = 5
    for row in inputs:
        wi.cell(r, 1, row["key"])
        wi.cell(r, 2, row["description"])
        wi.cell(r, 3, row["unit"])
        for j, s in enumerate(model.SCEN):
            c = wi.cell(r, 4 + j, float(row[s]))
            c.font = BLUE
        live = wi.cell(r, 7, f"=CHOOSE(scenario,D{r},E{r},F{r})")
        live.font = BOLD
        fmt = "0.00%" if row["unit"] == "%" else ("#,##0.0000" if row["unit"] in ("sh", "x", "$") else "#,##0.###")
        for j in range(4, 8):
            wi.cell(r, j).number_format = fmt
        wi.cell(r, 8, row["label"])
        wi.cell(r, 9, row["source"])
        wb.defined_names[f"in_{row['key']}"] = DefinedName(f"in_{row['key']}", attr_text=f"Inputs!$G${r}")
        r += 1
    wi.freeze_panes = "A5"

    # ------------------------------------------------------------------ Series
    wsr = wb.create_sheet("Series")
    title(wsr, "Year by year inputs", "Management forecast = NEE or Dominion management projections disclosed in the merger proxy (DEFM14A). Not guidance.")
    head(wsr, 4, ["Key", "Description", "", "2026", "2027", "2028", "2029", "2030", "Label", "Source"],
         [18, 48, 4, 11, 11, 11, 11, 11, 24, 70])
    SR = {}
    r = 5
    for row in series:
        wsr.cell(r, 1, row["key"])
        wsr.cell(r, 2, row["description"])
        for y in YEARS:
            v = row[str(y)]
            if v != "":
                c = wsr.cell(r, ord(COL[y]) - 64, float(v))
                c.font = BLUE
                c.number_format = "#,##0.00" if "eps" in row["key"] else "#,##0;(#,##0)"
        wsr.cell(r, 9, row["label"])
        wsr.cell(r, 10, row["source"])
        SR[row["key"]] = r
        r += 1

    def ser(key, y):
        return f"Series!{COL[y]}{SR[key]}"

    # ------------------------------------------------------------------ Model
    wm = wb.create_sheet("Model")
    title(wm, "NextEra Energy: five year model (standalone, no Dominion)", "2025 = reported. 2026 = guidance year. 2027 to 2030 = forecast. $ millions.")
    head(wm, 4, ["Line", "Type", "2025A", "2026G", "2027E", "2028E", "2029E", "2030E"], [52, 20, 11, 11, 11, 11, 11, 11])
    M = Sheet(wm, 4)

    M.section("Florida Power & Light (regulated)")
    plan_cells = ",".join(ser("fpl_capex_plan", y) for y in YEARS[1:])
    uplift = M.single("uplift", "FPL capex plan uplift 2027 to 2030 (10-Q update vs 10-K plan)", "Derived",
                      f"=(in_fpl_plan_rem_q3-({ser('fpl_capex_plan', 2026)}-in_fpl_capex_9m26))/SUM({plan_cells})")
    M.line("fpl_plan", "FPL capex plan (10-K 2025)", "Guidance", {y: f"={ser('fpl_capex_plan', y)}" for y in YEARS})
    M.line("fpl_capex", "FPL capital expenditure", "Forecast",
           {2025: "=in_fpl_seg_capex_2025", **{y: (f"={M.ref('fpl_plan', y)}" if y == 2026 else
                                                f"={M.ref('fpl_plan', y)}*{uplift}*in_fpl_capex_real") for y in YEARS}})
    M.line("fpl_dep", "FPL depreciation (rate x opening net PP&E)", "Forecast",
           {2025: "=in_fpl_da_2025", **{y: f"=in_fpl_dep_rate*{M.ref('fpl_ppe', y - 1) if 'fpl_ppe' in M.rows else 'X'}" for y in YEARS}})
    ppe_row = M.r
    M.rows["fpl_ppe"] = ppe_row
    # fix the depreciation formulas now that the PP&E row is known
    for y in YEARS:
        wm[f"{COL[y]}{M.rows['fpl_dep']}"] = f"=in_fpl_dep_rate*{COL[y - 1]}{ppe_row}"
    M.line("fpl_ppe", "FPL net PP&E (rate base proxy)", "Forecast",
           {2025: "=in_fpl_ppe_2025", **{y: f"={COL[y - 1]}{ppe_row}+{M.ref('fpl_capex', y)}-{M.ref('fpl_dep', y)}" for y in YEARS}})
    M.line("fpl_eq", "FPL common equity (equity share x net PP&E)", "Forecast",
           {2025: "=in_fpl_eq_2025", **{y: f"=in_fpl_eq_share*{M.ref('fpl_ppe', y)}" for y in YEARS}})
    M.line("fpl_ni", "FPL net income", "Forecast",
           {2025: "=in_fpl_ni_2025", **{y: (f"={ser('mgmt_fpl_ni', y)}" if y == 2026 else
                                          f"=in_fpl_roe*AVERAGE({M.ref('fpl_eq', y - 1)},{M.ref('fpl_eq', y)})") for y in YEARS}}, bold=True)
    M.line("fpl_roe_impl", "FPL return on average equity", "Derived",
           {y: f"={M.ref('fpl_ni', y)}/AVERAGE({M.ref('fpl_eq', y - 1)},{M.ref('fpl_eq', y)})" for y in YEARS}, fmt="0.0%")
    ratio = M.single("ebitda_ratio", "FPL EBITDA to net income (FY2025)", "Derived", "=(in_fpl_oi_2025+in_fpl_da_2025)/in_fpl_ni_2025")
    M.line("fpl_ebitda", "FPL EBITDA (FY2025 ratio x net income)", "Forecast", {y: f"={ratio}*{M.ref('fpl_ni', y)}" for y in YEARS})
    M.line("fpl_mgmt", "Memo: FPL net income, management forecast", "Mgmt forecast", {y: f"={ser('mgmt_fpl_ni', y)}" for y in YEARS})

    M.section("NextEra Energy Resources (NEER)")
    M.line("neer_real", "Delivery vs management forecast", "Assumption",
           {y: ("=1" if y == 2026 else ("=1-(1-in_neer_real)*in_neer_ramp" if y == 2027 else "=in_neer_real")) for y in YEARS}, fmt="0.0%")
    M.line("neer_ni", "NEER adjusted net income", "Forecast",
           {y: f"={ser('mgmt_neer_ni', y)}*{M.ref('neer_real', y)}" for y in YEARS}, bold=True)
    M.line("neer_ebitda", "NEER adjusted EBITDA (includes tax credits)", "Forecast",
           {y: f"={ser('mgmt_neer_ebitda', y)}*{M.ref('neer_real', y)}" for y in YEARS})
    M.line("nee_capex_der", "NEE total capex (pro forma less Dominion, proxy)", "Derived",
           {2025: "=in_nee_capex_2025", **{y: f"={ser('pf_capex', y)}-{ser('d_capex', y)}" for y in YEARS}})
    M.line("fpl_capex_base", "FPL capex in that total (plan x uplift)", "Derived",
           {y: (f"={M.ref('fpl_plan', y)}" if y == 2026 else f"={M.ref('fpl_plan', y)}*{uplift}") for y in YEARS})
    M.line("neer_capex", "NEER and other capital expenditure", "Forecast",
           {2025: "=in_nee_capex_2025-in_fpl_seg_capex_2025",
            **{y: f"={M.ref('nee_capex_der', y)}-{M.ref('fpl_capex_base', y)}" for y in YEARS}})
    M.line("neer_dep", "NEER and other D&A (prior + prior capex / life)", "Forecast",
           {2025: "=in_nee_da_2025-in_fpl_da_2025",
            **{y: f"={M.ref('neer_dep', y - 1) if False else COL[y - 1]}{M.r}+{M.ref('neer_capex', y - 1)}/in_neer_life" for y in YEARS}})

    M.section("Shares and dividends")
    u = {}
    for k in ("u1", "u2", "u3"):
        u[k] = M.single(k, f"Shares from equity units {k[-1]} at today's price (m)", "Derived",
                        f"=in_{k}_notional/50*IF(in_price<=in_{k}_ref,in_{k}_max,IF(in_price>=in_{k}_cap,in_{k}_min,50/in_price))")
    M.line("units_sh", "Equity unit settlements (shares)", "Reported terms",
           {y: ({2027: f"={u['u1']}+{u['u2']}", 2029: f"={u['u3']}"}.get(y, "=0")) for y in YEARS}, fmt="#,##0.0")
    M.line("units_cash", "Equity unit settlements (cash)", "Reported terms",
           {y: ({2027: "=in_u1_notional+in_u2_notional", 2029: "=in_u3_notional"}.get(y, "=0")) for y in YEARS})
    M.line("other_eq", "Other new common equity", "Assumption", {y: ("=0" if y == 2026 else "=in_other_equity") for y in YEARS})
    M.line("eq_cash", "Total new equity (cash)", "Forecast", {y: f"={M.ref('units_cash', y)}+{M.ref('other_eq', y)}" for y in YEARS})
    sh_row = M.r
    M.line("sh_end", "Shares outstanding, year end (m)", "Forecast",
           {2025: "=in_shares_end2025", 2026: "=in_shares_end2026",
            **{y: f"={COL[y - 1]}{sh_row}+{M.ref('units_sh', y)}+{M.ref('other_eq', y)}/in_price" for y in YEARS[1:]}}, fmt="#,##0.0")
    M.line("avg_dil", "Average diluted shares (m)", "Forecast",
           {2025: "=in_dil_2025", **{y: f"=AVERAGE({M.ref('sh_end', y - 1)},{M.ref('sh_end', y)})+in_dil_securities" for y in YEARS}}, fmt="#,##0.0")
    dps_row = M.r
    M.line("dps", "Dividend per share ($)", "Guidance / Assumption",
           {2026: "=4*in_dps_q_2026", **{y: f"={COL[y - 1]}{dps_row}*(1+{'in_dps_g_2728' if y <= 2028 else 'in_dps_g_2930'})" for y in YEARS[1:]}}, fmt="0.000")
    M.line("div_paid", "Dividends paid", "Forecast", {y: f"={M.ref('dps', y)}*({M.ref('avg_dil', y)}-in_dil_securities)" for y in YEARS})

    M.section("Earnings")
    M.line("mgmt_corp", "Corporate and other, management forecast (residual)", "Mgmt forecast",
           {y: f"={ser('mgmt_ni', y)}-{ser('mgmt_fpl_ni', y)}-{ser('mgmt_neer_ni', y)}" for y in YEARS})
    newrate = M.single("new_rate", "Cost of new debt (base + scenario shock)", "Assumption", "=in_new_debt_rate+in_rate_shock", fmt="0.00%")
    corp_row, ni_row, cum_row = M.r, M.r + 1, None
    # cumulative issuance row is defined in the debt section; reserve its row number now
    M.line("corp", "Corporate and other (incl. rate shock on non-FPL debt)", "Forecast", {y: "" for y in YEARS})
    M.line("ni", "Adjusted net income to NEE", "Forecast", {2025: "=in_eps_2025*in_dil_2025", 2026: "=in_eps_2026*" + M.ref("avg_dil", 2026),
                                                           **{y: f"={M.ref('fpl_ni', y)}+{M.ref('neer_ni', y)}+{M.ref('corp', y)}" for y in YEARS[1:]}}, bold=True)
    M.line("eps", "Adjusted EPS ($)", "Forecast", {2025: "=in_eps_2025", **{y: f"={M.ref('ni', y)}/{M.ref('avg_dil', y)}" for y in YEARS}}, fmt="0.00", bold=True)
    M.line("eps_g", "EPS growth", "Derived", {y: f"={M.ref('eps', y)}/{M.ref('eps', y - 1)}-1" for y in YEARS}, fmt="0.0%")
    M.line("payout", "Payout ratio (DPS / EPS)", "Derived", {y: f"={M.ref('dps', y)}/{M.ref('eps', y)}" for y in YEARS}, fmt="0.0%")
    M.line("mgmt_ni", "Memo: adjusted net income, management forecast", "Mgmt forecast", {y: f"={ser('mgmt_ni', y)}" for y in YEARS})
    M.line("ni_vs_mgmt", "Model vs management forecast", "Derived", {y: f"={M.ref('ni', y)}/{M.ref('mgmt_ni', y)}-1" for y in YEARS}, fmt="0.0%")

    M.section("Cash flow and funding")
    M.line("da", "Depreciation and amortization", "Forecast", {2025: "=in_nee_da_2025", **{y: f"={M.ref('fpl_dep', y)}+{M.ref('neer_dep', y)}" for y in YEARS}})
    M.line("cfo", "Operating cash flow (conversion x (NI + D&A))", "Forecast", {y: f"=in_cfo_conv*({M.ref('ni', y)}+{M.ref('da', y)})" for y in YEARS})
    M.line("capex", "Capital expenditure", "Forecast", {2025: "=in_nee_capex_2025", **{y: f"={M.ref('fpl_capex', y)}+{M.ref('neer_capex', y)}" for y in YEARS}})
    M.line("recycling", "Capital recycling", "Assumption", {y: "=in_recycling" for y in YEARS})
    M.line("nnd", "Net new debt (funding gap)", "Forecast",
           {y: f"={M.ref('capex', y)}+{M.ref('div_paid', y)}-{M.ref('cfo', y)}-{M.ref('recycling', y)}-{M.ref('eq_cash', y)}" for y in YEARS}, bold=True)
    M.line("sources_uses", "Check: sources less uses (must be 0)", "Check",
           {y: f"={M.ref('cfo', y)}+{M.ref('recycling', y)}+{M.ref('eq_cash', y)}+{M.ref('nnd', y)}-{M.ref('capex', y)}-{M.ref('div_paid', y)}" for y in YEARS})

    M.section("Debt schedule")
    M.line("mat", "Scheduled long term debt maturities", "Reported", {y: f"={ser('maturities', y)}" for y in YEARS})
    debt_row = M.r
    M.line("debt", "Total debt, year end", "Forecast", {2025: "=in_debt_2025", **{y: f"={COL[y - 1]}{debt_row}+{M.ref('nnd', y)}" for y in YEARS}}, bold=True)
    M.line("gross", "Gross debt issuance (net new + refinancing)", "Forecast", {y: f"={M.ref('nnd', y)}+{M.ref('mat', y)}" for y in YEARS})
    cum_row = M.r
    M.line("cum_gross", "Cumulative gross issuance from 2026", "Forecast", {2025: "=0", **{y: f"={COL[y - 1]}{cum_row}+{M.ref('gross', y)}" for y in YEARS}})
    cost_row = M.r
    M.line("cost", "Average cost of debt", "Forecast",
           {2025: "=in_interest_paid_2025/AVERAGE(in_debt_2024,in_debt_2025)",
            **{y: f"=({COL[y - 1]}{cost_row}*({COL[y - 1]}{debt_row}-{M.ref('mat', y)})+{newrate}*{M.ref('gross', y)})/{M.ref('debt', y)}" for y in YEARS}}, fmt="0.00%")
    M.line("interest", "Interest cost", "Forecast",
           {y: f"=AVERAGE({COL[y - 1]}{cost_row},{M.ref('cost', y)})*AVERAGE({COL[y - 1]}{debt_row},{M.ref('debt', y)})" for y in YEARS})
    # now fill corporate formulas (needs cumulative issuance)
    for y in YEARS:
        f = (f"={M.ref('ni', 2026)}-{M.ref('fpl_ni', 2026)}-{M.ref('neer_ni', 2026)}" if y == 2026 else
             f"={M.ref('mgmt_corp', y)}-in_rate_shock*in_nonfpl_share*{COL[y - 1]}{cum_row}*(1-in_tax_rate)")
        c = wm[f"{COL[y]}{corp_row}"]
        c.value = f
        c.number_format = "#,##0;(#,##0)"

    M.section("Credit and balance sheet")
    M.line("ebitda", "EBITDA (FPL + NEER adjusted)", "Forecast", {y: f"={M.ref('fpl_ebitda', y)}+{M.ref('neer_ebitda', y)}" for y in YEARS})
    M.line("debt_ebitda", "Debt / EBITDA (x)", "Derived", {y: f"={M.ref('debt', y)}/{M.ref('ebitda', y)}" for y in YEARS}, fmt="0.00")
    M.line("cfo_debt", "Operating cash flow / debt", "Derived", {y: f"={M.ref('cfo', y)}/{M.ref('debt', y)}" for y in YEARS}, fmt="0.0%")
    M.line("int_cover", "(OCF + interest) / interest (x)", "Derived", {y: f"=({M.ref('cfo', y)}+{M.ref('interest', y)})/{M.ref('interest', y)}" for y in YEARS}, fmt="0.0")
    book_row = M.r
    M.line("book", "Common equity (book), year end", "Forecast",
           {2025: "=in_equity_book_2025", 2026: f"=in_book_q3+{M.ref('ni', 2026)}-in_adj_eps_9m26*in_dil_9m26-in_dps_q_2026*in_shares_end2026",
            **{y: f"={COL[y - 1]}{book_row}+{M.ref('ni', y)}-{M.ref('div_paid', y)}+{M.ref('eq_cash', y)}" for y in YEARS[1:]}})
    # fix NEER D&A self reference written above
    nd = M.rows["neer_dep"]
    for y in YEARS:
        wm[f"{COL[y]}{nd}"] = f"={COL[y - 1]}{nd}+{COL[y - 1]}{M.rows['neer_capex']}/in_neer_life"
    wm.freeze_panes = "C5"
    for y in ALL:
        for name in M.rows:
            pass
    for name in M.rows:
        CELLMAP[f"model.{name}"] = {str(y): f"Model!{COL[y]}{M.rows[name]}" for y in ALL}

    # ------------------------------------------------------------------ Valuation
    wv = wb.create_sheet("Valuation")
    title(wv, "Standalone valuation (no Dominion)", "Valuation date 31 Dec 2026. Fair value range = lowest to highest primary method; central value = weighted.")
    wv.column_dimensions["A"].width = 58
    for c_ in "BCDEF":
        wv.column_dimensions[c_].width = 13

    def m(name, y):
        return f"Model!{COL[y]}{M.rows[name]}"

    V = {}
    r = 4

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
        c = wv.cell(r, 1, text)
        c.font, c.fill = BOLD, SUB
        for j in range(2, 7):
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
        if y <= 2030:
            wv.cell(r, 2, f"={m('dps', y)}")
        else:
            wv.cell(r, 2, f"=B{r - 1}*(1+in_g2)")
        wv.cell(r, 3, i)
        wv.cell(r, 4, f"=1/(1+{k})^C{r}")
        wv.cell(r, 5, f"=B{r}*D{r}")
        for j, fmt in zip((2, 4, 5), ("0.000", "0.0000", "0.00")):
            wv.cell(r, j).number_format = fmt
        r += 1
    ddm_last = r - 1
    CELLMAP["val.ddm_dps_rows"] = [ddm_first, ddm_last]
    tv = vline("ddm_tv", "Terminal value at 2035 ($)", f"=B{ddm_last}*(1+in_g_term)/({k}-in_g_term)")
    vline("ddm", "DDM value per share", f"=SUM(E{ddm_first}:E{ddm_last})+{tv}*D{ddm_last}", bold=True)
    vline("ddm_tv_share", "Share of value from terminal value", f"={tv}*D{ddm_last}/{V['ddm']}", "0%")

    vhead("2. Forward P/E")
    vline("eps27", "2027E adjusted EPS ($)", f"={m('eps', 2027)}")
    vline("pe_mult", "P/E multiple applied (x)", "=in_pe_mult", "0.0", kind="Assumption")
    vline("pe_value", "P/E value per share", f"={V['eps27']}*{V['pe_mult']}", bold=True)

    vhead("3. Sum of the parts (2027E)")
    vline("sotp_fpl", "FPL: net income x FPL P/E, per share", f"={m('fpl_ni', 2027)}*in_fpl_pe/{m('avg_dil', 2027)}")
    vline("sotp_neer", "NEER: adjusted net income x NEER P/E, per share", f"={m('neer_ni', 2027)}*in_neer_pe/{m('avg_dil', 2027)}")
    vline("sotp_corp", "Corporate drag x group P/E, per share", f"={m('corp', 2027)}*in_pe_mult/{m('avg_dil', 2027)}")
    vline("sotp", "Sum of the parts value per share", f"={V['sotp_fpl']}+{V['sotp_neer']}+{V['sotp_corp']}", bold=True)

    vhead("Fair value (primary methods)")
    vline("fair_value", "Weighted fair value per share", f"=(in_w_ddm*{V['ddm']}+in_w_pe*{V['pe_value']}+in_w_sotp*{V['sotp']})/(in_w_ddm+in_w_pe+in_w_sotp)", bold=True)
    vline("fv_low", "Range low (lowest primary method)", f"=MIN({V['ddm']},{V['pe_value']},{V['sotp']})", bold=True)
    vline("fv_high", "Range high (highest primary method)", f"=MAX({V['ddm']},{V['pe_value']},{V['sotp']})", bold=True)
    vline("price", "Share price 18 Dec 2026", "=in_price", kind="Market")
    vline("upside", "Weighted fair value vs price", f"={V['fair_value']}/{V['price']}-1", "0.0%", True)

    vhead("Cross check A: FCFE DCF (equity raised counts against existing holders)")
    for j, h in enumerate(["Year", "FCFE ($m)", "Years", "Discount factor", "PV ($m)"], 1):
        c = wv.cell(r, j, h)
        c.font, c.fill = WHITE, HEAD
    r += 1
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

    vhead("Cross check C: market multiples at today's price")
    vline("mcap", "Market value of equity ($m)", f"=in_price*{m('sh_end', 2026)}", "#,##0")
    vline("ev", "Enterprise value: equity + debt + NCI - cash, Q3 2026 ($m)", f"={V['mcap']}+in_debt_q3+in_nci_q3-in_cash_q3", "#,##0")
    vline("ev_ebitda_2027", "EV / 2027E EBITDA (x)", f"={V['ev']}/{m('ebitda', 2027)}", "0.0")
    vline("pe_2026", "P/E on 2026 guidance (x)", f"=in_price/{m('eps', 2026)}", "0.0")
    vline("pe_2027", "P/E on 2027E (x)", f"=in_price/{m('eps', 2027)}", "0.0")
    vline("div_yield", "Forward dividend yield (2027 DPS)", f"={m('dps', 2027)}/in_price", "0.00%")

    # ------------------------------------------------------------------ Dominion
    wd = wb.create_sheet("Dominion")
    title(wd, "Pending Dominion Energy combination (pro forma, NOT assumed complete)",
          "Standalone value stays the headline. This sheet shows what changes if the deal closes, and a probability weighted view.")
    head(wd, 4, ["Line", "Type", "", "2026", "2027", "2028", "2029", "2030"], [56, 20, 4, 11, 11, 11, 11, 11])
    D = Sheet(wd, 4)
    D.section("Terms")
    nsh = D.single("d_new_shares", "New NEE shares issued (Dominion shares x 0.8138)", "Reported terms", "=in_d_shares*in_exch_ratio", "#,##0.0")
    D.single("own", "NEE holders' ownership after close (proxy: about 74.5%)", "Derived", f"={m('sh_end', 2026)}/({m('sh_end', 2026)}+{nsh})", "0.0%")
    first = D.single("first", "First full pro forma year", "Assumption", "=in_close_year+1", "0")
    cc = D.single("cash_cost", "After tax financing cost of the $360m cash ($m)", "Derived", f"=in_cash_consid*{newrate.replace('$C$', 'Model!$C$')}*(1-in_tax_rate)", "#,##0.0")
    D.section("Earnings")
    D.line("d_ni", "Dominion adjusted net income (Dominion management forecast)", "Mgmt forecast", {y: f"={ser('d_ni', y)}" for y in YEARS})
    D.line("pf_ni", "Pro forma adjusted net income", "Forecast",
           {y: f"=IF({y}>={first},{m('ni', y)}+{D.ref('d_ni', y)}*in_d_real-{cc},\"\")" for y in YEARS})
    D.line("pf_sh", "Pro forma average diluted shares (m)", "Forecast",
           {y: f"=IF({y}>={first},{m('avg_dil', y)}+{nsh},\"\")" for y in YEARS}, fmt="#,##0.0")
    D.line("sa_eps", "Standalone EPS ($)", "Forecast", {y: f"={m('eps', y)}" for y in YEARS}, fmt="0.00")
    D.line("pf_eps", "Pro forma EPS ($)", "Forecast", {y: f"=IF({y}>={first},{D.ref('pf_ni', y)}/{D.ref('pf_sh', y)},\"\")" for y in YEARS}, fmt="0.00", bold=True)
    D.line("accr", "Accretion / (dilution)", "Derived", {y: f"=IF({y}>={first},{D.ref('pf_eps', y)}/{D.ref('sa_eps', y)}-1,\"\")" for y in YEARS}, fmt="0.0%", bold=True)
    D.line("pf_eps_cr", "Pro forma EPS after bill credits (if not excluded)", "Forecast",
           {y: f"=IF({y}>={first},({D.ref('pf_ni', y)}-IF({y}<{first}+2,in_bill_credits/2*(1-in_tax_rate),0))/{D.ref('pf_sh', y)},\"\")" for y in YEARS}, fmt="0.00")
    D.section("Value per NEE share (2028E run rate, discounted one year to 31 Dec 2026)")
    oneoff = D.single("one_off", "One off costs: cash + after tax bill credits + transaction costs ($m)", "Reported terms",
                      "=in_cash_consid+in_bill_credits*(1-in_tax_rate)+in_txn_costs", "#,##0")
    sa = D.single("sa_val", "Standalone value: 2028E EPS x P/E", "Derived", f"={m('ni', 2028)}*in_pe_mult/{m('avg_dil', 2028)}/(1+{V['coe']})", "0.00")
    pf = D.single("pf_val", "Pro forma value: (NEE NI x P/E + Dominion NI x Dominion P/E - one offs) / shares", "Derived",
                  f"=({m('ni', 2028)}*in_pe_mult+{ser('d_ni', 2028)}*in_d_real*in_d_pe-{oneoff})/({m('avg_dil', 2028)}+{nsh})/(1+{V['coe']})", "0.00")
    eff = D.single("effect", "Value effect if the deal closes ($/share)", "Derived", f"={pf}-{sa}", "0.00")
    fee = D.single("fee_ps", "Expected termination fee per share if it fails ($)", "Derived", f"=in_fee_nee*in_fee_q/{m('sh_end', 2026)}", "0.00")
    pw = D.single("pw_effect", "Probability weighted effect ($/share)", "Derived", f"=in_p_close*{eff}-(1-in_p_close)*{fee}", "0.00")
    D.single("fv_pw", "Fair value including the deal, probability weighted ($)", "Derived", f"={V['fair_value']}+{pw}", "0.00")
    D.section("Pro forma leverage")
    ddr = D.r
    D.line("d_debt", "Dominion debt (prior - UFCF + dividends + after tax interest)", "Derived",
           {y: (f"=in_d_debt_2025-{ser('d_ufcf', y)}+in_d_dps*in_d_shares+in_d_int_rate*in_d_debt_2025*(1-in_tax_rate)" if y == 2026 else
                f"={COL[y - 1]}{ddr}-{ser('d_ufcf', y)}+in_d_dps*in_d_shares+in_d_int_rate*{COL[y - 1]}{ddr}*(1-in_tax_rate)") for y in YEARS})
    D.line("d_ebitda", "Dominion EBITDA (FY2025 x NI growth)", "Derived", {y: f"=in_d_ebitda_2025*{ser('d_ni', y)}/{ser('d_ni', 2026)}" for y in YEARS})
    D.line("pf_lev", "Pro forma debt / EBITDA (x)", "Derived",
           {y: f"=({m('debt', y)}+{D.ref('d_debt', y)}+in_cash_consid)/({m('ebitda', y)}+{D.ref('d_ebitda', y)})" for y in YEARS}, fmt="0.00", bold=True)
    D.line("sa_lev", "Standalone debt / EBITDA (x)", "Derived", {y: f"={m('debt_ebitda', y)}" for y in YEARS}, fmt="0.00")
    for name, rr in D.rows.items():
        CELLMAP[f"dom.{name}"] = f"Dominion!C{rr}" if name in ("d_new_shares", "own", "first", "cash_cost", "one_off", "sa_val", "pf_val",
                                                                "effect", "fee_ps", "pw_effect", "fv_pw") else {str(y): f"Dominion!{COL[y]}{rr}" for y in YEARS}
    wd.freeze_panes = "C5"

    # ------------------------------------------------------------------ Sensitivity
    wsn = wb.create_sheet("Sensitivity")
    title(wsn, "Sensitivity grids (live formulas)", "Each cell recalculates from the model. Shaded cell = closest to the live scenario.")
    wsn.column_dimensions["A"].width = 30
    ks = [0.075, 0.080, 0.085, 0.090, 0.095]
    gs = [0.030, 0.035, 0.040, 0.045, 0.050]
    wsn["A4"] = "DDM value ($/share): cost of equity (rows) x long run growth (columns)"
    wsn["A4"].font = BOLD
    for j, g in enumerate(gs):
        c = wsn.cell(5, 2 + j, g)
        c.number_format, c.font = "0.0%", WHITE
        c.fill = HEAD
    dps_rng = f"Valuation!$B${ddm_first}:$B${ddm_last}"
    yrs_rng = f"Valuation!$C${ddm_first}:$C${ddm_last}"
    for i, kk in enumerate(ks):
        c = wsn.cell(6 + i, 1, kk)
        c.number_format, c.font = "0.0%", BOLD
        for j, g in enumerate(gs):
            cell = wsn.cell(6 + i, 2 + j, f"=SUMPRODUCT({dps_rng}/(1+$A{6 + i})^{yrs_rng})+Valuation!$B${ddm_last}*(1+{get_column_letter(2 + j)}$5)/($A{6 + i}-{get_column_letter(2 + j)}$5)/(1+$A{6 + i})^9")
            cell.number_format = "0.00"
    CELLMAP["sens.ddm"] = {"rows": [6, 10], "cols": [2, 6], "k": ks, "g": gs}
    mults = [16, 17, 18, 19, 20, 21, 22]
    epsf = [0.90, 0.95, 1.00, 1.05, 1.10]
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
    ps = [0.5, 0.6, 0.7, 0.8, 0.9, 1.0]
    dpes = [15.5, 16.5, 17.75, 19.0, 20.0]
    wsn["A22"] = "Deal effect on NEE value ($/share): probability of close (rows) x Dominion P/E (columns)"
    wsn["A22"].font = BOLD
    for j, dp in enumerate(dpes):
        c = wsn.cell(23, 2 + j, dp)
        c.font, c.fill = WHITE, HEAD
    for i, p in enumerate(ps):
        c = wsn.cell(24 + i, 1, p)
        c.number_format, c.font = "0%", BOLD
        for j in range(len(dpes)):
            col = get_column_letter(2 + j)
            pfv = f"(({m('ni', 2028)}*in_pe_mult+{ser('d_ni', 2028)}*in_d_real*{col}$23-Dominion!{oneoff})/({m('avg_dil', 2028)}+Dominion!{nsh})/(1+{V['coe']}))"
            wsn.cell(24 + i, 2 + j, f"=$A{24 + i}*({pfv}-Dominion!{sa})-(1-$A{24 + i})*Dominion!{fee}").number_format = "0.00"
    CELLMAP["sens.deal"] = {"rows": [24, 29], "cols": [2, 6], "p": ps, "dpe": dpes}

    # ------------------------------------------------------------------ Scenarios (values from model.py)
    wsc = wb.create_sheet("Scenarios")
    title(wsc, "Bear, base and bull results (values written by model.py)", "Live column shows the scenario picked on Inputs!G2; it must equal that scenario's column.")
    head(wsc, 4, ["Output", "Bear", "Base", "Bull", "Live", "Unit"], [46, 12, 12, 12, 12, 10])
    R = model.results()
    LIVE_ROWS = []
    outs = [("eps 2027", lambda o: o["eps"][2027], V["eps27"], "$"),
            ("eps 2030", lambda o: o["eps"][2030], f"=Model!{COL[2030]}{M.rows['eps']}", "$"),
            ("EPS CAGR 2025 to 2030", lambda o: (o["eps"][2030] / 3.71) ** 0.2 - 1, f"=(Model!{COL[2030]}{M.rows['eps']}/in_eps_2025)^0.2-1", "%"),
            ("debt / EBITDA 2030", lambda o: o["debt_to_ebitda"][2030], f"=Model!{COL[2030]}{M.rows['debt_ebitda']}", "x"),
            ("cost of equity", lambda o: o["coe"], V["coe"], "%"),
            ("DDM", lambda o: o["ddm"], V["ddm"], "$"),
            ("P/E value", lambda o: o["pe_value"], V["pe_value"], "$"),
            ("Sum of the parts", lambda o: o["sotp"], V["sotp"], "$"),
            ("Weighted fair value", lambda o: o["fair_value"], V["fair_value"], "$"),
            ("Range low", lambda o: o["fv_low"], V["fv_low"], "$"),
            ("Range high", lambda o: o["fv_high"], V["fv_high"], "$"),
            ("FCFE DCF (cross check)", lambda o: o["dcf"], V["dcf"], "$"),
            ("Justified P/B value (cross check)", lambda o: o["pb_value"], V["pb_value"], "$"),
            ("DDM cost of equity implied by today's price", lambda o: o["implied_coe"], None, "%"),
            ("Deal: accretion in first full year", lambda o: o["accretion"][o["pf_first_year"]], None, "%"),
            ("Deal: value effect if it closes", lambda o: o["deal_value_effect"], f"=Dominion!{eff}", "$"),
            ("Deal: probability weighted effect", lambda o: o["prob_weighted_effect"], f"=Dominion!{pw}", "$")]
    for i, (lab, fn, live, unit) in enumerate(outs):
        rr = 5 + i
        wsc.cell(rr, 1, lab)
        for j, s in enumerate(model.SCEN):
            c = wsc.cell(rr, 2 + j, round(fn(R[s]), 6))
            c.font = BLUE
            c.number_format = "0.0%" if unit == "%" else "0.00"
        if live:
            LIVE_ROWS.append(rr)
            c = wsc.cell(rr, 5, live if live.startswith("=") else f"={live}")
            c.number_format = "0.0%" if unit == "%" else "0.00"
        wsc.cell(rr, 6, unit)
    CELLMAP["scen.rows"] = [5, 5 + len(outs) - 1]

    # ------------------------------------------------------------------ Peers
    wp = wb.create_sheet("Peers")
    title(wp, "Peer multiples on company guidance (18 Dec 2026 prices)",
          "No consensus feed is used. 2027 EPS is guidance, a management forecast from the merger proxy, or derived from long term guidance (labelled).")
    head(wp, 4, ["Ticker", "Group", "Price", "2026 EPS", "2026 basis", "P/E 2026", "2027 EPS", "2027 basis", "P/E 2027", "LT EPS growth", "PEG (2027 P/E / growth)", "Source"],
         [8, 26, 9, 9, 44, 9, 9, 44, 9, 12, 12, 40])
    prices = {r_["ticker"]: float(r_["value"]) for r_ in csv.DictReader(open(os.path.join(HERE, "..", "shared", "data", "market_inputs.csv")))
              if r_["item"] == "share_price_close"}
    peers = list(csv.DictReader(open(os.path.join(HERE, "..", "shared", "data", "peer_guidance.csv"))))
    rr = 5
    for p in peers:
        wp.cell(rr, 1, p["ticker"])
        wp.cell(rr, 2, p["group"])
        wp.cell(rr, 3, prices[p["ticker"]]).font = BLUE
        wp.cell(rr, 4, float(p["eps_2026"])).font = BLUE
        wp.cell(rr, 5, p["eps_2026_basis"])
        wp.cell(rr, 6, f"=C{rr}/D{rr}").number_format = "0.0"
        if p["eps_2027"]:
            wp.cell(rr, 7, float(p["eps_2027"])).font = BLUE
            wp.cell(rr, 9, f"=C{rr}/G{rr}").number_format = "0.0"
        wp.cell(rr, 8, p["eps_2027_basis"])
        if p["lt_growth"]:
            wp.cell(rr, 10, float(p["lt_growth"])).number_format = "0%"
            if p["eps_2027"]:
                wp.cell(rr, 11, f"=I{rr}/(J{rr}*100)").number_format = "0.00"
        wp.cell(rr, 12, f"{p['source']} ({p['accession']})")
        rr += 1
    reg = [i for i, p in enumerate(peers) if p["group"] == "Regulated peer"]
    reg_rows = [5 + i for i in reg]
    reg_ex_d = [5 + i for i, p in enumerate(peers) if p["group"] == "Regulated peer"]
    rr += 1
    wp.cell(rr, 1, "Regulated peer median P/E 2026 (excludes D, which trades on the deal)").font = BOLD
    wp.cell(rr, 6, "=MEDIAN(" + ",".join(f"F{x}" for x in reg_ex_d) + ")").number_format = "0.0"
    CELLMAP["peers.median_2026"] = f"Peers!F{rr}"
    rr += 1
    wp.cell(rr, 1, "Regulated peer median P/E 2027 (where a 2027 figure exists, incl. DUK)").font = BOLD
    rows27 = [5 + i for i, p in enumerate(peers) if p["eps_2027"] and p["ticker"] not in ("NEE", "D")]
    wp.cell(rr, 9, "=MEDIAN(" + ",".join(f"I{x}" for x in rows27) + ")").number_format = "0.0"
    CELLMAP["peers.median_2027"] = f"Peers!I{rr}"
    rr += 1
    wp.cell(rr, 1, "Sample note: 4 to 6 companies per median; treat as a guide, not a precise anchor.").font = ITAL

    # ------------------------------------------------------------------ Checks
    wc = wb.create_sheet("Checks")
    title(wc, "Model checks (all must be TRUE)")
    head(wc, 3, ["Check", "Result"], [90, 12])
    checks = [
        ("Sources equal uses every year", "=SUMPRODUCT(ABS(Model!D{0}:H{0}))<0.001".format(M.rows["sources_uses"])),
        ("Debt rolls forward: 2030 = 2025 + sum of net new debt", f"=ABS(Model!H{M.rows['debt']}-Model!C{M.rows['debt']}-SUM(Model!D{M.rows['nnd']}:H{M.rows['nnd']}))<0.001"),
        ("2026 EPS equals guidance ($4.02)", f"=ABS(Model!D{M.rows['eps']}-in_eps_2026)<0.00001"),
        ("2026 dividend = 4 x $0.6232", f"=ABS(Model!D{M.rows['dps']}-2.4928)<0.00001"),
        ("2026 segments add up to net income", f"=ABS(Model!D{M.rows['fpl_ni']}+Model!D{M.rows['neer_ni']}+Model!D{M.rows['corp']}-Model!D{M.rows['ni']})<0.001"),
        ("Shares roll: 2030 = 2026 + unit shares + other equity / price", f"=ABS(Model!H{M.rows['sh_end']}-Model!D{M.rows['sh_end']}-SUM(Model!E{M.rows['units_sh']}:H{M.rows['units_sh']})-SUM(Model!E{M.rows['other_eq']}:H{M.rows['other_eq']})/in_price)<0.001"),
        ("Cost of equity above long run growth", f"={V['coe']}>in_g_term"),
        ("Valuation weights sum to 100%", "=ABS(in_w_ddm+in_w_pe+in_w_sotp-1)<0.00001"),
        ("Fair value inside the range", f"=AND({V['fair_value']}>={V['fv_low']},{V['fair_value']}<={V['fv_high']})"),
        ("Sum of the parts pieces add up", f"=ABS({V['sotp_fpl']}+{V['sotp_neer']}+{V['sotp_corp']}-{V['sotp']})<0.00001"),
        ("NEE ownership after the deal within 0.5 pt of the proxy's 74.5%", f"=ABS(Dominion!{D.rows and 'C' + str(D.rows['own'])}-0.745)<0.005"),
        ("Proxy implied 2026 shares (8466 / 4.02) within 1% of model average diluted shares", f"=ABS({ser('mgmt_ni', 2026)}/{ser('mgmt_eps', 2026)}/Model!D{M.rows['avg_dil']}-1)<0.01"),
        ("Derived 2026 NEE capex within 20% of 9M 2026 actual ($27,554m) x 4/3", f"=ABS(Model!D{M.rows['capex']}/(27554*4/3)-1)<0.2"),
        ("Book equity rolls: 2030 = 2026 + NI - dividends + equity raised", f"=ABS(Model!H{M.rows['book']}-Model!D{M.rows['book']}-SUM(Model!E{M.rows['ni']}:H{M.rows['ni']})+SUM(Model!E{M.rows['div_paid']}:H{M.rows['div_paid']})-SUM(Model!E{M.rows['eq_cash']}:H{M.rows['eq_cash']}))<0.001"),
        ("Live scenario column on Scenarios sheet matches the chosen scenario",
         "=AND(" + ",".join(f"ABS(Scenarios!E{x}-CHOOSE(scenario,Scenarios!B{x},Scenarios!C{x},Scenarios!D{x}))<0.001" for x in LIVE_ROWS) + ")"),
    ]
    for i, (lab, f) in enumerate(checks):
        wc.cell(4 + i, 1, lab)
        wc.cell(4 + i, 2, f)
    n = len(checks)
    wc.cell(5 + n, 1, "All checks pass").font = BOLD
    wc.cell(5 + n, 2, f"=AND(B4:B{3 + n})").font = BOLD
    CELLMAP["checks.all"] = f"Checks!B{5 + n}"
    CELLMAP["checks.rows"] = [4, 3 + n]

    # ------------------------------------------------------------------ Sources
    wso = wb.create_sheet("Sources")
    title(wso, "References (APA 7th edition)")
    wso.column_dimensions["A"].width = 160
    refs = [
        "Damodaran, A. (2026). Betas by sector (US) [Data set]. NYU Stern School of Business. https://pages.stern.nyu.edu/~adamodar/New_Home_Page/datafile/Betas.html",
        "Damodaran, A. (2026). Implied equity risk premium, December 1, 2026 [Data set]. NYU Stern School of Business. https://pages.stern.nyu.edu/~adamodar/New_Home_Page/home.htm",
        "Dominion Energy, Inc., & NextEra Energy, Inc. (2026). Joint proxy statement/prospectus (Form DEFM14A, accession 0001104659-26-087585). U.S. Securities and Exchange Commission. https://www.sec.gov/",
        "NextEra Energy, Inc. (2026a). Annual report on Form 10-K for the fiscal year ended December 31, 2025 (accession 0000753308-26-000015). U.S. Securities and Exchange Commission. https://www.sec.gov/",
        "NextEra Energy, Inc. (2026b). Quarterly report on Form 10-Q for the quarter ended September 30, 2026 (accession 0000753308-26-000081). U.S. Securities and Exchange Commission. https://www.sec.gov/",
        "NextEra Energy, Inc. (2026c). NextEra Energy reports third-quarter 2026 financial results (Form 8-K, Exhibit 99, accession 0000753308-26-000077). U.S. Securities and Exchange Commission. https://www.sec.gov/",
        "NextEra Energy, Inc. (2026d). Fourth-quarter and full-year 2025 financial results (Form 8-K, Exhibit 99, accession 0000753308-26-000007). U.S. Securities and Exchange Commission. https://www.sec.gov/",
        "U.S. Department of the Treasury. (2026). Daily Treasury par yield curve rates, December 18, 2026 [Data set]. https://home.treasury.gov/",
        "Peer earnings releases (Form 8-K, Exhibit 99.1), Q3 2026: American Electric Power (0000004904-26-000069), Constellation Energy (0001868275-26-000116), Dominion Energy (0001193125-26-439883), Duke Energy (0001326160-26-000048), Entergy (0000065984-26-000322), Eversource Energy (0001104659-26-122703), Southern Company (0000092122-26-000071; Q4 2025: 0000092122-26-000008), Xcel Energy (0000072903-26-000178).",
        "Share prices: StockAnalysis. (2026). Historical stock prices, close of December 18, 2026. https://stockanalysis.com/",
    ]
    for i, t in enumerate(refs, 3):
        wso.cell(i, 1, t).alignment = Alignment(wrap_text=True)

    out = os.path.join(HERE, "nextera_model.xlsx")
    wb.save(out)
    json.dump(CELLMAP, open(os.path.join(HERE, "data", "cellmap.json"), "w"), indent=1)
    print("wrote", out)


if __name__ == "__main__":
    build()
