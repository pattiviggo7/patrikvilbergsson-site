"""Writes sports-teams.html and data/coverage.json (read by the Equity Research hub).

    python3 projects/sports-teams/site/build_page.py

Page parts (head, tables, sources) come from the utilities research builder, so the research section looks and is checked the
same way. Figures come from model.py through Doc.n(); facts typed from a source go through Doc.s() or Doc.st()."""
import importlib.util, json, os, sys
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
SP = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(SP))
sys.path.insert(0, SP)
import charts as CH  # noqa: E402
import model as M  # noqa: E402

_s = importlib.util.spec_from_file_location("er_pages", os.path.join(REPO, "projects", "equity-research", "site", "build_pages.py"))
P = importlib.util.module_from_spec(_s)
_s.loader.exec_module(P)
P.HERE = HERE
STEM, DATE = "sports-teams", "31 Dec 2026"
XLSX = "projects/sports-teams/sports_teams_model.xlsx"
SEE = '<a href="projects/sports-teams/METHODOLOGY.md">the methodology</a>'
ORDER = ["MSGK", "MANU", "MSGR", "BATRK"]  # widest gap first
E = "https://www.sec.gov/Archives/edgar/data/"
F = "https://www.forbes.com/"
REFS = [
    "Advisor Perspectives. (2026, December 31). Treasury yields snapshot: December 31, 2026. https://www.advisorperspectives.com/dshort/updates/2026/12/31/treasury-yields-snapshot-december-31-2026",
    f"Atlanta Braves Holdings, Inc. (2025, June 18). Investor day presentation (Form 8-K, Exhibit 99.1). {E}1958140/000155837025008713/batra-20250618xex99d1.htm",
    f"Atlanta Braves Holdings, Inc. (2026, November 4). Quarterly report on Form 10-Q and third quarter 2026 results. {E}1958140/000110465926122382/batra-20260930x10q.htm",
    "Big money: The most expensive sports team sales of 2026. (2026, December 30). 97.5 The Fanatic. https://975thefanatic.com/2026/12/30/big-money-the-most-expensive-sports-team-sales-of-2026/",
    "CNBC. (2026a, February 13). Official NBA team valuations 2026, as reported by NBC New York. https://www.nbcnewyork.com/nba/2026-nba-franchise-valuations/6453102/",
    "CNBC. (2026b, November 13). Official NHL team valuations 2026, as reported by The Hockey News. https://sports.yahoo.com/articles/canucks-ranked-15th-cnbc-2026-200034959.html",
    "CNBC. (2026c, March 13). Official MLB team valuations 2026, as reported by NBC Los Angeles. https://www.nbclosangeles.com/news/sports/mlb/mlb-franchise-valuations-2026/3860253/",
    "CNBC. (2026d, May 29). Official global soccer team valuations 2026, as reported by Yahoo Sports. https://sports.yahoo.com/articles/cnbc-soccer-franchise-valuations-2026-094923299.html",
    "Damodaran, A. (2026). Implied equity risk premiums: December 1, 2026 [Data set]. NYU Stern School of Business. https://pages.stern.nyu.edu/~adamodar/New_Home_Page/home.htm",
    f"Forbes. (2024 to 2026). Team valuation pages: Knicks, Rangers, Lightning, Rays and Trail Blazers [Data set]. {F}teams/new-york-knicks/",
    f"Forbes. (2026a, October 16). The most valuable NBA teams 2026. {F}sites/justinteitelbaum/2026/10/16/the-most-valuable-nba-teams-2026/",
    f"Forbes. (2026b, December 10). The NHL's most valuable teams 2026. {F}sites/justinteitelbaum/2026/12/10/the-nhls-most-valuable-teams-2026-hockey-has-its-first-5-billion-franchise/",
    f"Forbes. (2026c, March 20). Baseball's most valuable teams 2026. {F}sites/justinteitelbaum/2026/03/20/baseballs-most-valuable-teams-2026/",
    "Forbes. (2026d, May 29). The world's most valuable soccer teams 2026, as reported by Quartz. https://qz.com/most-valuable-soccer-clubs-2026-forbes",
    "Kaplan, D. (2026). The Angels sell for a record $4 billion. FanGraphs. https://blogs.fangraphs.com/the-angels-sell-for-a-record-4-billion/",
    "Major League Baseball lockout, 2026. (2026). In Wikipedia. https://en.wikipedia.org/wiki/2026_Major_League_Baseball_lockout",
    "Manchester United plc. (2026a, November 19). First quarter fiscal 2027 results. https://www.businesswire.com/news/home/20261119829643/en/Manchester-United-PLC-Reports-First-Quarter-Fiscal-2027-Results",
    f"Manchester United plc. (2026b, September 24). Annual report on Form 20-F for fiscal 2026. {E}1549107/000110465926110384/manu-20260630x20f.htm",
    f"MSG Knickerbockers Corp. (2026, November 6). Quarterly report on Form 10-Q. {E}1636519/000162828026071322/msgk-20260930.htm",
    f"MSG Rangers Corp. (2026, November 6). Quarterly report on Form 10-Q. {E}2132873/000162828026071325/msgr-20260930.htm",
    f"MSG Sports Corp. (2026, August 13). Fiscal 2026 results (Form 8-K, Exhibit 99.1). {E}1636519/000162828026056478/msgsportscorpex991forearni.htm",
    "Nacionale. (2026a). Ratcliffe can be made to sell in a full Man Utd takeover. https://www.nacionale.com/en/articles/what-happens-to-jim-ratcliffe-if-man-utd-is-sold-drag-along-clause-33-dollars",
    "Nacionale. (2026b). Are the Glazers delaying a Manchester United sale? https://www.nacionale.com/en/articles/is-man-utd-being-sold-saudi-consortium-takeover-bid-glazers-shares-rise",
    "Sportico. (2026a, December 9). Top 100 most valuable sports teams, as reported by Bleacher Report. https://bleacherreport.com/articles/25543289-cowboys-warriors-knicks-headline-sportico-list-2026s-top-100-most-valuable-sports-teams",
    "Sportico. (2026b, September 29). NHL franchise valuations 2026, as reported by Bleacher Report. https://bleacherreport.com/articles/25504524-maple-leafs-rangers-canadiens-top-sporticos-2026-nhl-franchise-valuations-full-rankings-revealed",
    "Sportico. (2026c, April 22). Club valuations 2026, as reported by RealGM. https://soccer.realgm.com/wiretap/12170/Madrid-Barca-Lead-2026-Club-Valuations-Premier-League-Dominate-List",
    "StockAnalysis. (2026). Share prices of December 31, 2026, betas and market values [Data set]. https://stockanalysis.com/stocks/msgk/history/",
    "Tribuna. (2026, November 21). Manchester United owe other clubs £416m in outstanding transfer fees. https://tribuna.com/en/news/2026-11-21-manchester-united-owe-other-clubs-416m-in-outstanding-transfer-fees-for-recent-signings/",
    "U.S. Securities and Exchange Commission. (2026). EDGAR company facts: MSG Knickerbockers Corp. (CIK 1636519) [Data set]. https://data.sec.gov/",
]
REFS += [
    "Forbes. (2024, December 20). The NHL's most valuable teams 2024. https://www.forbes.com/sites/brettknight/2024/12/20/the-nhls-most-valuable-teams-2024/",
    "Forbes. (2025, October 23). The most valuable NBA teams 2025. https://www.forbes.com/sites/justinteitelbaum/2025/10/23/the-most-valuable-nba-teams-2025/",
    "Lightning sell at $1.8B valuation, nearly double prior NHL record. (2024). Front Office Sports. https://frontofficesports.com/article/lightning-sell-at-1-8b-valuation-nearly-double-prior-nhl-record/",
    "MLB owners approve the sale of the Tampa Bay Rays. (2025). CBS Sports. https://www.cbssports.com/mlb/news/tampa-bay-rays-sale-mlb-owners-unanimously-approve-patrick-zalupski-deal-reportedly-worth-1-7-billion",
    "NHL approves Penguins sale to Hoffmann family. (2026). Sportico. https://www.sportico.com/business/team-sales/2026/nhl-approves-penguins-sale-hoffmann-family-1234936872/",
    "Owners club: The Timberwolves. (2026). FanClub Sports. https://fanclubsports.substack.com/p/owners-club-the-timberwolves-just",
    "Tucker, H. (2026, August 13). The Los Angeles Lakers' record $12.5 billion sale resets the market for sports teams. Forbes. https://www.forbes.com/sites/hanktucker/2026/08/13/the-los-angeles-lakers-record-125-billion-sale-resets-the-market-for-sports-teams/",
]
REFS = [r for r in REFS if not r.startswith("Kaplan")] + ["The Angels sell for a record $4 billion. (2026). FanGraphs. https://blogs.fangraphs.com/the-angels-sell-for-a-record-4-billion/"]
REFS.sort(key=lambda r: r.lower().removeprefix("the "))


