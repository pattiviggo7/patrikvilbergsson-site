"""Writes the bank research pages: big-banks.html (the sector report with the return board), jpmorgan.html, bank-of-america.html,
wells-fargo.html and citigroup.html, plus data/coverage.json, which the Equity Research hub reads for its coverage table.

    python3 projects/big-banks/site/build_pages.py

The words and charts come from ../content.py, the page parts (head, cover, tables, sources) from the utilities research builder,
so the whole research section looks and is checked the same way."""
import importlib.util, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
BANKS = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(BANKS))
sys.path.insert(0, BANKS)
import charts as CH  # noqa: E402
import content as K  # noqa: E402
import model as M  # noqa: E402

_s = importlib.util.spec_from_file_location("er_pages", os.path.join(REPO, "projects", "equity-research", "site", "build_pages.py"))
P = importlib.util.module_from_spec(_s)
_s.loader.exec_module(P)
P.HERE = HERE  # number registers are written beside this file
PHOTO = {"BANKS": "rockefeller-wide", "JPM": "midtown-wide", "BAC": "charlotte-wide", "WFC": "san-francisco-wide", "C": "downtown-wide"}
P.PHOTOS.update({k: [v] for k, v in PHOTO.items()})
P.SIZES.update({v: (1500, 1130) if v == "rockefeller-wide" else (1200, 904) for v in PHOTO.values()})
DOCS = "projects/big-banks/docs/"
XLSX = "projects/big-banks/big_banks_model.xlsx"
SEE = '<a href="projects/big-banks/METHODOLOGY.md">the methodology</a>'
TOOLS = ('<div class="meta"><span class="chip">Excel (formula driven model)</span><span class="chip">Python (engine and checks)</span>'
         '<span class="chip">JavaScript</span><span class="chip">SEC EDGAR XBRL</span><span class="chip">Residual income model solved backwards</span></div>')


def explorer(C, which):
    """The mount point and the base inputs the JavaScript model needs."""
    data = {c: {"name": M.SHORT[c], "now": C["ytd"][c]["rotce"], **M.inputs(c)} for c in K.COS}
    return (f'<div class="er-dash bk-dash" data-bank="{which}"></div>\n<script type="application/json" id="bank-data">{json.dumps(data, separators=(",", ":"))}</script>')


def findings(takes):
    h = '<div class="takes">\n<h2>Key findings</h2>\n'
    for i, (a, b, f) in enumerate(takes, 1):
        h += P.take(i, a, b) + (P.fig(*f) if f else "")
    return P.section(h + "</div>")


def foot(note):
    return P.foot(note, dash=False).replace('<script src="main.js"></script>', '<script src="main.js"></script>\n<script src="projects/big-banks/bank_dash.js" defer></script>')


def model_note(d):
    I = M.inputs("JPM")
    return (f"<p>A bank's value here is the tangible equity its shareholders own, plus the value today of profit above what that equity costs ({d.n(M.run('JPM')['ke'], 'pct')} a year: the Treasury yield plus {d.n(I['beta'], 'x')} times the equity risk premium). "
            "The 2027 profit is built from guidance and this year's results. The return then moves to a long run level in 2031, halfway between the bank's own ten year average and the middle of its target. "
            f"Equity and profit grow {d.n(I['g'], 'pct0')} a year. Because value moves in a straight line with the long run return, the return each price needs has an exact answer.</p>")


def scatter(d, C, focus):
    p = C["peers"]
    return P.fig("Nine banks, one line.", "Price to tangible book against the return earned in 2026. A cross check with no weight. PNC is the average of two quarters, and Truist is without the cost of selling loans.",
                 CH.scatter(d, "c8", "Price to tangible book against return", "Nine large US banks and the line through them.", list(p["pts"].values()), p["a"], p["b"], focus))


