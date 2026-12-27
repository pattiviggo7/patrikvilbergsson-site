"""Writes the oil and gas research pages: oil-majors.html (the sector report with the oil price explorer), exxonmobil.html,
chevron.html and conocophillips.html, plus data/coverage.json, which the Equity Research hub reads for its coverage table.

    python3 projects/oil-majors/site/build_pages.py

The words and charts come from ../content.py, the page parts (head, cover, tables, sources) from the utilities research builder,
so the whole research section looks and is checked the same way."""
import importlib.util, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
OIL = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(OIL))
sys.path.insert(0, OIL)
import content as K  # noqa: E402
import model as M  # noqa: E402

_s = importlib.util.spec_from_file_location("er_pages", os.path.join(REPO, "projects", "equity-research", "site", "build_pages.py"))
P = importlib.util.module_from_spec(_s)
_s.loader.exec_module(P)
P.HERE = HERE  # number registers are written beside this file
P.PHOTOS.update({"OIL": ["platform-wide"], "XOM": ["refinery-wide"], "CVX": ["refinery-bay-wide"], "COP": ["pumpjack-wide"]})
P.SIZES.update({k: (1500, 1130) for k in ("platform-wide", "refinery-wide", "refinery-bay-wide", "pumpjack-wide")})
DOCS = "projects/oil-majors/docs/"
XLSX = "projects/oil-majors/oil_majors_model.xlsx"
SLUG = {**K.STEM, "OIL": "oil-majors"}
SEE = '<a href="projects/oil-majors/METHODOLOGY.md">the methodology</a>'
TOOLS = ('<div class="meta"><span class="chip">Excel (formula driven model)</span><span class="chip">Python (engine and checks)</span>'
         '<span class="chip">JavaScript</span><span class="chip">SEC EDGAR XBRL</span><span class="chip">DCF solved backwards for the oil price</span></div>')


def explorer(C, which, d):
    """The mount point and the base inputs the JavaScript model needs."""
    data = {"base_lr": C["B"]["XOM"]["I"]["brent_lr"], "co": {c: {"name": M.NAMES[c], **{k: v for k, v in M.inputs(c).items()}} for c in K.COS}}
    return (f'<div class="er-dash oil-dash" data-oil="{which}"></div>\n<script type="application/json" id="oil-data">{json.dumps(data, separators=(",", ":"))}</script>')


def findings(takes):
    h = '<div class="takes">\n<h2>Key findings</h2>\n'
    for i, (a, b, f) in enumerate(takes, 1):
        h += P.take(i, a, b) + (P.fig(*f) if f else "")
    return P.section(h + "</div>")


def foot(note):
    return P.foot(note, dash=False).replace('<script src="main.js"></script>', '<script src="main.js"></script>\n<script src="projects/oil-majors/oil_dash.js" defer></script>')


def model_note(d):
    I = M.inputs("XOM")
    return ("<p>Each company's own plan gives cash flow for 2027 to 2030 at the oil price that plan assumes. I count " + d.n(I["delivery"], "pct0") + " of the planned growth, move the cash flow to futures prices for 2027 and 2028 "
            "and to the long run price after, and take off capital spending. Growth then slows to " + d.n(I["g_term"], "pct") + " a year after 2035. Cash flows are discounted at each company's cost of capital, and net debt "
            "and other owners' shares come off. Because value moves in a straight line with the long run oil price, the price each share needs has an exact answer.</p>")


