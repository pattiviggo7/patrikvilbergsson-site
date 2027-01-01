"""Writes nextera-dominion.html.

    python3 projects/nextera-dominion/site/build_page.py

Page parts (head, tables, sources) come from the utilities research builder, so the page looks and is checked the same way.
Figures come from model.py through Doc.n(); facts typed from a filing go through Doc.s() with their source."""
import importlib.util, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ND = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(ND))


def load(name, path):
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


P = load("er_pages", os.path.join(REPO, "projects", "equity-research", "site", "build_pages.py"))
CH = load("nd_charts", os.path.join(ND, "charts.py"))
M = load("nd_model", os.path.join(ND, "model.py"))
P.HERE = HERE
STEM = "nextera-dominion"
XLSX = "projects/nextera-dominion/nextera_dominion_model.xlsx"
E = "https://www.sec.gov/Archives/edgar/data/"
PX = "Dominion Energy & NextEra Energy (2026)"
REFS = [
    f"Dominion Energy, Inc., & NextEra Energy, Inc. (2026, July 28). Joint proxy statement/prospectus (Form DEFM14A). U.S. Securities and Exchange Commission. {E}715957/000110465926087585/tm2621467-2_defm14a.htm",
    "Insurance Journal. (2026, May 19). NextEra to buy Dominion for $67 billion to form power giant. https://www.insurancejournal.com/news/southeast/2026/05/19/870580.htm",
    f"NextEra Energy, Inc. (2026a, May 18). NextEra Energy and Dominion Energy to combine [Press release]. https://www.investor.nexteraenergy.com/",
    f"NextEra Energy, Inc. (2026b, November 3). Joint petitioners' rebuttal testimony, Virginia case PUR-2026-00112 (Rule 425 communication). {E}753308/000110465926122035/tm2627455d4_425.htm",
    f"NextEra Energy, Inc. (2026c, November 6). Virginia Chamber of Commerce analysis of the combination (Rule 425 communication). {E}753308/000110465926123900/tm2627455d7_425.htm",
    f"NextEra Energy, Inc. (2026d, December 9). South Carolina settlement (Rule 425 communication). {E}753308/000110465926135787/tm2627455d15_425.htm",
    f"NextEra Energy, Inc. (2026e, December 17). Regulatory update on the combination (Rule 425 communication). {E}753308/000110465926138570/tm2627455d17_425.htm",
    "StockAnalysis. (2026). Dominion Energy and NextEra Energy: Historical prices [Data set]. https://stockanalysis.com/stocks/d/history/",
]