def when(s, day=False):
    x = date.fromisoformat(s if len(s) > 7 else s + "-01")
    return f"{x.day} {x:%b %Y}" if day else f"{x:%b %Y}"


def build():
    d = P.Doc(STEM)
    n, R = d.n, M.results()
    B = {c: R[c]["base"] for c in M.COS}
    EST, D, H, T, prem = M.estimates(), M.deals(), M.history(), M.robustness(), M.deal_premium()
    K, U, A, G = B["MSGK"], B["MANU"], B["BATRK"], B["MSGR"]
    bn = lambda v: n(v, "bn")  # noqa: E731
    yr = lambda v: n(v, "d1") if v < 9.95 else n(v, "m")  # noqa: E731
    title = "What Does the Stock Market Say a Sports Team Is Worth?"
    lede = (f"The Knicks' share price values the team at {bn(K['implied'])}. Forbes says {bn(EST['MSGK']['Forbes'])}, and buyers of whole teams have lately paid more than Forbes's figures. "
            f"The price makes sense if a sale is about {yr(K['wait'])} years away. The Braves' price leaves almost no wait at all.")
    desc = ("Equity research on the four listed teams I cover, the New York Knicks (MSGK), New York Rangers (MSGR), Atlanta Braves (BATRK) and Manchester United (MANU): the team value inside each share price, "
            "against published estimates and real team sales, with fair value ranges, an Excel model and an interactive board.")
    stats = [(n(K["gap"], "pct0"), "Knicks, share price against the published value of the team"), (n(A["gap"], "pct0"), "Braves, the same comparison"),
             (n(prem, "spct").split(".")[0] + "%", "what buyers of whole teams paid against Forbes, median"), (f"{yr(K['wait'])} years", "wait for a sale that the Knicks' price assumes")]
    d.s(stats[2][0], "model.deal_premium()")
    down = '<div class="downloads">' + P.dl(d, "Excel model", XLSX, True, True) + '<a class="jump" href="#explorer">Jump to the waiting board</a></div>'
    hero = (f'<section class="hero photo">\n<div class="cover-photo"><img src="img/photos/stadium-wide.webp" alt="" width="1500" height="1130"></div>\n<div class="wrap stack">\n'
            f'<p class="eyebrow">Sports equity research, prices of {DATE}</p>\n<h1>{P.esc(title)}</h1>\n<p class="lede">{lede}</p>\n{P.stats(stats)}\n{P.NEUTRAL}\n{down}\n</div>\n</section>\n')

    above = sum(x["over"] > 0 for x in D)
    first = H[:4]
    w = lambda name: next(t for t in T if t["name"] == name)  # noqa: E731
    takes = [
        (f"Three of the four shares price the team well below its published value. The Braves' does not",
         f"I take market value, add debt, and remove cash and property. What is left is the team. The gap is {n(K['gap'], 'pct0')} for the Knicks, {n(U['gap'], 'pct0')} for Manchester United and {n(G['gap'], 'pct0')} for the Rangers. "
         f"For the Braves it is {n(A['gap'], 'pct0')}, after taking out {bn(A['I']['property'])} for the property around the ballpark, the company's own estimate."),
        (f"The published values do not look too high: {n(above, 'm')} of {n(len(D), 'm')} recent buyers paid more",
         f"The median buyer of control paid {n(prem, 'pct0')} more than Forbes's latest figure. Ten sales is a small sample, and values were rising between each list and each sale, so read the direction. "
         "My reading is that the gap comes less from the teams than from what a shareholder owns: a slice, with no say on when the team is sold."),
        (f"So each price holds a waiting time: {yr(K['wait'])} years for the Knicks, under one for the Braves",
         f"Until a sale, a holder earns little but growth in the team's value, which I put at {n(K['I']['g'], 'pct0')} a year against the {n(K['r'], 'pct')} investors want. Every year of waiting costs the difference. "
         f"The Braves' wait is the shortest in all {n(len(T), 'm')} tests. The Knicks' lead is less safe: with CNBC's older, lower value it falls to {yr(w('Lowest published value')['MSGK'])} years, below United's."),
        (f"The discount on the two New York teams has shrunk from a half to a third. Splitting them did not close it",
         f"MSG Sports owned both teams until {d.s('October 2026', 'MSG Rangers (2026)')}. Its shares priced them {n(-min(h['gap'] for h in first), 'pct0')} below Forbes at the widest, in June 2025, and {n(-H[-2]['gap'], 'pct0')} below a year later. "
         f"Two months after the split the two new shares together are {n(-H[-1]['gap'], 'pct0')} below. Part of the June 2026 figure is timing, because Forbes's values were then eight months old."),
    ]
    figs = [
        ("Team value inside each share price, against published values.", f"The tick is the middle estimate. Forbes, CNBC and Sportico for three teams, Forbes and CNBC for the Braves. Prices of {DATE}.",
         CH.values(d, "c1", takes[0][0], "Implied team value against the range of published values for four teams.",
                   [(M.SHORT[c], B[c]["implied"], R[c]["bear"]["I"]["team"], B[c]["I"]["team"], R[c]["bull"]["I"]["team"], B[c]["gap"]) for c in ORDER])),
        ("Price paid for control of a team, against Forbes.", "Sales agreed since October 2024 in the NBA, NHL and MLB. The Lakers were sold twice; the second sale awaits approval. The Angels' price includes a regional sports network.",
         CH.deals(d, "c2", takes[1][0], "Ten team sales compared with Forbes's value before each deal.", [(f"{x['team']}, {when(x['agreed'])}", x["over"]) for x in D], prem)),
        ("One changed assumption per row.", "A mark further left means the price leaves less time to wait.",
         CH.waits(d, "c3", takes[2][0], "Years until a sale that each share price assumes, under twelve tests.", [(t["name"], [t[c] for c in ORDER]) for t in T], [M.SHORT[c] for c in ORDER])),
        ("MSG Sports against Forbes's value of its two teams.", "30 June each year, against the lists published before that date. Last pair: both new companies together.",
         CH.history(d, "c4", takes[3][0], "Implied value and Forbes value of the Knicks and Rangers together at six dates.", [(when(h["date"]), h["implied"], h["forbes"], h["gap"]) for h in H])),
    ]
    find = P.section('<div class="takes">\n<h2>Key findings</h2>\n' + "".join(P.take(i, *t) + P.fig(*f) for i, (t, f) in enumerate(zip(takes, figs), 1)) + "</div>")
    data = {c: {"name": M.NAMES[c], "short": M.SHORT[c], "values": {"base": B[c]["I"]["team"], "low": R[c]["bear"]["I"]["team"], "high": R[c]["bull"]["I"]["team"], "deal": EST[c]["Forbes"] * (1 + prem)}, **M.inputs(c)} for c in M.COS}
    dash = P.section('<h2 style="margin:0 0 .5rem">How long would you wait?</h2>\n<p style="max-width:68ch;color:var(--ink-soft)">Drag each dot to the year you think the team will be sold. Left of the line, the share is worth more than it costs. '
                     f'The model runs in your browser and matches the Excel file.</p>\n<div class="er-dash bk-dash" data-teams></div>\n<script type="application/json" id="sport-data">{json.dumps(data, separators=(",", ":"), ensure_ascii=False)}</script>', "band", "explorer")

    watch = [("February 2027", "Until then, a full sale of Manchester United has to pay Jim Ratcliffe at least $33 a share, the price paid in 2024. Press reports in December of a Saudi led bid at $8bn to $10bn are not confirmed by the club."),
             ("Spring 2027", "The baseball lockout, which began on 2 December 2026. The owners want a salary cap. Lost games would hurt the Braves; a cap could raise team values."),
             ("Early 2027", "The NBA's vote on the $12.5bn Lakers sale, the best price test there is for the Knicks."),
             ("Autumn 2027", "The next Forbes lists. If the gap closes, it should be because the shares rise, not because the estimates fall.")]
    for a, x in watch:
        d.st(a + " " + x, "Nacionale (2026a, 2026b); lockout (2026); team sales of 2026")
    change = (f"The Knicks look cheap if a sale is nearer than the {yr(K['wait'])} years in the price: sold today at the published value, a share would be worth about {n(K['sold_today'], 'usd0')} before tax and costs, against {n(K['I']['price'], 'usd')}. "
              f"They look expensive if team values stop growing. The Braves need a sale soon, or property worth more than the company says: even my bull case of {n(R['BATRK']['bull']['fair_value'], 'usd0')} only about matches the price of {n(A['I']['price'], 'usd')}.")
    vals = P.table([""] + [M.NAMES[c] for c in ORDER], [[lab] + [f(c) for c in ORDER] for lab, f in [
        ("Share price", lambda c: n(B[c]["I"]["price"], "usd")), ("Fair value, bear", lambda c: n(R[c]["bear"]["fair_value"], "usd0")), ("Fair value, base", lambda c: n(B[c]["fair_value"], "usd0")),
        ("Fair value, bull", lambda c: n(R[c]["bull"]["fair_value"], "usd0")), ("Base value against the price", lambda c: n(B[c]["upside"], "spct")), ("Wait the price assumes, years", lambda c: n(B[c]["wait"], "d1"))]])
    value = P.section(f'<h2 style="margin:0 0 .5rem">What each share is worth</h2>\n<p style="max-width:68ch;color:var(--ink-soft)">The same wait for all four: {n(R["MSGK"]["bear"]["I"]["wait"], "m")} years and the lowest published value in the bear case, '
                      f'{n(K["I"]["wait"], "m")} years and the middle value in the base case, {n(R["MSGK"]["bull"]["I"]["wait"], "m")} years and the highest in the bull case.</p>\n' + vals.replace("<table>", '<table class="wrap-first">')
                      + '<div class="er-two"><div><h3>What to watch</h3>' + P.table(["When", "What"], watch, num=False).replace("<table>", '<table class="text-cells wrap-first">') + f"</div><div><h3>What would change my mind</h3><p>{change}</p></div></div>")

    bridge = P.table(["$ billions"] + [M.NAMES[c] for c in ORDER], [[lab] + [f(B[c]) for c in ORDER] for lab, f in [
        ("Market value", lambda b: n(b["mcap"], "bn")), ("Plus debt and other claims", lambda b: n(b["I"]["debt"], "bn")), ("Less cash", lambda b: n(b["I"]["cash"], "bn")), ("Less property", lambda b: n(b["I"]["property"], "bn")),
        ("Team value inside the price", lambda b: n(b["implied"], "bn")), ("Middle published value", lambda b: n(b["I"]["team"], "bn")), ("Gap", lambda b: n(b["gap"], "spct"))]])
    tab = P.table(["Test, years until a sale"] + [M.SHORT[c] for c in ORDER], [[t["name"]] + [n(max(t[c], 0), "d1") for c in ORDER] for t in T])
    for t in T:
        d.st(t["name"], "model.py tests()")
    I = K["I"]
    how = [("From share price to team value", bridge),
           ("The model", f"<p>A published value is what a whole team might fetch in a sale. I let it grow {n(I['g'], 'pct0')} a year until an assumed sale date, then discount it at {n(K['r'], 'pct')}: the {n(I['rf'], 'pct2')} Treasury yield plus {n(I['beta'], 'x')} times a {n(I['erp'], 'pct2')} equity risk premium. "
            "Property and cash are added and debt is taken off at today's value. Solving backwards gives the wait at which value equals the price. "
            f"The ten years in the base case are about the wait that explains the discount on both New York teams together in 2026, so it is the market's habit, not a forecast.</p>"),
           ("Every test", tab),
           ("What the model gets wrong", "<p>The wait is a way to read the discount, not the only cause. Head office costs, family control, tax on a sale and thin profits all push the same way, and the model puts them all into one number. "
            f"MSG Sports made {d.s('$28.9m', 'MSG Sports (2026)')} of operating profit on {d.s('$1.15bn', 'MSG Sports (2026)')} of revenue in fiscal 2026, so there is little income to hold for.</p>"
            f"<p>Published values are estimates, and the three publishers differ by up to {n(EST['MSGK']['Sportico'] / EST['MSGK']['CNBC'] - 1, 'pct0')} for the Knicks, mostly because CNBC's figure is from February, before the title and the second Lakers sale. Sportico's {d.s('$4.11bn', 'Bleacher Report, 18 March 2026')} for the Braves is left out because I could not confirm whether it includes property. "
            "The list of sales is the one I could find, not an official record. Manchester United's unpaid transfer fees are tested as debt but not in the base case.</p>"),
           ("Reconciliation", f"<p>The Python engine, the Excel model and the board on this page are three separate builds of the same model, compared in every case, and a fourth calculation walks the value forward year by year. Every number on this page is traced to the model or a source. See {SEE}.</p>"),
           ("Sources", P.refs(REFS))]
    brief = P.brief([("Business question", "Four big teams can be bought on the stock market. What does each share price say the team is worth, and what would have to be true for that to be right?"),
                     ("Data", f"Public: quarterly and annual filings, share prices of {DATE}, team values published by Forbes, CNBC and Sportico (estimates, cited), and press reports of ten team sales. No licensed data."),
                     ("Method", "Take the team value out of the share price, compare it with published values and real sales, then solve for the years of waiting that explain the gap. Tested twelve ways."),
                     ("Tools", '<div class="meta"><span class="chip">Excel (formula driven model)</span><span class="chip">Python (engine and checks)</span><span class="chip">JavaScript</span><span class="chip">SEC EDGAR XBRL</span></div>'),
                     ("What I would do next", "Separate head office costs from the wait for each company, and add Juventus and Borussia Dortmund to see whether European clubs carry the same discount.")])
    body = (P.head(title + " | Patrik Vilbergsson", desc, STEM, STEM) + hero + find + dash + value + P.section(brief + P.how("The bridge from price to team, the model, every test and the sources", how))
            + P.foot("Data on this page: public filings by the four companies, public market prices, and published estimates and reports of team values. An analytical study, not investment advice.", dash=False)
            .replace('<script src="main.js"></script>', '<script src="main.js"></script>\n<script src="projects/sports-teams/sport_dash.js" defer></script>'))
    view = {"MSGK": "Priced as if a sale is more than a decade away", "MSGR": "The smaller discount of the two New York teams", "BATRK": "Priced as if a sale is close", "MANU": "Takeover reports have not closed the gap"}
    with open(os.path.join(SP, "data", "coverage.json"), "w") as f:
        json.dump([{"slug": STEM, "logo": None, "ticker": c, "name": M.NAMES[c], "sector": "sports", "price": B[c]["I"]["price"], "date": DATE, "base": B[c]["fair_value"],
                    "bear": R[c]["bear"]["fair_value"], "bull": R[c]["bull"]["fair_value"], "implied": B[c]["wait"], "gap": B[c]["gap"], "view": view[c]} for c in M.COS], f, indent=1)
    return P.write(STEM, d, body)


if __name__ == "__main__":
    print("wrote", os.path.relpath(build(), REPO))
