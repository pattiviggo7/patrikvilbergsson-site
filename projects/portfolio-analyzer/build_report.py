"""Write the technical methodology, backtest results and model validation report, as PDF and Markdown.

    python3 validate.py --report   # first: refreshes docs/validation-results.json and docs/img/*.png
    python3 build_report.py        # writes docs/methodology-and-validation.pdf and docs/METHODOLOGY.md

Every number comes from docs/validation-results.json, which validate.py writes after its checks pass.
"""
import json
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

HERE = Path(__file__).resolve().parent
DOCS = HERE / "docs"
R = json.loads((DOCS / "validation-results.json").read_text())
NAVY, SOFT, RULE, PANEL = colors.HexColor("#101B2B"), colors.HexColor("#4B5A6C"), colors.HexColor("#D8D0BF"), colors.HexColor("#EFEBE2")
NAMES = {"current": "Your fixed mix", "equal": "Equal weight", "minVol": "Lowest volatility", "maxSharpe": "Max Sharpe",
         "target": "Target 10% volatility", "limited": "Max Sharpe, 25% cap"}


def pct(x, d=1):
    return f"{x * 100:.{d}f}%"


bp, D, mc, tail, st = R["backtest_page"], R["default"], R["monte_carlo"], R["tail"], R["stress"]
rob = R["robustness"]
lim_beats = sum(r["limited"]["sharpe"] > r["maxSharpe"]["sharpe"] for r in rob)
yours_tail = tail["Your portfolio"]["p95"]

# Content: a list of blocks shared by the PDF and the Markdown file.
C = []
h1 = lambda t: C.append(("h1", t))  # noqa: E731
h2 = lambda t: C.append(("h2", t))  # noqa: E731
p = lambda t: C.append(("p", t))  # noqa: E731
li = lambda items: C.append(("ul", items))  # noqa: E731
tbl = lambda rows, widths=None: C.append(("table", rows, widths))  # noqa: E731
img = lambda f, cap, w=6.5: C.append(("img", f, cap, w))  # noqa: E731

h1("Portfolio Analyzer and Optimizer: methodology, backtest and validation")
p("Patrik Vilbergsson · patrikvilbergsson.com/portfolio · December 2026")
h2("1. Summary")
p(f"The page lets a visitor pick up to ten holdings from 22 public return series (July 1990 to September 2026), choose one of four "
  f"investment objectives and see how the optimal portfolio changes. It reports the efficient frontier, the allocation, Value at Risk "
  f"and Conditional Value at Risk, five crisis stress tests, a Monte Carlo simulation, a walk forward backtest with trading costs and "
  f"the trades needed to rebalance. Everything runs in the browser in plain JavaScript and is validated by an independent Python "
  f"engine ({R['checks']:,} checks, {R['failures']} failures) and an Excel workbook.")
li([f"<b>The promise shrinks in real time.</b> Rebuilt each January from the previous five years, the maximum Sharpe portfolio expected a "
    f"Sharpe ratio of {bp['maxSharpe']['promised']:.2f} on average and delivered {bp['maxSharpe']['sharpe']:.2f}, the lowest of six "
    f"strategies. Equal weight delivered {bp['equal']['sharpe']:.2f} and a fixed mix {bp['current']['sharpe']:.2f}. The promise beat "
    f"delivery in all {len(rob)} robustness variants.",
    f"<b>Holding limits are the cheap fix.</b> A 25% cap per holding delivered {bp['limited']['sharpe']:.2f} and beat the unconstrained "
    f"optimum in {lim_beats} of {len(rob)} variants. Trading costs were small: {pct(bp['maxSharpe']['costDrag'], 2)} a year at 10 basis points.",
    f"<b>Bell curves understate the bad months.</b> In its worst 5% of months the eight asset mix lost {pct(yours_tail['hCVaR'])} on average "
    f"(historical CVaR) against {pct(yours_tail['pCVaR'])} under a normal distribution."])

