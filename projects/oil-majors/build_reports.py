"""The three company reports as PDFs (docs/*-research-report.pdf): an initiation style report in the site's own design.

    python3 projects/oil-majors/build_reports.py

The sections follow what the CFA Institute asks of an equity research report: summary, business, industry and competition,
financial analysis, valuation by more than one method, quantified risks, governance and sustainability. Same content and charts
as the pages (content.py), same number trace: every figure goes through Doc and is registered in out/*.numbers.json."""
import base64, importlib.util, json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import charts as CH  # noqa: E402
import content as K  # noqa: E402
import model as M  # noqa: E402

_s = importlib.util.spec_from_file_location("er_lib", os.path.join(REPO, "projects", "equity-research", "reports", "lib.py"))
L = importlib.util.module_from_spec(_s)
_s.loader.exec_module(L)
esc = L.esc

CSS = """
@font-face{font-family:Display;src:url('file://%(f)s/newsreader-display.woff2')}
@font-face{font-family:Sans;src:url('file://%(f)s/hanken-grotesk.woff2');font-weight:100 900}
@page{size:Letter;margin:0.62in 0.7in 0.7in}
:root{--ink:#111714;--ink-soft:#4C544E;--forest:#12291F;--accent:#1B4030;--blue:#8A661F;--rule:#D8D0BF;--band:#F4EEE2;--paper:#fff}
*{box-sizing:border-box}
body{font:9.4pt/1.46 Sans,Arial,sans-serif;color:var(--ink);margin:0}
h1,h2,h3{font-family:Display,Georgia,serif;font-weight:500;margin:0}
h1{font-size:25pt;line-height:1.08;letter-spacing:-.01em;margin:5pt 0 8pt}
h2{font-size:17pt;margin:0 0 7pt;padding-top:5pt;border-top:1.2px solid var(--ink);break-after:avoid}
h3{font-size:11.5pt;margin:10pt 0 3pt;break-after:avoid}
p{margin:0 0 6pt} ul{margin:2pt 0 6pt 13pt;padding:0} li{margin:2pt 0}
section{margin:0 0 16pt} .new{break-before:page}
.eye{font-size:8pt;letter-spacing:.07em;text-transform:uppercase;color:var(--ink-soft);display:flex;align-items:center;gap:7pt} .eye img{width:24pt;height:24pt;object-fit:contain}
.lede{font:12.4pt/1.36 Display,Georgia,serif}
.front{display:grid;grid-template-columns:1fr 2.35in;gap:20pt;margin-top:10pt;border-top:1.2px solid var(--ink);padding-top:9pt}
.front h3:first-child{margin-top:0}
.snap{background:var(--band);padding:10pt 11pt;align-self:start} .snap table{margin:0;font-size:8.3pt} .snap td{border-color:var(--rule);padding:3pt 0} .snap h3{margin:0 0 4pt}
.snap .big{font:500 21pt/1.05 Display,Georgia,serif;color:var(--accent)} .cap{font-size:8pt;color:var(--ink-soft);margin:0 0 9pt}
table{border-collapse:collapse;width:100%%;font-size:8.3pt;margin:4pt 0 9pt;break-inside:avoid;font-variant-numeric:tabular-nums}
th,td{border-bottom:.7px solid var(--rule);padding:3pt 5pt;text-align:left;vertical-align:top} th{border-bottom:1px solid var(--ink);font-weight:600}
td.n,th.n{text-align:right;white-space:nowrap} td:first-child,th:first-child{padding-left:0}
tr.tot td{font-weight:600}
.long table{break-inside:auto} .long tr{break-inside:avoid}
.fig{margin:7pt 0 11pt;break-inside:avoid} .fig svg{width:88%%;margin:0 auto} .fig p{font-size:8.6pt;margin:0 0 3pt;color:var(--ink-soft)} .fig p b{color:var(--ink)}
.two{display:grid;grid-template-columns:1fr 1fr;gap:18pt}
.note{font-size:7.9pt;color:var(--ink-soft)}
.refs li{font-size:7.9pt;list-style:none;margin:0 0 3pt;padding-left:14pt;text-indent:-14pt;overflow-wrap:anywhere} .refs ul{margin:0}
svg{width:100%%;height:auto;display:block} svg text{font-family:Sans,Arial}
.grid{stroke:var(--rule);stroke-width:1} .axis{stroke:var(--ink-soft);stroke-width:1.2} .tick,.axis-label{font-size:12.5px;fill:var(--ink-soft)}
.lbl{font-size:12.5px;fill:var(--ink)} .lbl.big{font-weight:600;fill:var(--accent)} .lbl.in{fill:#fff;font-weight:600} .lbl.halo{paint-order:stroke;stroke:#fff;stroke-width:4px}
.dot{fill:var(--blue)} .dot.big{fill:var(--accent)} .dot.short{fill:#fff;stroke:var(--blue);stroke-width:1.6} .line{fill:none;stroke:var(--accent);stroke-width:2.2}
"""


