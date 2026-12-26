"""Build docs/portfolio-optimizer-validation.xlsx, the Excel validation of the optimiser.

    python3 build_excel.py

Every number in the workbook is an Excel formula on the monthly returns, except the weights that the
page's optimiser (optimizer.js, run in Node) chose; those are pasted in as values, in blue, because
the point is to check them. The workbook then shows, with formulas only:
  Inputs       expected returns, volatilities, the risk free rate and the covariance matrix (COVARIANCE.S)
  Portfolios   each portfolio's return, volatility and Sharpe ratio (MMULT), historical and normal VaR and
               CVaR (PERCENTILE.INC, AVERAGEIF, NORM.S.INV), and the gap to the page's own figures
  Optimality   the first order conditions that prove each weight set is optimal, holding by holding
  Closed form  the unconstrained minimum variance portfolio, inverse(S) 1 / 1' inverse(S) 1 (MINVERSE)
  Backtest     the walk forward accounting: each year's growth, drift, turnover, trading cost and the
               compound annual return, rebuilt from the page's January weights
validate.py recalculates the workbook with LibreOffice and compares every result with Python.
"""
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as L
from openpyxl.worksheet.formula import ArrayFormula

HERE = Path(__file__).resolve().parent
OUT = HERE / "docs" / "portfolio-optimizer-validation.xlsx"
KEYS = ["us_large", "us_small", "dev_ex_us", "emerging", "bonds_10y", "bonds_2y", "utilities", "energy"]
CURRENT = [0.30, 0.10, 0.15, 0.05, 0.20, 0.10, 0.05, 0.05]
CAP, TV, BPS, LOOKBACK = 0.25, 0.10, 10, 60

NAVY = "101B2B"
HEAD = Font(bold=True, color="FFFFFF")
HFILL = PatternFill("solid", fgColor=NAVY)
INPUT = Font(color="1F4E99")          # blue: values pasted from the page
BOLD = Font(bold=True)
NOTE = Font(italic=True, color="4B5A6C")
OKF = PatternFill("solid", fgColor="E3F0E6")
THIN = Border(bottom=Side(style="thin", color="D8D0BF"))
PCT, PCT4, NUM4 = "0.00%", "0.0000%", "0.0000"