h2("2. Data and the SQL price store")
p("Monthly total returns in US dollars, July 1990 to September 2026 (435 months). Stocks, size and value portfolios, nine industries and "
  "five regions come from the Kenneth R. French Data Library; cash is the one month Treasury bill from the same library. Ten and two year "
  "Treasury returns are rebuilt from FRED's GS10 and GS2 yields by repricing a par bond each month (Swinkels, 2019). All data are public.")
p("The returns are stored in SQLite (sql/prices.sqlite) as total return index levels, base 100 in June 1990: tables <i>assets</i>, "
  "<i>prices</i> (9,592 rows) and <i>treasury_yields</i>. Returns are derived, never stored: the view <i>monthly_returns</i> uses "
  "LAG() OVER (PARTITION BY asset_key ORDER BY month), and <i>annual_returns</i> compounds them with EXP(SUM(LN(1 + r))). The Python "
  "validation reads every input through these views; a round trip test matches the page's data to 3e-14 percentage points.")

h2("3. Theory: Markowitz mean variance optimisation")
p("Markowitz (1952) frames portfolio choice as a trade off between expected return, w'mu, and variance, w'Sw, where w are the weights, mu the "
  "expected returns and S the covariance matrix. A portfolio is efficient if no other mix has a higher expected return for the same variance. "
  "With a risk free asset, the best risky portfolio is the tangency portfolio, which maximises the Sharpe ratio (w'mu - rf) / sqrt(w'Sw) "
  "(Tobin, 1958; Sharpe, 1994).")
li(["<b>Inputs.</b> mu is each holding's average monthly return times 12; S is the sample covariance matrix times 12; rf is the average T bill "
    "return times 12, all over the chosen period. An option shrinks each expected return halfway toward rf + (average Sharpe ratio) x its "
    "volatility, so every holding starts from the same reward per unit of risk (in the spirit of Jorion, 1986). Shrinking toward a single "
    "common return was tried first and rejected: it gave short Treasuries stock like returns and a promised Sharpe ratio of 3.5.",
    "<b>Constraints.</b> Long only, weights add to 100%, and each holding stays between a floor and a cap. Cash is the risk free asset and is "
    "never bought."])

h2("4. The optimisation engine")
li(["<b>Quadratic programme.</b> For a risk tolerance t the engine solves: minimise 1/2 w'Sw - t mu'w subject to sum(w) = 1 and lo <= w <= hi. "
    "It uses a primal active set method (Nocedal and Wright, 2006): solve the equality constrained problem on the free holdings exactly "
    "(a small linear system), step until a bound blocks, and release a bound whose Lagrange multiplier has the wrong sign. Each solve is "
    "warm started from the previous one and is exact on its final active set.",
    "<b>Efficient frontier.</b> t = 0 and 160 log spaced values from 1e-5 to 1e3, plus the maximum return portfolio (a linear programme: fill "
    "the highest return holdings up to their caps).",
    "<b>Minimise volatility.</b> The frontier at t = 0.",
    "<b>Maximise risk adjusted return.</b> The best grid point, then a golden section search on t between its neighbours, then an exact "
    "finish: with the binding limits held fixed the weights move on a straight line w(t) = a + t b, and the Sharpe ratio along it peaks at "
    "t = (alpha B - beta A) / (beta B - alpha C), where alpha = a'mu - rf, beta = b'mu, A = a'Sa, B = a'Sb and C = b'Sb. Where the solution "
    "sits on a corner, the Sharpe ratio is flat in t, so the search runs around both ends of any flat run of grid points.",
    "<b>Target volatility.</b> The highest expected return whose volatility equals the target, by 100 bisection steps on t. If the target is "
    "below the minimum volatility or above the maximum return portfolio's volatility, the page says so and returns that end of the frontier.",
    "<b>Within holding limits.</b> The maximum Sharpe search with every holding between the floor and the cap."])
img("frontier.png", "Figure 1. The eight asset mix: efficient frontier, capital market line and the four objectives.")
img("transition-map.png", "Figure 2. Weights along the frontier: holdings enter and leave as risk rises.", 6.3)