def table(rows_, num=True, tot=()):
    head, rows = rows_
    c = lambda i: ' class="n"' if i and num else ""  # noqa: E731
    return ("<table><thead><tr>" + "".join(f"<th{c(i)}>{h}</th>" for i, h in enumerate(head)) + "</tr></thead><tbody>"
            + "".join(f'<tr{" class=tot" if j in tot else ""}>' + "".join(f"<td{c(i)}>{x}</td>" for i, x in enumerate(r)) + "</tr>" for j, r in enumerate(rows)) + "</tbody></table>")


def fig(f):
    return f'<div class="fig"><p><b>{f[0]}</b> {f[1]}</p>{f[2]}</div>'


def value(d, r):
    v, u = float(r["base"]), r["unit"]
    if u == "%":
        return d.n(v, "pct2" if round(v, 3) != v else "pct")
    if u == "$":
        return d.n(v, "usd")
    if u == "year":
        return d.s(f"{v:.0f}", "input")
    if u == "$m":
        return d.n(v, "bn") if abs(v) >= 1000 else d.s(f"${v:,.0f}m", "input")
    return d.n(v, "x") if abs(v) < 100 else d.n(v, "m")


def report(C, co):
    nm = M.NAMES[co]
    d = L.Doc(f"{nm}: equity research report")
    n, B, X, bt = d.n, C["B"][co], C["X"][co], C["bt"][co]
    I, S = B["I"], C["R"][co]
    O = K.company(d, C, co)
    sec = K.sector(d, C)
    about, points = K.business(d, C, co)
    logo = base64.b64encode(open(os.path.join(REPO, "img", "logos", K.STEM[co] + ".webp"), "rb").read()).decode()
    figs = [t[2] for t in O["takes"] if t[2]]
    rng = next(f for f in figs if f[0].startswith("The solid bar"))
    cash = next(f for f in figs if "Free cash flow reported" in f[2])
    split = figs[0]
    snap = [["Share price, 18 Dec 2026", n(I["price"], "usd")], ["Market value", n(B["mcap"], "bn0")], ["Enterprise value", n(B["ev_market"], "bn0")],
            ["Net debt", n(B["net_debt"], "bn")], ["Bear, base, bull", " / ".join(n(S[s]["fair_value"], "usd0") for s in M.SCEN)],
            ["Oil price the shares need", n(B["implied"], "usd1")], ["Return offered at base oil", n(C["ret"][co], "pct")], ["Discount rate", n(B["wacc"], "pct")],
            ["Dividend yield", n(I["dps"] / I["price"], "pct")], ["Free cash flow yield, 2030E", n(B["fcf_yield_2030"], "pct")]]
    H = d.add
    H(f'''<section><div class="eye"><img src="data:image/webp;base64,{logo}" alt=""><span>Equity research · Oil and gas · NYSE: {co} · 18 December 2026</span></div>
<h1>{esc(O["title"])}</h1><p class="lede">{O["lede"]}</p>
<div class="front"><div>{"".join(f"<h3>{t[0]}</h3><p>{t[1]}</p>" for t in O["takes"])}</div>
<div class="snap"><div class="big">{n(C["at"][co][60], "usd0")} to {n(C["at"][co][76], "usd0")}</div><p class="cap">Estimated fair value a share with long run oil at $60 to $76. Base case {n(B["fair_value"], "usd")}, {n(B["upside"], "spct")} against the price.</p>
{table((["Snapshot", ""], snap))}</div></div>{fig(rng)}
<p class="note">An analytical study by a student, not investment advice. It gives an estimated fair value range, not a rating, a recommendation or a price target.</p></section>''')

    H(f'<section class="new"><h2>1. The business</h2><p>{about}</p><ul>{"".join(f"<li>{p}</li>" for p in points)}</ul>{fig(split)}{table(K.segments(d, C, co), tot=(len(C["seg"][co]),))}'
      '<p class="note">Reported earnings by segment. 9M is the first nine months.</p></section>')

    H('<section><h2>2. Industry and competitive position</h2>' + "".join(f"<h3>{a}</h3><p>{b}</p>" for a, b in K.industry(d, C)) + table((["Force", "Strength", "Why"], K.FORCES), num=False)
      + f'<h3>Against the two peers</h3>{table(K.compare_table(d, C))}{fig(sec["takes"][1][2])}</section>')

    g26 = bt[2026]
    word = "above" if g26["gap"] > 0 else "below"
    H(f'<section><h2>3. Financial analysis</h2><h3>Reported</h3>{table(K.history(d, C, co))}{fig(cash)}<h3>Forecast</h3>'
      f'<p>The forecast starts from the company\'s own cash flow plan at the oil price that plan assumes. I count {n(I["delivery"], "pct0")} of the planned growth, then add or subtract '
      f'{n(I["sens"], "m")} million dollars a year for each $1 that Brent differs from the plan, a figure that grows with volumes.</p>{table(K.forecast(d, C, co), tot=(5, 7))}'
      f'<h3>Does the method work on the past?</h3><p>With the average 2026 Brent price of {n(g26["brent"], "usd")}{"" if co == "COP" else " and the refining gain actually earned"}, the method gives {n(g26["model"], "bn")} of yearly cash flow before working capital. '
      f'The company made {n(g26["actual"], "bn")} (nine months at a yearly rate), {n(abs(g26["gap_pct"]), "pct0")} {word} the model. One year is a weak test, so I use it to judge the method, not to adjust it.</p></section>')

    H(f'''<section><h2>4. Valuation</h2><p>The fair value is a discounted cash flow. Growth in cash flow after 2030 is {n(I["g2"], "pct")} a year to 2035 and {n(I["g_term"], "pct2")} after. The value moves in a straight line with the long run oil price:
each $1 is worth {n(B["slope"], "usd")} a share. That makes the question answerable exactly: the {n(I["price"], "usd")} price needs {n(B["implied"], "usd1")} Brent for good, in 2026 dollars. The chart on the first page shows the range.</p>
<div class="two"><div>{table(K.bridge_table(d, C, co), tot=(3, 6, 8))}</div><div>{table((["Discount rate", "Base case"], [["Treasury yield, 10 year", n(I["rf"], "pct2")], ["Beta", n(I["beta"], "x")], ["Equity risk premium", n(I["erp"], "pct2")],
["Cost of equity", n(B["ke"], "pct2")], ["Cost of debt before tax", n(I["kd"], "pct2")], ["Debt share of capital", n(B["wd"], "pct")], ["Discount rate", n(B["wacc"], "pct2")]]), tot=(6,))}</div></div>
<h3>Cases</h3>{table(K.cases(d, C, co), tot=(len(K.cases(d, C, co)[1]) - 2,))}<h3>Value a share by long run oil price and discount rate</h3>{table(K.grid(d, co))}
<h3>Cross checks, with no weight in the range</h3><p><b>Peer multiple.</b> The other two companies trade at {n(X["peer_multiple"], "x1")} enterprise value to 2028E cash flow; {nm} trades at {n(X["ev_dacf"], "x1")}. On their multiple it would be worth {n(X["multiple_value"], "usd")}.
<b>Reserves only.</b> The standardized measure of proved reserves in the annual report, less net debt, is {n(X["reserves_value"], "usd")} a share, {n(X["reserves_share"], "pct0")} of the price. It uses the accounting rules' oil price and a 10% discount rate, and it shows how much of the price rests on barrels not yet proved and on other businesses.</p></section>''')
    d.s("10%", "SEC and FASB rule for the standardized measure")

    H(f'<section><h2>5. Risks, in dollars a share</h2>{table(K.risks(d, C, co), num=False)}<p class="note">Change in the base fair value, one risk at a time.</p>'
      f'<h2>6. Governance and sustainability</h2><ul>{"".join(f"<li>{x}</li>" for x in K.ESG[co](d))}</ul>'
      f'<h2>7. What to watch</h2>{table((["When", "What"], K.CATALYSTS[co]), num=False)}<h3>What would change my mind</h3><p>{K.CHANGE[co]}</p></section>')

    rows = [[r["description"].replace("$1 of Brent", "$1 of Brent"), value(d, r), r["label"], d.st(r["source"], "inputs.csv")] for r in M.rows() if r["company"] in (co, "ALL") and float(r["base"]) != 0]
    for r in M.rows():
        d.st(r["description"], "inputs.csv")
    H(f'<section class="new long"><h2>8. Assumptions and sources</h2><p>Every input with its label. Reported comes from a filing, Guidance from management, Market from a price or yield, and Assumption is my own judgement.</p>'
      f'{table((["Input", "Base", "Label", "Source"], rows), num=False)}<h3>References</h3><div class=\'refs\'><ul>{"".join(f"<li>{esc(x)}</li>" for x in K.refs(co))}</ul></div><!--/refs--></section>')

    html = f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{esc(d.title)}</title><style>{CSS % {"f": os.path.join(REPO, "fonts")}}</style></head><body>{"".join(d.parts)}</body></html>'
    html = dedupe(html)
    os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
    os.makedirs(os.path.join(HERE, "docs"), exist_ok=True)
    stem = K.FILE[co] + "-research-report"
    hp, pdf = os.path.join(HERE, "out", stem + ".html"), os.path.join(HERE, "docs", stem + ".pdf")
    open(hp, "w").write(html)
    json.dump(d.reg, open(os.path.join(HERE, "out", stem + ".numbers.json"), "w"), indent=0)
    subprocess.run(["node", os.path.join(REPO, "projects", "equity-research", "reports", "print_pdf.js"), hp, pdf], check=True)
    return pdf


def dedupe(html):
    """The report combines charts from two pages, so their ids can repeat: number them in order."""
    k = [0]

    def one(m):
        k[0] += 1
        return re.sub(r"\bc\d-(t|d)\b", lambda q: f"r{k[0]}-{q.group(1)}", m.group(0))
    return re.sub(r"<svg.*?</svg>", one, html, flags=re.S)


if __name__ == "__main__":
    C = K.calc()
    for c in K.COS:
        print("wrote", os.path.relpath(report(C, c), REPO))