def sector_page(C):
    d = P.Doc("oil-majors")
    S = K.sector(d, C)
    desc = ("Equity research on ExxonMobil, Chevron and ConocoPhillips from public filings: the long run oil price each share price needs, "
            "with an interactive oil price tool, an Excel model and three company reports.")
    down = ('<div class="downloads">' + P.dl(d, "Excel model", XLSX, True, True)
            + '<a class="jump" href="#explorer">Jump to the oil price tool</a></div>')
    hero = (f'{P.cover("OIL")}<div class="wrap stack">\n{P.shell.logos("exxonmobil", "chevron", "conocophillips")}\n<p class="eyebrow">Equity research · Oil and gas · data to 18 Dec 2026</p>\n'
            f'<h1>{P.esc(S["title"])}</h1>\n<p class="lede">{S["lede"]}</p>\n{P.stats(S["stats"])}\n{P.NEUTRAL}\n{down}\n</div>\n</section>\n')
    dash = P.section('<h2 style="margin:0 0 .5rem">Set your own oil price</h2>\n<p style="max-width:68ch;color:var(--ink-soft)">Move the long run price and see what each share is worth. '
                     f'The model runs in your browser and matches the Excel file.</p>\n{explorer(C, "all", d)}', "band", "explorer")
    cards = '<h2 style="margin:0 0 1rem">The three company reports</h2>\n<div class="reports three">' + "".join(card(d, C, c) for c in K.COS) + "</div>"
    ind = "".join(f"<h3>{a}</h3><p>{b}</p>" for a, b in K.industry(d, C))
    forces = P.table(["Force", "Strength", "Why"], K.FORCES, num=False)
    B = P.brief([("Business question", "Which long run oil price is each big US oil stock paying for, and is that price reasonable?"),
                 ("Why these three", "The two US companies that both produce and refine, ExxonMobil and Chevron, and ConocoPhillips, the largest that only produces. The same oil price reaches them in three different ways."),
                 ("Data", "Public: annual and quarterly filings, earnings releases and proxy statements (SEC EDGAR), company plans, Brent futures, Treasury yields and Damodaran's betas and risk premium. Closing prices of 18 Dec 2026. No licensed data."),
                 ("Method", "A cash flow model per company, solved backwards for the oil price that makes fair value equal the share price, then tested with a backtest and changed assumptions."),
                 ("Tools", TOOLS), ("What I would do next", "Update the model after the fourth quarter results in early 2027, and add a refining margin forecast in place of the half and none rule.")])
    parts = [("Side by side", P.table(*K.compare_table(d, C))), ("The model", model_note(d)), ("The industry", ind + forces),
             ("What the model gets wrong", f"<p>I ran the same method on 2026, with the actual oil price and refining gain. It was within {d.n(max(abs(C['bt'][c][2026]['gap_pct']) for c in ('CVX', 'COP')), 'pct0')} of actual cash flow for Chevron and ConocoPhillips, "
              f"but {d.n(abs(C['bt']['XOM'][2026]['gap_pct']), 'pct0')} too high for ExxonMobil, after being {d.n(C['bt']['XOM'][2025]['gap_pct'], 'pct0')} too low for 2025. One or two years are too few to correct for that. "
              "The model has no separate forecast for refining, chemicals or gas prices, and it takes the companies' word on capital spending.</p>"),
             ("Reconciliation", "<p>The Python engine, the Excel model and the tool on this page are three separate builds of the same model. They are compared in all three cases, every number on these pages "
              f"is traced to the model or a source, and segment earnings are tied to reported net income. See {SEE}.</p>"),
             ("Sources", P.refs(K.refs(*K.COS)))]
    body = (P.head(S["title"] + " | Patrik Vilbergsson", desc, "oil-majors", "oil-majors") + hero + dash + findings(S["takes"]) + P.section(cards, "band")
            + P.section(B + P.how("The side by side table, the model, the industry and the sources", parts))
            + foot("Data on this page: public filings and releases by ExxonMobil, Chevron and ConocoPhillips, and public market prices. An analytical study, not investment advice."))
    return P.write("oil-majors", d, body)


VIEW = {"XOM": "Priced for the futures curve, if the growth plan arrives", "CVX": "Priced for more than the futures curve offers", "COP": "Priced for the futures curve, with a large bet on one project"}


def card(d, C, c):
    B, n = C["B"][c], d.n
    return (f'<article class="report"><div class="report-body">\n{P.shell.logos(K.STEM[c])}\n<p class="eyebrow">NYSE: {c}</p>\n'
            f'<h3><a href="{K.STEM[c]}.html">{M.NAMES[c]}</a></h3>\n<p class="report-insight">{VIEW[c]}. Fair value {n(B["fair_value"], "usd0")} against {n(B["I"]["price"], "usd")}.</p>\n'
            f'<a class="more" href="{K.STEM[c]}.html">Read the report<span class="arr" aria-hidden="true">→</span></a>\n</div></article>')