def run_js(cases):
    out = subprocess.run(["node", str(HERE / "run_optimizer.js")], input=json.dumps(cases), capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def prefix(f):
    for fn in ["COVARIANCE.S", "STDEV.S", "PERCENTILE.INC", "NORM.S.INV", "NORM.S.DIST"]:
        f = f.replace(fn + "(", "_xlfn." + fn + "(")
    return f


def head(ws, row, values, col=1):
    for i, v in enumerate(values):
        c = ws.cell(row, col + i, v)
        c.font, c.fill = HEAD, HFILL
        c.alignment = Alignment(horizontal="center", wrap_text=True)


def main():
    payload = json.loads((HERE / "data.js").read_text().split("= ", 1)[1].rstrip(";\n"))
    labels = {a["key"]: a["label"] for a in payload["assets"]}
    months = pd.period_range(payload["first"], payload["last"], freq="M")
    T = len(months)
    first, last = 2, T + 1
    base = {"keys": KEYS, "from": payload["first"], "to": payload["last"]}
    js = run_js([dict(base, optimise=True, targetVol=TV, cap=CAP, unconstrained=True),
                 dict(base, backtest={"lookback": LOOKBACK, "costBps": BPS, "targetVol": TV, "cap": CAP, "current": CURRENT},
                      strategies=["current", "maxSharpe", "limited"])])
    opt, bt = js[0], js[1]["backtest"]
    ports = [("Your portfolio", CURRENT), ("Lowest volatility", opt["minVol"]["w"]), ("Best risk adjusted", opt["maxSharpe"]["w"]),
             ("Target 10% volatility", opt["target"]["w"]), ("Best within 25% limits", opt["limited"]["w"])]
    n, P = len(KEYS), len(ports)

    wb = Workbook()
    # ---------------- README ----------------
    ws = wb.active
    ws.title = "README"
    lines = [
        ("Portfolio Optimizer: independent Excel validation", BOLD),
        ("Patrik Vilbergsson · patrikvilbergsson.com/portfolio", NOTE),
        ("", None),
        ("What this workbook does", BOLD),
        ("Recomputes the optimiser's results on portfolio.html with Excel formulas only. The weights each objective chose are pasted in (blue);", None),
        ("everything else is a formula on the monthly returns: inputs, return, volatility, Sharpe ratio, VaR, CVaR, the optimality conditions,", None),
        ("the closed form minimum variance portfolio and the backtest accounting. Green cells are checks that must read TRUE.", None),
        ("", None),
        ("Data (public)", BOLD),
        (f"Monthly total returns in decimals, {months[0].strftime('%b %Y')} to {months[-1].strftime('%b %Y')} ({T} months): Kenneth R. French Data Library", None),
        ("(stocks, sectors, regions, one month T bills) and US Treasury returns rebuilt from FRED GS10 and GS2 yields. Universe: the eight asset mix.", None),
        ("", None),
        ("Sheets", BOLD),
        ("Returns: monthly returns and each portfolio's monthly return (MMULT of the weights)", None),
        ("Inputs: expected returns (AVERAGE x 12), volatility, the T bill rate and the covariance matrix (COVARIANCE.S x 12)", None),
        ("Portfolios: weights, return, volatility, Sharpe ratio, VaR and CVaR, and the gap to the page's own figures", None),
        ("Optimality: first order (KKT) conditions holding by holding: equal reward to marginal risk across held holdings", None),
        ("Closed form: the unconstrained minimum variance portfolio with MINVERSE, against the page's solver with limits removed", None),
        ("Annual growth and Backtest: the walk forward backtest's yearly growth, drift, turnover, trading costs and compound return", None),
        ("", None),
        ("Not investment advice. Past returns do not predict future returns.", NOTE),
    ]
    for i, (t, f) in enumerate(lines, 1):
        c = ws.cell(i, 1, t)
        if f:
            c.font = f
    ws.column_dimensions["A"].width = 130

    # ---------------- Returns ----------------
    R = wb.create_sheet("Returns")
    head(R, 1, ["Month"] + [labels[k] for k in KEYS] + ["T bills"] + [p[0] for p in ports])
    for t, m in enumerate(months):
        r = first + t
        R.cell(r, 1, m.strftime("%Y-%m"))
        for j, k in enumerate(KEYS + ["cash"]):
            R.cell(r, 2 + j, payload["r"][k][t] / 100).number_format = PCT
        for p in range(P):
            col = L(3 + p)
            c = R.cell(r, 11 + p, f"=MMULT($B{r}:$I{r},Portfolios!${col}$5:${col}$12)")
            c.number_format = PCT
    R.freeze_panes = "B2"
    for c in range(1, 16):
        R.column_dimensions[L(c)].width = 14

    # ---------------- Inputs ----------------
    I = wb.create_sheet("Inputs")
    I["A1"] = "Inputs, annualised, from the monthly returns"
    I["A1"].font = BOLD
    head(I, 3, ["", ""] + [labels[k] for k in KEYS])
    I["B4"], I["B5"] = "Expected return (AVERAGE x 12)", "Volatility (STDEV.S x SQRT(12))"
    for j in range(n):
        col = L(2 + j)
        I.cell(4, 3 + j, f"=AVERAGE(Returns!{col}${first}:{col}${last})*12").number_format = PCT
        I.cell(5, 3 + j, f"=STDEV.S(Returns!{col}${first}:{col}${last})*SQRT(12)").number_format = PCT
    I["B7"] = "T bill rate (AVERAGE x 12)"
    I["C7"] = f"=AVERAGE(Returns!J{first}:J{last})*12"
    I["C7"].number_format = PCT4
    I["B9"] = "Covariance matrix (COVARIANCE.S x 12)"
    I["B9"].font = BOLD
    head(I, 9, [labels[k] for k in KEYS], col=3)
    for i in range(n):
        I.cell(10 + i, 2, labels[KEYS[i]]).font = BOLD
        for j in range(n):
            a, b = L(2 + i), L(2 + j)
            I.cell(10 + i, 3 + j, f"=COVARIANCE.S(Returns!{a}${first}:{a}${last},Returns!{b}${first}:{b}${last})*12").number_format = "0.000000"
    I["B19"] = "Page (JavaScript) expected returns"
    for j in range(n):
        c = I.cell(19, 3 + j, opt["mu"][j])
        c.font, c.number_format = INPUT, PCT4
    I["B20"] = "Largest gap, expected returns"
    I["C20"] = "=SUMPRODUCT(MAX(ABS(C4:J4-C19:J19)))"
    I["B21"] = "Largest gap, covariance"
    for i in range(n):
        for j in range(n):
            c = I.cell(24 + i, 3 + j, opt["S"][i][j])
            c.font, c.number_format = INPUT, "0.000000"
    I["B23"] = "Page (JavaScript) covariance matrix"
    I["C21"] = "=SUMPRODUCT(MAX(ABS(C10:J17-C24:J31)))"
    I["B22"] = "Inputs tie (gaps under 1e-10)"
    I["C22"] = "=AND(C20<1E-10,C21<1E-10)"
    I["C22"].fill = OKF
    I.column_dimensions["B"].width = 36
    for c in range(3, 11):
        I.column_dimensions[L(c)].width = 15

    # ---------------- Portfolios ----------------
    Pf = wb.create_sheet("Portfolios")
    Pf["A1"] = "Portfolios: weights from the page's optimiser (blue), everything else recomputed by formula"
    Pf["A1"].font = BOLD
    head(Pf, 4, ["", "Holding"] + [p[0] for p in ports])
    for i in range(n):
        Pf.cell(5 + i, 2, labels[KEYS[i]])
        for p in range(P):
            c = Pf.cell(5 + i, 3 + p, float(ports[p][1][i]))
            c.font, c.number_format = INPUT, PCT
    rows = [(13, "Sum of weights", "=SUM({c}5:{c}12)", PCT),
            (15, "Expected return", "=MMULT(Inputs!$C$4:$J$4,{c}5:{c}12)", PCT),
            (16, "Volatility", "=SQRT(SUMPRODUCT({c}5:{c}12,MMULT(Inputs!$C$10:$J$17,{c}5:{c}12)))", PCT),
            (17, "Sharpe ratio", "=({c}15-Inputs!$C$7)/{c}16", NUM4),
            (19, "Monthly VaR 95%, historical", "=-PERCENTILE.INC(Returns!{r}${a}:{r}${b},0.05)", PCT),
            (20, "Monthly CVaR 95%, historical", "=-AVERAGEIF(Returns!{r}${a}:{r}${b},\"<=\"&PERCENTILE.INC(Returns!{r}${a}:{r}${b},0.05))", PCT),
            (21, "Monthly VaR 95%, normal", "=-(AVERAGE(Returns!{r}${a}:{r}${b})+NORM.S.INV(0.05)*STDEV.S(Returns!{r}${a}:{r}${b}))", PCT),
            (22, "Monthly CVaR 95%, normal", "=-(AVERAGE(Returns!{r}${a}:{r}${b})-STDEV.S(Returns!{r}${a}:{r}${b})*NORM.S.DIST(NORM.S.INV(0.95),FALSE)/0.05)", PCT),
            (23, "Monthly VaR 99%, historical", "=-PERCENTILE.INC(Returns!{r}${a}:{r}${b},0.01)", PCT),
            (24, "Monthly CVaR 99%, historical", "=-AVERAGEIF(Returns!{r}${a}:{r}${b},\"<=\"&PERCENTILE.INC(Returns!{r}${a}:{r}${b},0.01))", PCT)]
    for row, lab, f, fmt in rows:
        Pf.cell(row, 2, lab).font = BOLD if row in (15, 16, 17) else Font()
        for p in range(P):
            c = Pf.cell(row, 3 + p, f.format(c=L(3 + p), r=L(11 + p), a=first, b=last))
            c.number_format = fmt
    # page figures
    tail = run_js([dict(base, weights=[list(map(float, w)) for _, w in ports], sims=200, years=1, seed=1)])[0]["tail"]
    Pf["B27"] = "Page (JavaScript) figures"
    Pf["B27"].font = BOLD
    page_rows = [(28, "Expected return", lambda p: float(np.dot(ports[p][1], opt["mu"])), 15),
                 (29, "Volatility", None, 16), (30, "Sharpe ratio", None, 17),
                 (31, "Monthly VaR 95%, historical", lambda p: tail[p]["p95"]["hVaR"], 19),
                 (32, "Monthly CVaR 95%, historical", lambda p: tail[p]["p95"]["hCVaR"], 20),
                 (33, "Monthly VaR 95%, normal", lambda p: tail[p]["p95"]["pVaR"], 21),
                 (34, "Monthly CVaR 95%, normal", lambda p: tail[p]["p95"]["pCVaR"], 22),
                 (35, "Monthly VaR 99%, historical", lambda p: tail[p]["p99"]["hVaR"], 23),
                 (36, "Monthly CVaR 99%, historical", lambda p: tail[p]["p99"]["hCVaR"], 24)]
    page_meas = [None, opt["minVol"], opt["maxSharpe"], opt["target"], opt["limited"]]
    S = np.array(opt["S"])
    for row, lab, fn, src in page_rows:
        Pf.cell(row, 2, lab)
        for p in range(P):
            w = np.array(ports[p][1])
            if lab == "Volatility":
                v = page_meas[p]["vol"] if page_meas[p] else float(np.sqrt(w @ S @ w))
            elif lab == "Sharpe ratio":
                v = page_meas[p]["sharpe"] if page_meas[p] else float((w @ np.array(opt["mu"]) - opt["rf"]) / np.sqrt(w @ S @ w))
            else:
                v = fn(p)
            c = Pf.cell(row, 3 + p, v)
            c.font, c.number_format = INPUT, (NUM4 if lab == "Sharpe ratio" else PCT4)
    Pf["B38"] = "Largest gap, Excel against the page"
    Pf["C38"] = "=SUMPRODUCT(MAX(ABS(C15:G17-C28:G30)))+SUMPRODUCT(MAX(ABS(C19:G24-C31:G36)))"
    Pf["C38"].number_format = "0.0E+00"
    Pf["B39"] = "Everything ties (gap under 1e-9)"
    Pf["C39"] = "=C38<1E-9"
    Pf["C39"].fill = OKF
    Pf["B41"] = "Target volatility hit"
    Pf["C41"] = f"=ABS(F16-{TV})<1E-9"
    Pf["C41"].fill = OKF
    Pf["B42"] = "Limits respected (no weight above 25%)"
    Pf["C42"] = f"=MAX(G5:G12)<={CAP}+1E-12"
    Pf["C42"].fill = OKF
    Pf.column_dimensions["B"].width = 34
    for c in range(3, 8):
        Pf.column_dimensions[L(c)].width = 18

    # ---------------- Optimality ----------------
    O = wb.create_sheet("Optimality")
    O["A1"] = "Optimality: the first order (KKT) conditions, holding by holding"
    O["A1"].font = BOLD
    O["A2"] = ("Max Sharpe: excess return minus lambda x marginal risk, with lambda = (portfolio return - T bills) / variance, is the same for "
               "every holding the optimiser buys, no higher for holdings left out and no lower for holdings at the cap.")
    O["A3"] = ("Min volatility: marginal risk minus the portfolio variance is the same for every held holding and no lower for holdings left out. "
               "Without binding limits the common value is zero.")
    for c in ("A2", "A3"):
        O[c].font = NOTE
    blocks = [("Best risk adjusted (max Sharpe)", "E", 1.0, "sharpe", 5), ("Best within 25% limits", "G", CAP, "sharpe", 18),
              ("Lowest volatility", "D", 1.0, "minvol", 31)]
    for title, col, cap, kind, top in blocks:
        O.cell(top, 1, title).font = BOLD
        head(O, top + 1, ["Holding", "Weight", "Marginal risk (S w)", "Excess return", "Condition value", "Status", "Holds"])
        O.cell(top, 4, "lambda")
        if kind == "sharpe":
            O.cell(top, 5, f"=(Portfolios!{col}15-Inputs!$C$7)/Portfolios!{col}16^2").number_format = NUM4
        else:
            O.cell(top, 5, f"=Portfolios!{col}16^2").number_format = "0.000000"
        O.cell(top, 6, "common value")
        O.cell(top, 7, f'=AVERAGEIF(F{top + 2}:F{top + 1 + n},"Held",E{top + 2}:E{top + 1 + n})').number_format = "0.0E+00"
        for i in range(n):
            r = top + 2 + i
            O.cell(r, 1, labels[KEYS[i]])
            O.cell(r, 2, f"=Portfolios!{col}{5 + i}").number_format = PCT
            O.cell(r, 3, f"=MMULT(Inputs!$C${10 + i}:$J${10 + i},Portfolios!{col}$5:{col}$12)").number_format = "0.000000"
            O.cell(r, 4, f"=INDEX(Inputs!$C$4:$J$4,{i + 1})-Inputs!$C$7").number_format = PCT
            k = f"$G${top}"
            if kind == "sharpe":
                O.cell(r, 5, f"=D{r}-$E${top}*C{r}").number_format = "0.0E+00"
                hold = f'=IF(F{r}="Held",ABS(E{r}-{k})<1E-7,IF(F{r}="Not held",E{r}<={k}+1E-7,E{r}>={k}-1E-7))'
            else:
                O.cell(r, 5, f"=C{r}-$E${top}").number_format = "0.0E+00"
                hold = f'=IF(F{r}="Held",ABS(E{r}-{k})<1E-9,E{r}>={k}-1E-9)'
            O.cell(r, 6, f'=IF(B{r}<1E-7,"Not held",IF(B{r}>{cap}-1E-7,"At cap","Held"))')
            c = O.cell(r, 7, hold)
            c.fill = OKF
    O["A44"] = "All conditions hold"
    O["A44"].font = BOLD
    O["G44"] = "=AND(G7:G14,G20:G27,G33:G40)"
    O["G44"].fill = OKF
    O.column_dimensions["A"].width = 30
    for c in range(2, 8):
        O.column_dimensions[L(c)].width = 18

    # ---------------- Closed form ----------------
    C = wb.create_sheet("Closed form")
    C["A1"] = "Unconstrained minimum variance portfolio: w = inverse(S) 1 / (1' inverse(S) 1)"
    C["A1"].font = BOLD
    C["A2"] = "With no limits the optimum has a formula, so it tests the page's solver (run with limits of -1,000% and +1,000%)."
    C["A2"].font = NOTE
    head(C, 4, ["Holding", "inverse(S) 1", "Weight (Excel)", "Page solver", "Gap"])
    for i in range(n):
        C.cell(5 + i, 1, labels[KEYS[i]])
        C.cell(15 + i, 2, 1)
        C.cell(5 + i, 3, f"=B{5 + i}/SUM($B$5:$B$12)").number_format = PCT4
        c = C.cell(5 + i, 4, opt["gmv"][i])
        c.font, c.number_format = INPUT, PCT4
        C.cell(5 + i, 5, f"=ABS(C{5 + i}-D{5 + i})").number_format = "0.0E+00"
    C["B5"] = ArrayFormula("B5:B12", "=MMULT(MINVERSE(Inputs!C10:J17),B15:B22)")
    C["A15"] = "Vector of ones"
    C["A14"] = "Ties (largest gap under 1e-9)"
    C["C14"] = "=MAX(E5:E12)<1E-9"
    C["C14"].fill = OKF
    C.column_dimensions["A"].width = 30
    for c in range(2, 6):
        C.column_dimensions[L(c)].width = 16

    # ---------------- Annual growth ----------------
    G = wb.create_sheet("Annual growth")
    G["A1"] = "Growth of each holding in each backtest year: EXP(SUM(LN(1 + r))) over the year's months"
    G["A1"].font = BOLD
    bt_first = bt["first"]
    years = sorted({months[t].year for t in range(bt_first, T)})
    head(G, 3, ["Year", "Months"] + [labels[k] for k in KEYS])
    for y_i, y in enumerate(years):
        r = 4 + y_i
        idx = [t for t in range(bt_first, T) if months[t].year == y]
        a, b = first + idx[0], first + idx[-1]
        G.cell(r, 1, y)
        G.cell(r, 2, len(idx))
        for j in range(n):
            col = L(2 + j)
            G.cell(r, 3 + j, f"=EXP(SUMPRODUCT(LN(1+Returns!{col}{a}:{col}{b})))").number_format = "0.0000"

    # ---------------- Backtest ----------------
    B = wb.create_sheet("Backtest")
    B["A1"] = "Walk forward backtest accounting, rebuilt from the page's January weights"
    B["A1"].font = BOLD
    B["A2"] = ("Each January the strategy trades from last year's drifted weights to new weights and pays the trading cost on the value traded; "
               "within the year the weights drift, so the year's growth is SUMPRODUCT(weights, each holding's growth).")
    B["A2"].font = NOTE
    B["A3"], B["B3"] = "Trading cost (basis points)", BPS
    B["B3"].font = INPUT
    names = {"current": "Your portfolio (fixed weights)", "maxSharpe": "Best risk adjusted (max Sharpe)", "limited": "Best within 25% limits"}
    top = 6
    summary = []
    Y = len(years)
    for s in bt["out"]:
        B.cell(top, 1, names[s["key"]]).font = BOLD
        head(B, top + 1, ["Year"] + [labels[k] for k in KEYS] + ["Growth", "Traded", "Cost", "Net growth", "Wealth"] + [f"Drift {labels[k]}" for k in KEYS])
        for y_i, y in enumerate(years):
            r = top + 2 + y_i
            g = 4 + y_i
            B.cell(r, 1, y)
            for j in range(n):
                c = B.cell(r, 2 + j, float(s["weights"][y_i][j]))
                c.font, c.number_format = INPUT, PCT
            B.cell(r, 10, f"=SUMPRODUCT(B{r}:I{r},'Annual growth'!C{g}:J{g})-1").number_format = PCT
            if y_i == 0:
                B.cell(r, 11, 0).number_format = PCT
            else:
                B.cell(r, 11, f"=SUMPRODUCT(ABS(B{r}:I{r}-P{r - 1}:W{r - 1}))").number_format = PCT
            B.cell(r, 12, f"=K{r}*$B$3/10000").number_format = "0.000%"
            B.cell(r, 13, f"=(1-L{r})*(1+J{r})").number_format = "0.0000"
            B.cell(r, 14, f"=M{r}" if y_i == 0 else f"=N{r - 1}*M{r}").number_format = "0.0000"
            for j in range(n):
                B.cell(r, 16 + j, f"={L(2 + j)}{r}*'Annual growth'!{L(3 + j)}{g}/(1+J{r})").number_format = PCT
        end = top + 1 + Y
        r = end + 1
        B.cell(r, 1, "Return a year (CAGR)").font = BOLD
        B.cell(r, 14, f"=N{end}^(12/SUM('Annual growth'!B4:B{3 + Y}))-1").number_format = PCT4
        B.cell(r + 1, 1, "Page (JavaScript)")
        c = B.cell(r + 1, 14, s["cagr"])
        c.font, c.number_format = INPUT, PCT4
        B.cell(r + 2, 1, "Ties (gap under 1e-10)")
        B.cell(r + 2, 14, f"=ABS(N{r}-N{r + 1})<1E-10").fill = OKF
        summary.append(f"N{r + 2}")
        top = r + 5
    B.cell(top, 1, "All three strategies tie").font = BOLD
    B.cell(top, 14, "=AND(" + ",".join(summary) + ")").fill = OKF
    B.column_dimensions["A"].width = 30
    for c in range(2, 24):
        B.column_dimensions[L(c)].width = 12
    B.freeze_panes = "B6"

    # Functions added in Excel 2010 are stored with the _xlfn. prefix in the file format.
    for sheet in wb.worksheets:
        for row in sheet.iter_rows():
            for c in row:
                if isinstance(c.value, str) and c.value.startswith("="):
                    c.value = prefix(c.value)
    C["B5"] = ArrayFormula("B5:B12", "=MMULT(MINVERSE(Inputs!C10:J17),B15:B22)")
    OUT.parent.mkdir(exist_ok=True)
    wb.save(OUT)
    # Save once through LibreOffice so the file carries calculated values (previews show numbers, not blanks).
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if soffice:
        tmp = Path(tempfile.mkdtemp())
        subprocess.run([soffice, "--headless", "--calc", "--convert-to", "xlsx", "--outdir", str(tmp), str(OUT)], check=True, capture_output=True)
        shutil.copy(tmp / OUT.name, OUT)
    print(f"Wrote {OUT.relative_to(HERE)} ({OUT.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