def sector_page(C):
    d = P.Doc("big-banks")
    S = K.sector(d, C)
    desc = ("Equity research on JPMorgan, Bank of America, Wells Fargo and Citigroup from public filings: the return on equity each share price needs, "
            "with an interactive return board, an Excel model and four company reports.")
    down = ('<div class="downloads">' + P.dl(d, "Excel model", XLSX, True, True) + '<a class="jump" href="#explorer">Jump to the return board</a></div>')
    hero = (f'{P.cover("BANKS")}<div class="wrap stack">\n{P.shell.logos(*[K.STEM[c] for c in K.COS])}\n<p class="eyebrow">Equity research · Financial services · data to {K.DATE}</p>\n'
            f'<h1>{P.esc(S["title"])}</h1>\n<p class="lede">{S["lede"]}</p>\n{P.stats(S["stats"])}\n{P.NEUTRAL}\n{down}\n</div>\n</section>\n')
    dash = P.section('<h2 style="margin:0 0 .5rem">Set your own view of each bank</h2>\n<p style="max-width:68ch;color:var(--ink-soft)">Drag the dot to the return you think a bank can earn for good and see what a share is worth. '
                     f'Then add a recession or move interest rates. The model runs in your browser and matches the Excel file.</p>\n{explorer(C, "all")}', "band", "explorer")
    cards = '<h2 style="margin:0 0 1rem">The four company reports</h2>\n<div class="reports four">' + "".join(card(d, C, c) for c in K.COS) + "</div>" + '<p class="note" style="margin-top:20px">Also in financial services: <a href="visa-vs-mastercard.html">Visa or Mastercard, is the faster grower still worth paying up for?</a></p>'
    ind = "".join(f'<h3 class="sub">{a}</h3><p>{b}</p>' for a, b in K.industry(d, C))
    forces = P.table(["Force", "Strength", "Why"], K.FORCES, num=False)
    B = P.brief([("Business question", "Which return on equity is each big US bank's share price paying for, and is it reasonable?"),
                 ("Why these four", "The four largest US banks by assets. They run similar businesses under the same rules, yet investors pay very different prices for a dollar of their equity."),
                 ("Data", f"Public: annual and quarterly filings, earnings releases and proxy statements (SEC EDGAR), the Federal Reserve's 2026 stress test, Treasury yields and Damodaran's betas and risk premiums. Closing prices of {K.DATE}. No licensed data."),
                 ("Method", "A residual income model per bank, solved backwards for the return that makes fair value equal the share price, then tested with changed assumptions and on past prices."),
                 ("Tools", TOOLS), ("What I would do next", "Update after the fourth quarter results in January 2027, and build loan losses from each loan book in place of one provision line.")])
    b = C["beat"]
    parts = [("Side by side", P.table(*K.compare_table(d, C))), ("The model", model_note(d)), ("What the market pays for a return", scatter(d, C, K.COS)), ("The stress test", P.table(*K.stress_table(d, C))),
             ("The industry", ind + forces),
             ("What the model gets wrong", f"<p>The past prices are the best evidence against it. JPMorgan earned more than its price needed {b['JPM'][0]} times out of {b['JPM'][1]} and Bank of America {b['BAC'][0]} out of {b['BAC'][1]}, so the method has been too cautious on both. "
              "Those years overlap and share one long recovery, so they count for less than they look. The level of every answer also depends on the cost of equity, which nobody can observe: published betas for these banks differ from source to source. "
              "I use one beta for all four. With each bank's own published beta JPMorgan still asks the most.</p>"),
             ("Reconciliation", "<p>The Python engine, the Excel model and the tool on this page are three separate builds of the same model. They are compared in all three cases, a dividend model gives the same values, and every number on these pages "
              f"is traced to the model or a source. See {SEE}.</p>"),
             ("Sources", P.refs(K.refs(*K.COS)))]
    for x in b.values():
        d.n(x[0], "m"), d.n(x[1], "m")
    body = (P.head(S["title"] + " | Patrik Vilbergsson", desc, "big-banks", "big-banks") + hero + dash + findings(S["takes"]) + P.section(cards, "band")
            + P.section(B + P.how("The side by side table, the model, the industry and the sources", parts))
            + foot("Data on this page: public filings and releases by the banks, Federal Reserve results and public market prices. An analytical study, not investment advice."))
    return P.write("big-banks", d, body)


VIEW = {"JPM": "The best returns, at a price that needs even more", "BAC": "Priced for its past, not its target", "WFC": "Free to grow, and priced for it", "C": "Priced as if the turnaround stops here"}


def card(d, C, c):
    B, n = C["B"][c], d.n
    return (f'<article class="report"><div class="report-body">\n{P.shell.logos(K.STEM[c])}\n<p class="eyebrow">NYSE: {c}</p>\n'
            f'<h3><a href="{K.STEM[c]}.html">{M.NAMES[c]}</a></h3>\n<p class="report-insight">{VIEW[c]}. Fair value {n(B["fair_value"], "usd0")} against {n(B["I"]["price"], "usd")}.</p>\n'
            f'<a class="more" href="{K.STEM[c]}.html">Read the report<span class="arr" aria-hidden="true">→</span></a>\n</div></article>')