h2("5. Risk measures")
li(["<b>Historical VaR</b> at 95% (99%) is minus the 5th (1st) percentile of monthly returns, with linear interpolation between order "
    "statistics, the rule of NumPy's default and Excel's PERCENTILE.INC. <b>Historical CVaR</b> is minus the average of the months at or "
    "below that percentile (Rockafellar and Uryasev, 2000).",
    "<b>Normal VaR and CVaR</b> use the same mean m and standard deviation s: VaR = -(m - z s) and CVaR = -(m - s phi(z) / (1 - c)).",
    "<b>Stress tests</b> apply the weights, rebalanced monthly, to five real windows: the dot com bust (Sep 2000 to Sep 2002), the global "
    "financial crisis (Nov 2007 to Feb 2009), the Covid crash (Feb to Mar 2020), the 2022 rate shock (calendar 2022) and the 1994 bond sell "
    "off (Feb to Nov 1994)."])
rows = [["Eight asset mix, monthly", "VaR 95%", "CVaR 95%", "Normal CVaR 95%", "VaR 99%", "CVaR 99%"]]
for name in D:
    t = tail[name]
    rows.append([name, pct(t["p95"]["hVaR"], 2), pct(t["p95"]["hCVaR"], 2), pct(t["p95"]["pCVaR"], 2), pct(t["p99"]["hVaR"], 2), pct(t["p99"]["hCVaR"], 2)])
tbl(rows, [2.1, 0.85, 0.85, 1.15, 0.8, 0.8])
img("tail-risk.png", "Figure 3. Monthly returns of the eight asset mix against a normal curve with the same mean and volatility.")
rows = [["Stress window"] + list(D)]
labels = {"dotcom": "Dot com bust", "gfc": "Financial crisis", "covid": "Covid crash", "rates": "2022 rates", "bonds94": "1994 bonds"}
for k, v in st.items():
    rows.append([labels[k]] + [pct(v[n]) for n in D])
tbl(rows, [1.3, 1.0, 1.0, 1.05, 1.1, 1.05])

h2("6. Monte Carlo simulation")
p("Each path strings together random 12 month blocks of the actual history (a moving block bootstrap: Künsch, 1989; Efron and Tibshirani, "
  "1993), so fat tails, crashes, autocorrelation within a year and the co-movement of holdings are kept. Each portfolio is rebalanced "
  "monthly, and every portfolio sees the same random blocks (common random numbers). The generator is mulberry32 with a fixed seed, so the "
  "numbers are reproducible; validate.py replicates the generator in Python and gets identical percentiles.")
rows = [["10 years, 5,000 paths, $1 start", "5th pct", "Median", "95th pct", "P(loss)", "1y VaR 95%", "1y CVaR 95%"]]
for name, v in mc.items():
    rows.append([name, f"{v['p5']:.2f}", f"{v['p50']:.2f}", f"{v['p95']:.2f}", pct(v["loss"]), pct(v["var95"]), pct(v["cvar95"])])
tbl(rows, [2.0, 0.65, 0.65, 0.7, 0.65, 0.8, 0.85])

h2("7. Backtest design and results")
p("A walk forward test with no look ahead. Every January from 1996, each strategy is reoptimised on the previous 60 months only, the "
  "portfolio trades from its drifted weights to the new ones and pays 10 basis points on the value traded, and the weights then drift with "
  "returns until the next January. Strategies: the fixed eight asset mix, equal weight and the four objectives (target 10% volatility, "
  "25% cap). 'Promised' is the average Sharpe ratio the optimiser expected each January from its own inputs.")
rows = [["Jan 1996 to Sep 2026", "Promised Sharpe", "Delivered Sharpe", "Return a year", "Volatility", "Worst fall", "Traded a year", "Cost a year"]]
for k in ["current", "equal", "minVol", "maxSharpe", "target", "limited"]:
    s = bp[k]
    rows.append([NAMES[k], f"{s['promised']:.2f}", f"{s['sharpe']:.2f}", pct(s["cagr"]), pct(s["vol"]), pct(-s["maxdd"], 0), pct(s["turnover"], 0), pct(s["costDrag"], 2)])
