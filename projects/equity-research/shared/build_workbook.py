"""Write utility_database.xlsx from the CSVs in data/ (run build_database.py first).

Reported figures are typed in (blue); derived lines are Excel formulas (black). Every reported
cell has its XBRL concept and accession number on the Sources sheet.

    python3 build_workbook.py
"""
import csv, os
from collections import defaultdict
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "data")
BLUE, BOLD = Font(color="1F4E9E"), Font(bold=True)
HEAD = PatternFill("solid", fgColor="101B2B")
WHITE = Font(color="FFFFFF", bold=True)
PERIODS = ["FY2021", "FY2022", "FY2023", "FY2024", "FY2025", "9M2025", "9M2026"]
LINES = [  # (key, label, scale): scale 1e6 for $ millions
    ("revenue", "Revenue", 1e6), ("operating_income", "Operating income", 1e6), ("d_and_a", "Depreciation and amortization", 1e6),
    ("EBITDA", "EBITDA (operating income + D&A)", None), ("interest_expense", "Interest expense (GAAP)", 1e6),
    ("interest_paid", "Interest paid, net (cash flow)", 1e6), ("net_income", "Net income attributable to company", 1e6),
    ("ni_common", "Net income to common shareholders", 1e6), ("eps_diluted", "Diluted EPS, GAAP ($)", 1),
    ("adjusted_eps", "Adjusted EPS, non-GAAP ($)", 1), ("dps_declared", "Dividends declared per share ($)", 1),
    ("dividends_paid", "Dividends paid", 1e6), ("diluted_shares", "Diluted shares, weighted (millions)", 1e6),
    ("shares_outstanding", "Shares outstanding, period end (millions)", 1e6), ("total_assets", "Total assets", 1e6),
    ("equity", "Shareholders' equity", 1e6), ("cash", "Cash and equivalents", 1e6), ("total_debt", "Total debt (short term + long term)", 1e6),
    ("NETDEBT", "Net debt", None), ("cfo", "Operating cash flow", 1e6), ("capex", "Capital expenditure", 1e6),
    ("FCF", "Free cash flow (OCF minus capex)", None), ("stock_issued", "Proceeds from new common shares", 1e6),
]


def rows(f):
    return list(csv.DictReader(open(os.path.join(D, f))))


def header(ws, r, vals, widths=None):
    for i, v in enumerate(vals, 1):
        c = ws.cell(r, i, v)
        c.font, c.fill = WHITE, HEAD
    if widths:
        for i, w in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(i)].width = w