def company_page(C, c):
    d = P.Doc(c)
    O, stem, nm = K.company(d, C, c), K.STEM[c], M.SHORT[c]
    about, points = K.business(d, C, c)
    desc = (f"Equity research on {M.NAMES[c]} (NYSE: {c}) from public filings: a fair value range, the return on equity its share price needs, "
            "risks in dollars a share, a PDF report and an Excel model.")
    down = ('<div class="downloads">' + P.dl(d, "Research report (PDF)", f"{DOCS}{K.FILE[c]}-research-report.pdf", True) + P.dl(d, "Excel model", XLSX, download=True)
            + '<a class="jump" href="#explorer">Jump to the tool</a></div>')
    hero = (f'{P.cover(c)}<div class="wrap stack">\n{P.shell.logos(stem)}\n<p class="eyebrow">Equity research · Financial services · NYSE: {c} · data to {K.DATE}</p>\n<h1>{P.esc(O["title"])}</h1>\n'
            f'<p class="lede">{O["lede"]}</p>\n{P.stats(O["stats"])}\n{P.NEUTRAL}\n{down}\n<p class="note">Part of a four bank study: <a href="big-banks.html">What return is each big US bank\'s share price paying for?</a></p>\n</div>\n</section>\n')
    dash = P.section(f'<h2 style="margin:0 0 .5rem">What {nm} is worth at your return</h2>\n<p style="max-width:68ch;color:var(--ink-soft)">Drag the dot to the return you think the bank can earn for good, then add a recession '
                     f'or move interest rates.</p>\n{explorer(C, c)}', "band", "explorer")
    for w, x in K.CATALYSTS[c]:
        d.st(w + " " + x, "calendar")
    d.st(K.CHANGE[c], "judgement")
    risk = P.section('<h2 style="margin:0 0 .5rem">What each risk is worth</h2>\n<p style="max-width:68ch;color:var(--ink-soft)">Change in base fair value a share, one risk at a time.</p>\n'
                     + P.table(*K.risks(d, C, c), num=False).replace('<div class="table-wrap"><table>', '<div class="table-wrap risk-wrap"><table class="risk">')
                     + '<div class="er-two"><div><h3>What to watch</h3>' + P.table(["When", "What"], K.CATALYSTS[c], num=False)
                     + f'</div><div><h3>What would change my mind</h3><p>{K.CHANGE[c]}</p></div></div>')
    B = P.brief([("Business question", f"Which return on equity does {nm}'s share price need, and what has to go right?"), ("The company", about + "<ul>" + "".join(f"<li>{p}</li>" for p in points) + "</ul>"),
                 ("Data", f"Public: SEC filings and releases, the Federal Reserve's 2026 stress test, Treasury yields and Damodaran's betas and risk premium. Closing price of {K.DATE}. No licensed data."),
                 ("Method", "A residual income model: tangible equity plus the value today of profit above its cost, solved backwards for the return the share price needs. Nine banks' prices are a cross check."),
                 ("Tools", TOOLS), ("What I would do next", "Update after the fourth quarter results in January 2027.")])
    parts = [("The cases", P.table(*K.cases(d, C, c))), ("The forecast for 2027", P.table(*K.forecast(d, C, c))), ("From 2027 to 2031, base case", P.table(*K.path(d, C, c))),
             ("From equity to a share", P.table(*K.bridge_table(d, C, c)) + model_note(d)), ("Value by return and cost of equity", P.table(*K.grid(d, c))), ("What other banks' prices say", scatter(d, C, (c,))),
             ("Reported results", P.table(*K.history(d, C, c)) + P.table(*K.segments(d, C, c))),
             ("Board, controls and what they mean for value", "<ul>" + "".join(f"<li>{x}</li>" for x in K.ESG[c](d)) + "</ul>"),
             ("Reconciliation", f"<p>Python, Excel and the tool on this page are compared in all three cases, and every number here is traced to the model or a source. See {SEE}.</p>"),
             ("Sources", P.refs(K.refs(c)))]
    body = (P.head(O["title"] + " | Patrik Vilbergsson", desc, stem, stem) + hero + findings(O["takes"]) + dash + risk
            + P.section(B + P.how("The cases, the forecast, the valuation, reported results and the sources", parts))
            + foot(f"Data on this page: public filings and releases by {nm} and its peers, Federal Reserve results and public market prices. An analytical study, not investment advice."))
    return P.write(stem, d, body)


def coverage(C):
    """What the hub needs for its coverage table."""
    out = [{"slug": K.STEM[c], "ticker": c, "name": M.NAMES[c], "sector": "banks", "price": C["B"][c]["I"]["price"], "date": K.DATE, "base": C["B"][c]["fair_value"],
            "bear": C["R"][c]["bear"]["fair_value"], "bull": C["R"][c]["bull"]["fair_value"], "implied": C["B"][c]["implied"], "view": VIEW[c]} for c in K.COS]
    path = os.path.join(BANKS, "data", "coverage.json")
    with open(path, "w") as f:
        json.dump(out, f, indent=1)
    return path


def build():
    C = K.calc()
    return [sector_page(C)] + [company_page(C, c) for c in K.COS] + [coverage(C)]


if __name__ == "__main__":
    for p in build():
        print("wrote", os.path.relpath(p, REPO))