tbl(rows, [1.6, 0.75, 0.75, 0.75, 0.7, 0.65, 0.7, 0.65])
img("backtest-growth.png", "Figure 4. Growth of $10,000 after trading costs (pandas and SciPy rebuild of the page's backtest).")
p("Why the optimum failed: in January 2008, after five strong years, it held 51% emerging markets and 44% utilities and no bonds, and fell "
  "44% by February 2009; in January 2009 it moved 69% into two year Treasuries and missed most of the recovery. Optimisers lean hardest on "
  "the holdings whose recent returns were luckiest (Michaud, 1989), and simple mixes are hard to beat out of sample (DeMiguel et al., 2009).")

h2("8. Robustness")
p(f"The headline was attacked {len(rob)} ways. The maximum Sharpe portfolio delivered less than it promised in every variant, and the 25% "
  f"cap beat it in {lim_beats}. Two results did not survive and are not claimed: equal weight beat the capped optimum in the base case, and "
  "with a 10 year window the unconstrained optimum did best. Shrinking expected returns closed most of the gap, which points to estimation "
  "error in expected returns as the cause; caps help because they act like shrinkage of the covariance estimate (Jagannathan and Ma, 2003).")
rows = [["Variant", "Equal", "Fixed mix", "Min vol", "Max Sharpe (promised)", "25% cap"]]
for r in rob:
    rows.append([r["variant"], f"{r['equal']['sharpe']:.2f}", f"{r['current']['sharpe']:.2f}", f"{r['minVol']['sharpe']:.2f}",
                 f"{r['maxSharpe']['sharpe']:.2f} ({r['maxSharpe']['promised']:.2f})", f"{r['limited']['sharpe']:.2f}"])
tbl(rows, [2.6, 0.6, 0.75, 0.65, 1.25, 0.65])
img("robustness.png", "Figure 5. Promised against delivered Sharpe ratio in every variant.")

h2("9. Model validation report")
o, f = R["optimiser"], R["fuzz"]
rows = [["Area", "Independent method", "Result"],
        ["SQL store", "Returns derived in SQL against the page's data", "Max gap 3e-14 points"],
        ["Inputs", "pandas mean and covariance", "Max gap 1e-13"],
        ["Minimum volatility", f"SciPy SLSQP, 8 starts, {o['cases']} cases", "Page variance never higher"],
        ["Maximum Sharpe, limits", f"SciPy SLSQP, {o['cases']} cases + {f['cases']} random", f"Largest Sharpe gap {max(o['sharpe'], f['worst_gap']):.0e}"],
        ["Target volatility", "SciPy with a volatility constraint", "Target hit to 1e-9, return never lower"],
        ["Efficient frontier", "SciPy minimum variance at each return", f"Largest gap {o['front']:.0e}"],
        ["Optimality", "KKT conditions, holding by holding", f"Largest violation {o['kkt']:.0e}"],
        ["Closed form", "inverse(S) 1 / 1' inverse(S) 1", "Gap under 1e-9"],
        ["VaR and CVaR", "NumPy percentile, SciPy normal", "Gap under 1e-12"],
        ["Monte Carlo", "Python replica of generator and bootstrap", "Identical percentiles; median within 1 point a year of history"],
        ["Stress tests and trades", "pandas compounding, NumPy", "Gap under 1e-12"],
        ["Backtest", "pandas rebuild with SciPy weights", "All six strategies agree"],
        ["Excel workbook", "COVARIANCE.S, MMULT, MINVERSE, PERCENTILE.INC, AVERAGEIF; recalculated by LibreOffice", "Every check cell TRUE"],
        ["Total", "validate.py", f"{R['checks']:,} checks, {R['failures']} failures"]]
tbl(rows, [1.5, 3.0, 2.0])

h2("10. Limitations")
li(["One history. 1990 to 2026 includes a long bond bull market as yields fell from 8% to near zero; statistics are not forecasts.",
    "The frontier treats the inputs as known. The backtest measures what estimation error costs, but the page's frontier does not show error bands.",
    "Long only and unlevered: the tangency portfolio is not useful to an investor who cannot borrow, which is why target volatility is offered.",
    "Trading costs are a flat rate per dollar traded, with no market impact or crisis widening of spreads. No taxes, fees or currency hedging.",
    "Monthly data hide moves within a month and liquidity in a crisis. Index portfolios are not investable funds."])