def main():
    wb = Workbook()
    ws = wb.active
    ws.title = "README"
    notes = [
        "Utility equity research: historical database (Stage 2)",
        "Companies: NextEra Energy (NEE), Duke Energy (DUK) and peers SO, AEP, D, ETR, XEL, ES, CEG, VST, CWEN.",
        "Periods: FY2021 to FY2025 from 10-K filings (latest restated figure), 9M 2025 and 9M 2026 from the Q3 2026 10-Q.",
        "FY2026 is NOT a reported year. Nothing here is a forecast.",
        "Units: $ millions unless stated. Per share figures in dollars.",
        "Blue numbers are reported (typed from SEC XBRL). Black numbers are Excel formulas.",
        "Labels: Reported (filing) | Reported (non-GAAP, earnings release) | Guidance | Assumption (none in this file).",
        "Sources sheet: XBRL concept and SEC accession number behind every reported cell.",
        "Definitions: EBITDA = operating income + depreciation and amortization; total debt = short term borrowings and commercial paper",
        "  + current and long term debt as shown on each balance sheet; net debt = total debt - cash; FCF = operating cash flow - capex.",
        "NEE caution: GAAP revenue, interest expense and net income include non-qualifying hedge marks (e.g. 9M 2026 net income 10.1bn",
        "  versus adjusted 3.48 per share). Use adjusted EPS and interest paid for trend analysis.",
        "Entergy figures before its 2-for-1 split (Oct 2024) are restated to the post-split basis.",
        "Built by projects/equity-research/shared/build_workbook.py from data/*.csv; checked by projects/equity-research/checks.py.",
    ]
    for i, n in enumerate(notes, 1):
        ws.cell(i, 1, n).font = BOLD if i == 1 else Font()
    ws.column_dimensions["A"].width = 130

    val, src = defaultdict(dict), {}
    for r in rows("facts_long.csv"):
        val[(r["ticker"], r["period"])][r["item"]] = float(r["value"])
        src[(r["ticker"], r["period"], r["item"])] = (r["xbrl_concepts"], r["form"], r["accession"], r["filed"])
    disc = defaultdict(dict)
    for r in rows("company_disclosures.csv"):
        if r["metric"] == "adjusted_eps":
            disc[r["ticker"]][r["period"]] = (float(r["value"]), r["accession"])
    nee_q = {"9M2025": ("Q1 2025", "Q2 2025", "Q3 2025"), "9M2026": ("Q1 2026", "Q2 2026", "Q3 2026")}

    for t, name in (("NEE", "NextEra Energy"), ("DUK", "Duke Energy")):
        ws = wb.create_sheet(t)
        ws.cell(1, 1, f"{name} ({t}): historical financials, $ millions").font = BOLD
        header(ws, 3, ["Line item"] + PERIODS, [44] + [12] * len(PERIODS))
        rowof = {}
        for i, (k, label, sc) in enumerate(LINES):
            r = 4 + i
            rowof[k] = r
            ws.cell(r, 1, label)
        for i, (k, label, sc) in enumerate(LINES):
            r = 4 + i
            for j, p in enumerate(PERIODS):
                col = 2 + j
                L = get_column_letter(col)
                c = ws.cell(r, col)
                if k == "EBITDA":
                    if val[(t, p)].get("operating_income") is not None:
                        c.value = f"={L}{rowof['operating_income']}+{L}{rowof['d_and_a']}"
                elif k == "NETDEBT":
                    if "total_debt" in val[(t, p)]:
                        c.value = f"={L}{rowof['total_debt']}-{L}{rowof['cash']}"
                elif k == "FCF":
                    c.value = f"={L}{rowof['cfo']}-{L}{rowof['capex']}"
                elif k == "adjusted_eps":
                    if p in disc[t]:
                        c.value, c.font = disc[t][p][0], BLUE
                    elif t == "NEE" and p in nee_q:
                        c.value = "=" + "+".join(str(disc[t][q][0]) for q in nee_q[p])
                else:
                    v = val[(t, p)].get(k)
                    if v is not None:
                        c.value, c.font = (round(v / sc, 3) if sc != 1 else v), BLUE
                c.number_format = "0.00" if k in ("eps_diluted", "adjusted_eps", "dps_declared") else "#,##0"
        ws.freeze_panes = "B4"
        n = 4 + len(LINES) + 1
        ws.cell(n, 1, "Balance sheet lines for 9M 2025 are blank: the 2026 10-Q has no 30 Sep 2025 balance sheet.")
        ws.cell(n + 1, 1, "NEE 9M adjusted EPS = sum of the three quarterly adjusted EPS figures from the earnings releases.")

    # segments
    ws = wb.create_sheet("Segments")
    ws.cell(1, 1, "Segments and subsidiary registrants, $ millions (SEC XBRL, dimensional facts)").font = BOLD
    header(ws, 3, ["Company", "Unit", "Item"] + PERIODS + ["XBRL member"], [8, 36, 20] + [11] * len(PERIODS) + [60])
    seg = defaultdict(dict)
    mem = {}
    for r in rows("segments_long.csv"):
        seg[(r["ticker"], r["unit"], r["item"])][r["period"]] = float(r["value"])
        mem[(r["ticker"], r["unit"], r["item"])] = r["xbrl_member"]
    for i, (key, d) in enumerate(seg.items()):
        r = 4 + i
        for j, x in enumerate(key):
            ws.cell(r, 1 + j, x)
        for j, p in enumerate(PERIODS):
            if p in d:
                c = ws.cell(r, 4 + j, round(d[p] / 1e6))
                c.font, c.number_format = BLUE, "#,##0"
        ws.cell(r, 4 + len(PERIODS), mem[key])
    ws.freeze_panes = "D4"

    # peers, latest full year plus market data
    ws = wb.create_sheet("Peers FY2025")
    ws.cell(1, 1, "Peer set: FY2025 reported, price at 18 Dec 2026 close ($ millions unless stated)").font = BOLD
    cols = ["Ticker", "Revenue", "Operating income", "D&A", "EBITDA", "Net income to common", "Diluted EPS ($)",
            "Op. cash flow", "Capex", "Total debt", "Cash", "Net debt", "Shares out (m, latest 10-Q cover)",
            "Price ($)", "Market cap", "Enterprise value", "EV / EBITDA (x)", "P/E on FY2025 GAAP EPS (x)", "Net debt / EBITDA (x)", "Capex / OCF (x)"]
    header(ws, 3, cols, [8] + [14] * (len(cols) - 1))
    mk = {(r["ticker"], r["item"]): r["value"] for r in rows("market_inputs.csv")}
    for i, t in enumerate(["NEE", "DUK", "SO", "AEP", "D", "ETR", "XEL", "ES", "CEG", "VST", "CWEN"]):
        r = 4 + i
        d = val[(t, "FY2025")]
        ws.cell(r, 1, t)
        for col, k in [(2, "revenue"), (3, "operating_income"), (4, "d_and_a"), (6, "ni_common"), (7, "eps_diluted"),
                       (8, "cfo"), (9, "capex"), (10, "total_debt"), (11, "cash")]:
            if d.get(k) is not None:
                c = ws.cell(r, col, d[k] if k == "eps_diluted" else round(d[k] / 1e6))
                c.font = BLUE
        ws.cell(r, 5, f"=C{r}+D{r}")
        ws.cell(r, 12, f"=J{r}-K{r}")
        sh = mk.get((t, "shares_outstanding_cover"))
        if sh:
            ws.cell(r, 13, round(float(sh) / 1e6, 1)).font = BLUE
        ws.cell(r, 14, float(mk[(t, "share_price_close")])).font = BLUE
        if sh:
            ws.cell(r, 15, f"=M{r}*N{r}")
        else:
            ws.cell(r, 15, 6660).font = BLUE  # CWEN: all share classes, StockAnalysis market cap
        ws.cell(r, 16, f"=O{r}+L{r}")
        ws.cell(r, 17, f"=P{r}/E{r}")
        ws.cell(r, 18, f'=IF(G{r}>0,N{r}/G{r},"n.m.")' if t != "CWEN" else "n.m.")
        ws.cell(r, 19, f"=L{r}/E{r}")
        ws.cell(r, 20, f"=I{r}/H{r}")
        for col in range(2, 21):
            ws.cell(r, col).number_format = "0.0" if col >= 17 else ("0.00" if col in (7, 14) else "#,##0")
    ws.cell(16, 1, "EV excludes noncontrolling interests and preferred stock: a simplification to be refined in Stage 3. CWEN market cap covers all share classes.")
    ws.cell(17, 1, "GAAP P/E is shown for reference only; Stage 3 and 4 valuation uses forward adjusted EPS and guidance.")

    for f, title in (("company_disclosures.csv", "Disclosures"), ("market_inputs.csv", "Market"), ("filings.csv", "Filings")):
        ws = wb.create_sheet(title)
        path = os.path.join(D, f) if f != "filings.csv" else os.path.join(HERE, f)
        data = list(csv.reader(open(path)))
        header(ws, 1, data[0], [16] * len(data[0]))
        for i, row in enumerate(data[1:], 2):
            for j, x in enumerate(row, 1):
                ws.cell(i, j, x)

    ws = wb.create_sheet("Sources")
    header(ws, 1, ["Ticker", "Period", "Item", "XBRL concept(s)", "Form", "Accession", "Filed"], [8, 9, 18, 90, 7, 24, 12])
    for i, ((t, p, k), s) in enumerate(sorted(src.items()), 2):
        for j, x in enumerate((t, p, k) + s, 1):
            ws.cell(i, j, x)
    wb.save(os.path.join(HERE, "utility_database.xlsx"))
    print("utility_database.xlsx written")


if __name__ == "__main__":
    main()