def build():
    d = P.Doc(STEM)
    n, o = d.n, M.run()
    I, T = o["I"], [(nm, M.run(c, **kw)) for nm, c, kw in M.tests()]
    by = dict(T)
    bn1 = lambda v: d.s(f"${v / 1000:.1f} billion", "model")  # noqa: E731
    minus = lambda v: n(abs(v), "pct")  # noqa: E731
    lift = n(o["even_eps_lift"], "pct")
    nee_loss = (o["value"] - I["nee_price"]) * I["nee_sh_2028"]
    d_gain = (o["d_value"] - I["d_price"]) * o["d_sh"]
    other = -nee_loss - d_gain
    day1 = d.s("4.6%", "Insurance Journal (2026)")
    title = "Does the Dominion Deal Pay Off for NextEra's Own Shareholders?"
    lede = (f"It adds {n(o['acc_adj'][2028], 'pct')} to 2028 earnings per share. But at the prices before the deal, a NextEra share is worth {minus(o['effect'])} less, "
            f"unless the market values Dominion far higher or the merger saves about {bn1(o['even_savings'])} a year.")
    desc = ("Merger model of NextEra Energy's pending all stock purchase of Dominion Energy from public SEC filings: earnings per share before and after customer bill credits, "
            "who gains and who pays, and what has to be true for the deal to pay off. Excel model and interactive deal board.")
    stats = [(n(o["acc_adj"][2028], "spct"), "2028 earnings per share, before customer bill credits"), (n(o["acc_all"][2028], "spct"), "2028 earnings per share, after them"),
             (n(o["effect"], "spct"), "worth of a NextEra share, at the prices before the deal"), (bn1(o["even_savings"]), "yearly savings needed to break even")]
    down = '<div class="downloads">' + P.dl(d, "Excel merger model", XLSX, True, True) + '<a class="jump" href="#explorer">Jump to the deal board</a></div>'
    note = ('<p class="note"><strong>The deal is pending, and this is an analytical study, not investment advice.</strong> It estimates values from stated assumptions. It gives no rating, recommendation or price target.</p>')
    hero = (f'<section class="hero">\n<div class="wrap stack">\n{P.shell.logos("nextera", "dominion")}\n<p class="eyebrow">Merger model, NEE and D, data to 31 Dec 2026</p>\n<h1>{P.esc(title)}</h1>\n'
            f'<p class="lede">{lede}</p>\n{P.stats(stats)}\n{note}\n{down}\n</div>\n</section>\n')

    takes = [
        ("Earnings per share rise, until the customer bill credits are counted",
         f"NextEra has promised Dominion's customers {d.s('$2.25 billion', PX)} off their bills, paid by shareholders. Spread over two years, as in the companies' own accounts, that turns a {n(o['acc_adj'][2028], 'pct')} gain into a {minus(o['acc_all'][2028])} loss in 2028. By 2030 the credits are over and the gain is {n(o['acc_all'][2030], 'pct')}."),
        ("The gain comes from the price, not from the merger making anything better",
         f"NextEra traded at {n(o['pe_nee'], 'x1')} 2028 earnings and pays {n(o['pe_offer'], 'x1')} for Dominion. Buying cheaper earnings with more expensive shares lifts earnings per share by arithmetic alone. "
         f"It would do so up to {n(o['ratio_even'], 'x')} NextEra shares per Dominion share. The deal gives {d.s('0.8138', PX)}."),
        (f"With no savings, about {n(d_gain, 'bn')} moves from NextEra's shareholders to Dominion's",
         f"The offer was {n(o['premium'], 'pct0')} above Dominion's share price. If the merger creates nothing new, one side's premium is the other side's cost. The market agreed on the direction: NextEra's shares fell {day1} on the day."),
        (f"To break even, Dominion's earnings must be valued at {n(o['even_d_pe'], 'x1')}, not {n(o['pe_d'], 'x1')}",
         f"Or the merger must save about {bn1(o['even_savings'])} a year, {n(o['even_savings'] / 3547, 'pct0')} of Dominion's {d.s('$3.5 billion', PX)} operating and maintenance costs in 2025, and keep it from customers. "
         f"The {d.s('1.5 million', 'length of the filing')} character merger document does not contain the word synergy or put a number on savings. "
         f"The promised faster growth, 9% a year instead of 8%, would get there by {2025 + M.years_to(o['even_eps_lift'])}."),
    ]
    d.st("Rule 425", "SEC form name")
    d.st("9% 8%", "NextEra Energy (2026a); Q3 2026 release")
    figs = [
        ("Change in earnings per share against NextEra alone.", "Deal assumed to close at the end of 2027.",
         CH.by_year(d, "c1", takes[0][0], "Change in NextEra's earnings per share in 2028, 2029 and 2030, before and after customer bill credits.", M.YEARS, o["acc_adj"], o["acc_all"])),
        ("What a dollar of 2028 earnings costs.", "Share prices of 15 May 2026, the last day before the announcement.",
         CH.ladder(d, "c2", takes[1][0], "Price to 2028 earnings: Dominion before the deal, the offer, the level needed to break even, and NextEra.",
                   [("Dominion before the deal", o["pe_d"], "short"), ("The offer for Dominion", o["pe_offer"], "big"), ("Needed to break even", o["even_d_pe"], ""), ("NextEra", o["pe_nee"], "short")])),
        ("Who gains and who pays if nothing else changes.", "The gains add up to what NextEra's shareholders give up.",
         CH.split(d, "c3", takes[2][0], "Change in value for NextEra shareholders, Dominion shareholders, and customers and advisers.",
                  [("NextEra shareholders", nee_loss), ("Dominion shareholders", d_gain), ("Customers and deal costs", other)])),
    ]
    find = P.section('<div class="takes">\n<h2>Key findings</h2>\n' + "".join(P.take(i, *t) + (P.fig(*figs[i - 1]) if i <= 3 else "") for i, t in enumerate(takes, 1)) + "</div>")
    data = {"base": I, "gov": M.GOV}
    dash = P.section('<h2 style="margin:0 0 .5rem">Change the deal</h2>\n<p style="max-width:68ch;color:var(--ink-soft)">Move the price, the savings, the bill credits or the market\'s view of Dominion, and see who comes out ahead. '
                     f'The model runs in your browser and matches the Excel file.</p>\n<div class="er-dash md-dash" data-deal></div>\n<script type="application/json" id="deal-data">{json.dumps(data, separators=(",", ":"))}</script>', "band", "explorer")

    watch = [("By 11 January 2027", "Virginia's decision. Its regulator's staff advised against the deal as first proposed, and the companies have since accepted most of the conditions."),
             ("About 29 January 2027", "South Carolina's decision, after a settlement worth $499 million to customers."),
             ("From 23 February 2027", "North Carolina's hearings. Federal energy and nuclear approvals are also open."),
             ("Second half of 2027", "Expected closing. If regulators block the deal, NextEra could owe Dominion $4.83 billion.")]
    for w, x in watch:
        d.st(w + " " + x, f"NextEra Energy (2026d, 2026e); {PX}")
    offer_now = 0.8138 * 82.25 + I["cash_ps"]
    d.st("$82.25 $65.65 31 Dec 2026", "StockAnalysis (2026)")
    side = (f"<p style=\"margin-bottom:1rem\">Dominion's holders gain {n(o['d_effect'], 'pct0')} in value but give up income. Each share would have {minus(o['d_eps_get'])} less 2028 earnings behind it and pay a {minus(o['d_div_get'])} lower dividend, before a one time {d.s('$0.41', PX)} in cash.</p>"
            f"<p>On 31 December 2026 Dominion closed at $65.65, {n(1 - 65.65 / offer_now, 'pct')} below the {n(offer_now, 'usd')} the deal was worth that day. So small a gap says investors expect it to close.</p>")
    status = P.section('<div class="er-two"><div><h2 style="margin:0 0 .5rem">What to watch</h2>' + P.table(["When", "What"], watch, num=False).replace("<table>", '<table class="text-cells wrap-first">') + f'</div><div><h2 style="margin:0 0 .5rem">The other side of the trade</h2>{side}</div></div>')

    path = P.table(["Base case", *map(str, M.YEARS)], [
        ["NextEra net income"] + [n(I[f"nee_ni_{y}"], "bn") for y in M.YEARS], ["Dominion net income"] + [n(o["d_ni"][y], "bn") for y in M.YEARS],
        ["Interest on cash used, after tax"] + [n(o["fund"][y], "bn") for y in M.YEARS], ["Bill credits, after tax"] + [n(o["credit"][y], "bn") for y in M.YEARS],
        ["Shares, combined (millions)"] + [n(o["sh"][y], "m") for y in M.YEARS], ["EPS, NextEra alone"] + [n(o["eps0"][y], "usd") for y in M.YEARS],
        ["EPS with Dominion, before credits"] + [n(o["eps_adj"][y], "usd") for y in M.YEARS], ["EPS with Dominion, after credits"] + [n(o["eps_all"][y], "usd") for y in M.YEARS]])
    tab = P.table(["Test", "2028 EPS before credits", "2028 EPS after credits", "Worth of a NextEra share", "Savings to break even"],
                  [[nm, n(t["acc_adj"][2028], "spct"), n(t["acc_all"][2028], "spct"), n(t["effect"], "spct"), bn1(t["even_savings"])] for nm, t in T])
    lo, hi = min(t["effect"] for _, t in T), max(t["effect"] for _, t in T)
    how = [("The model", f"<p>NextEra alone comes from <a href=\"nextera.html\">my NextEra report</a>, Dominion from its own forecast in the merger document. NextEra issues {n(o['new_sh'], 'm')} million shares: {d.s('0.8138', PX)} for each of the {n(o['d_sh'], 'm')} million Dominion shares its forecast implies by closing. "
            f"Interest is charged on the cash the deal uses. Goodwill of {d.s('$37.9 billion', PX)} does not reduce earnings, and regulated plant is not marked up, so there is no extra depreciation.</p>" + path),
           ("The value test", f"<p>Each company's 2028 earnings are valued at the multiple it had on 15 May 2026, the last prices without the deal in them. One time costs of {bn1(o['one_off'])} after tax come off, and the rest is divided by all shares. "
            "Every dollar of savings is valued at the combined multiple, as if it lasted, which is generous to the deal.</p>"),
           ("Every test", f"<p>Before credits the deal adds to 2028 earnings per share in every test, and after credits it subtracts unless there are none. A NextEra share is worth between {minus(hi)} and {minus(lo)} less throughout. Each test uses no savings.</p>" + tab),
           ("What the model gets wrong", f"<p>The bill credits keep changing. Virginia's share rose from {d.s('$1.78 billion', 'NextEra Energy (2026b)')} to {d.s('$1.87 billion', 'NextEra Energy (2026c)')} and its households would now be paid over four years, so the early loss would be smaller and last longer. The Governor's office asked for over {d.s('$5 billion', 'NextEra Energy (2026b)')}. South Carolina's newer settlement is not added, because the split by state is not published.</p>"
            "<p>A lower borrowing cost for Dominion and faster growth are real possible gains. I leave them out of the base case because neither has a published dollar figure. The first day fall in NextEra's shares also includes whatever else moved the market that day.</p>"
            f"<p>My NextEra report puts the 2028 gain at {d.s('3.2%', 'nextera.html')}. This model is stricter: it counts the shares Dominion still has to issue before closing, and the interest on the bill credits.</p>"),
           ("Reconciliation", "<p>The Python engine, the Excel model and the deal board are three separate builds, compared in every case, and a fourth calculation rebuilds the result from each shareholder's side. "
            f"The same share count and adjustments reproduce the companies' own combined accounts for 2025: {d.s('$3.19', PX)} a share against {d.s('$3.30', PX)} for NextEra alone. Every number on this page is traced to the model or a source. See <a href=\"projects/nextera-dominion/METHODOLOGY.md\">the methodology</a>.</p>"),
           ("Sources", P.refs(REFS))]
    brief = P.brief([("Business question", "NextEra is buying Dominion with its own shares. Are NextEra's existing shareholders better off, and if not, what would have to change?"),
                     ("Data", "Public: the joint merger proxy statement, Rule 425 filings, both companies' SEC filings and closing share prices. No licensed data."),
                     ("Method", "A merger model: new shares, combined earnings, one time costs, then value at the prices before the deal. Solved backwards for what each side needs, and tested eight ways."),
                     ("Tools", '<div class="meta"><span class="chip">Excel (formula driven merger model)</span><span class="chip">Python (engine and checks)</span><span class="chip">JavaScript</span><span class="chip">SEC filings</span></div>'),
                     ("What I would do next", "Put the final bill credits in once Virginia and South Carolina decide, then update both forecasts after the February 2027 results.")])
    body = (P.head(title + " | Patrik Vilbergsson", desc, STEM, STEM) + hero + find + dash + status + P.section(brief + P.how("The model year by year, the value test, every test and the sources", how))
            + P.foot("Data on this page: public filings by NextEra Energy and Dominion Energy and public market prices. An analytical study, not investment advice.", dash=False)
            .replace('<script src="main.js"></script>', '<script src="main.js"></script>\n<script src="projects/nextera-dominion/deal_dash.js" defer></script>'))
    return P.write(STEM, d, body)


if __name__ == "__main__":
    print("wrote", os.path.relpath(build(), REPO))