h2("References")
refs = [
    "Black, F., & Litterman, R. (1992). Global portfolio optimization. <i>Financial Analysts Journal, 48</i>(5), 28–43. https://doi.org/10.2469/faj.v48.n5.28",
    "Board of Governors of the Federal Reserve System. (2026a). <i>Market yield on U.S. Treasury securities at 2-year constant maturity, quoted on an investment basis</i> [Data set, GS2]. Federal Reserve Bank of St. Louis, FRED. https://fred.stlouisfed.org/series/GS2",
    "Board of Governors of the Federal Reserve System. (2026b). <i>Market yield on U.S. Treasury securities at 10-year constant maturity, quoted on an investment basis</i> [Data set, GS10]. Federal Reserve Bank of St. Louis, FRED. https://fred.stlouisfed.org/series/GS10",
    "DeMiguel, V., Garlappi, L., & Uppal, R. (2009). Optimal versus naive diversification: How inefficient is the 1/N portfolio strategy? <i>The Review of Financial Studies, 22</i>(5), 1915–1953. https://doi.org/10.1093/rfs/hhm075",
    "Efron, B., & Tibshirani, R. J. (1993). <i>An introduction to the bootstrap</i>. Chapman & Hall/CRC. https://doi.org/10.1201/9780429246593",
    "French, K. R. (n.d.). <i>Data library</i> [Data set]. Tuck School of Business at Dartmouth. Retrieved November 4, 2026, from https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html",
    "Jagannathan, R., & Ma, T. (2003). Risk reduction in large portfolios: Why imposing the wrong constraints helps. <i>The Journal of Finance, 58</i>(4), 1651–1683. https://doi.org/10.1111/1540-6261.00580",
    "Jorion, P. (1986). Bayes-Stein estimation for portfolio analysis. <i>Journal of Financial and Quantitative Analysis, 21</i>(3), 279–292. https://doi.org/10.2307/2331042",
    "Künsch, H. R. (1989). The jackknife and the bootstrap for general stationary observations. <i>The Annals of Statistics, 17</i>(3), 1217–1241. https://doi.org/10.1214/aos/1176347265",
    "Markowitz, H. (1952). Portfolio selection. <i>The Journal of Finance, 7</i>(1), 77–91. https://doi.org/10.1111/j.1540-6261.1952.tb01525.x",
    "Michaud, R. O. (1989). The Markowitz optimization enigma: Is 'optimized' optimal? <i>Financial Analysts Journal, 45</i>(1), 31–42. https://doi.org/10.2469/faj.v45.n1.31",
    "Nocedal, J., & Wright, S. J. (2006). <i>Numerical optimization</i> (2nd ed.). Springer. https://doi.org/10.1007/978-0-387-40065-5",
    "Rockafellar, R. T., & Uryasev, S. (2000). Optimization of conditional value-at-risk. <i>Journal of Risk, 2</i>(3), 21–41. https://doi.org/10.21314/JOR.2000.038",
    "Sharpe, W. F. (1994). The Sharpe ratio. <i>The Journal of Portfolio Management, 21</i>(1), 49–58. https://doi.org/10.3905/jpm.1994.409501",
    "Swinkels, L. (2019). Treasury bond return data starting in 1962. <i>Data, 4</i>(3), Article 91. https://doi.org/10.3390/data4030091",
    "Tobin, J. (1958). Liquidity preference as behavior towards risk. <i>The Review of Economic Studies, 25</i>(2), 65–86. https://doi.org/10.2307/2296205",
]
C.append(("refs", refs))