def company_page(C, c):
    d = P.Doc(c)
    O, stem, nm = K.company(d, C, c), K.STEM[c], M.NAMES[c]
    about, points = K.business(d, C, c)
    desc = (f"Equity research on {nm} (NYSE: {c}) from public filings: fair value across oil prices, the oil price its share price needs, "
            "risks in dollars a share, a PDF report and an Excel model.")
    down = ('<div class="downloads">' + P.dl(d, "Research report (PDF)", f"{DOCS}{K.FILE[c]}-research-report.pdf", True) + P.dl(d, "Excel model", XLSX, download=True)
            + '<a class="jump" href="#explorer">Jump to the oil price tool</a></div>')
    hero = (f'{P.cover(c)}<div class="wrap stack">\n{P.shell.logos(stem)}\n<p class="eyebrow">Equity research · Oil and gas · NYSE: {c} · data to 18 Dec 2026</p>\n<h1>{P.esc(O["title"])}</h1>\n'
            f'<p class="lede">{O["lede"]}</p>\n{P.stats(O["stats"])}\n{P.NEUTRAL}\n{down}\n<p class="note">Part of a three company study: <a href="oil-majors.html">Which oil price is each US oil major paying for?</a></p>\n</div>\n</section>\n')
    dash = P.section(f'<h2 style="margin:0 0 .5rem">What {nm} is worth at your oil price</h2>\n<p style="max-width:68ch;color:var(--ink-soft)">Move the oil price, the share of the plan that arrives '
                     f'or the discount rate.</p>\n{explorer(C, c, d)}', "band", "explorer")
    risk = P.section('<h2 style="margin:0 0 .5rem">What each risk is worth</h2>\n<p style="max-width:68ch;color:var(--ink-soft)">Change in base fair value a share, one risk at a time.</p>\n'
                     + P.table(*K.risks(d, C, c), num=False).replace('<div class="table-wrap"><table>', '<div class="table-wrap risk-wrap"><table class="risk">')
                     + '<div class="er-two"><div><h3>What to watch</h3>' + P.table(["When", "What"], K.CATALYSTS[c], num=False)
                     + f'</div><div><h3>What would change my mind</h3><p>{d.s("10%", "plan") and K.CHANGE[c]}</p></div></div>')
    B = P.brief([("Business question", f"Which long run oil price does {nm}'s share price need, and what has to go right?"), ("The company", about + "<ul>" + "".join(f"<li>{p}</li>" for p in points) + "</ul>"),
                 ("Data", "Public: SEC filings and releases, the company's plan, Brent futures, Treasury yields and Damodaran's betas and risk premium. Closing price of 18 Dec 2026. No licensed data."),
                 ("Method", "A cash flow model on the company's own plan, moved to market oil prices and solved backwards for the oil price the share price needs. A peer multiple is a cross check."),
                 ("Tools", TOOLS), ("What I would do next", "Update the model after the fourth quarter results in early 2027.")])
    parts = [("The cases", P.table(*K.cases(d, C, c))), ("The forecast, base case", P.table(*K.forecast(d, C, c))), ("From cash flow to a share", P.table(*K.bridge_table(d, C, c)) + model_note(d)),
             ("Value by oil price and discount rate", P.table(*K.grid(d, c))), ("Reported results", P.table(*K.history(d, C, c)) + P.table(*K.segments(d, C, c))),
             ("Board, emissions and what they mean for value", "<ul>" + "".join(f"<li>{x}</li>" for x in K.ESG[c](d)) + "</ul>"),
             ("Reconciliation", f"<p>Python, Excel and the tool on this page are compared in all three cases, and every number here is traced to the model or a source. See {SEE}.</p>"),
             ("Sources", P.refs(K.refs(c)))]
    body = (P.head(O["title"] + " | Patrik Vilbergsson", desc, stem, stem) + hero + findings(O["takes"]) + dash + risk
            + P.section(B + P.how("The cases, the forecast, the valuation, reported results and the sources", parts))
            + foot(f"Data on this page: public filings and releases by {nm} and its peers, and public market prices. An analytical study, not investment advice."))
    return P.write(stem, d, body)


def coverage(C):
    """What the hub needs for its coverage table."""
    out = [{"slug": K.STEM[c], "ticker": c, "name": M.NAMES[c], "sector": "oil", "price": C["B"][c]["I"]["price"], "date": "18 Dec 2026", "base": C["B"][c]["fair_value"],
            "bear": C["R"][c]["bear"]["fair_value"], "bull": C["R"][c]["bull"]["fair_value"], "implied": C["B"][c]["implied"], "view": VIEW[c]} for c in K.COS]
    path = os.path.join(OIL, "data", "coverage.json")
    json.dump(out, open(path, "w"), indent=1)
    return path


def build():
    C = K.calc()
    return [sector_page(C)] + [company_page(C, c) for c in K.COS] + [coverage(C)]


if __name__ == "__main__":
    for p in build():
        print("wrote", os.path.relpath(p, REPO))