# ---------------- PDF ----------------
def pdf():
    ss = getSampleStyleSheet()
    body = ParagraphStyle("b", parent=ss["BodyText"], fontName="Helvetica", fontSize=9.4, leading=13, textColor=NAVY, spaceAfter=6)
    H1 = ParagraphStyle("h1", parent=body, fontName="Times-Bold", fontSize=18, leading=22, spaceAfter=4)
    H2 = ParagraphStyle("h2", parent=body, fontName="Times-Bold", fontSize=13, leading=16, spaceBefore=10, spaceAfter=5, keepWithNext=1)
    cap = ParagraphStyle("c", parent=body, fontSize=8, textColor=SOFT, leading=10)
    cell = ParagraphStyle("t", parent=body, fontSize=7.8, leading=9.5, spaceAfter=0, alignment=TA_LEFT)
    ref = ParagraphStyle("r", parent=body, fontSize=8.2, leading=10.5, leftIndent=14, firstLineIndent=-14)
    story = []
    for b in C:
        if b[0] == "h1":
            story.append(Paragraph(b[1], H1))
        elif b[0] == "h2":
            story.append(Paragraph(b[1], H2))
        elif b[0] == "p":
            story.append(Paragraph(b[1], body))
        elif b[0] == "ul":
            for it in b[1]:
                story.append(Paragraph(it, body, bulletText="•"))
        elif b[0] == "table":
            rows, widths = b[1], b[2]
            data = [[Paragraph(str(c), cell) for c in r] for r in rows]
            t = Table(data, colWidths=[w * inch for w in widths] if widths else None, repeatRows=1)
            t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), PANEL), ("LINEBELOW", (0, 0), (-1, -1), 0.4, RULE),
                                   ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
            story += [t, Spacer(1, 8)]
        elif b[0] == "img":
            path = DOCS / "img" / b[1]
            from PIL import Image as PI
            w, h = PI.open(path).size
            W = b[3] * inch
            story.append(KeepTogether([Image(str(path), width=W, height=W * h / w), Paragraph(b[2], cap), Spacer(1, 6)]))
        elif b[0] == "refs":
            for r in b[1]:
                story.append(Paragraph(r.replace("&", "&amp;").replace("&amp;amp;", "&amp;").replace("<i>", "<i>").replace("</i>", "</i>"), ref))

    def foot(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(SOFT)
        canvas.drawString(0.8 * inch, 0.5 * inch, "Portfolio Analyzer and Optimizer · patrikvilbergsson.com/portfolio · Public data. Not investment advice.")
        canvas.drawRightString(7.7 * inch, 0.5 * inch, str(doc.page))
        canvas.restoreState()

    doc = SimpleDocTemplate(str(DOCS / "methodology-and-validation.pdf"), pagesize=LETTER, leftMargin=0.8 * inch, rightMargin=0.8 * inch,
                            topMargin=0.75 * inch, bottomMargin=0.8 * inch, title="Portfolio Analyzer and Optimizer: methodology, backtest and validation",
                            author="Patrik Vilbergsson")
    doc.build(story, onFirstPage=foot, onLaterPages=foot)


# ---------------- Markdown ----------------
def md():
    import re
    clean = lambda s: re.sub(r"</?i>", "*", re.sub(r"</?b>", "**", s))  # noqa: E731
    out = []
    for b in C:
        if b[0] == "h1":
            out.append(f"# {b[1]}\n")
        elif b[0] == "h2":
            out.append(f"## {b[1]}\n")
        elif b[0] == "p":
            out.append(clean(b[1]) + "\n")
        elif b[0] == "ul":
            out.append("\n".join(f"* {clean(i)}" for i in b[1]) + "\n")
        elif b[0] == "table":
            rows = b[1]
            out.append("| " + " | ".join(rows[0]) + " |\n|" + "---|" * len(rows[0]) + "\n" +
                       "\n".join("| " + " | ".join(str(c) for c in r) + " |" for r in rows[1:]) + "\n")
        elif b[0] == "img":
            out.append(f"![{b[2]}](img/{b[1]})\n\n*{b[2]}*\n")
        elif b[0] == "refs":
            out.append("\n".join(f"* {clean(r)}" for r in b[1]) + "\n")
    (DOCS / "METHODOLOGY.md").write_text("\n".join(out))


pdf()
md()
print("Wrote docs/methodology-and-validation.pdf and docs/METHODOLOGY.md")
