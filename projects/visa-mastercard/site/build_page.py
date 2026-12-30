"""Writes visa-vs-mastercard.html and data/coverage.json (read by the Equity Research hub).

    python3 projects/visa-mastercard/site/build_page.py

Page parts (head, tables, sources) come from the utilities research builder, so the research section looks and is checked the
same way. Figures come from model.py through Doc.n(); facts typed from a filing go through Doc.s() with their source."""
import importlib.util, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
VM = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(VM))
sys.path.insert(0, VM)
import charts as CH  # noqa: E402
import model as M  # noqa: E402

_s = importlib.util.spec_from_file_location("er_pages", os.path.join(REPO, "projects", "equity-research", "site", "build_pages.py"))
P = importlib.util.module_from_spec(_s)
_s.loader.exec_module(P)
P.HERE = HERE
STEM, DATE = "visa-vs-mastercard", "24 Dec 2026"
XLSX = "projects/visa-mastercard/visa_mastercard_model.xlsx"
SEE = '<a href="projects/visa-mastercard/METHODOLOGY.md">the methodology</a>'
SHARED = 6  # the first six tests change something both companies share
VREL, MREL = "Visa (2026a)", "Mastercard (2026b)"
E = "https://www.sec.gov/Archives/edgar/data/"
REFS = [
    "CoinGlass. (2026). Stock prices, December 24, 2026 [Data set]. https://www.coinglass.com/stocks/V",
    "Damodaran, A. (2026). Implied equity risk premiums: December 1, 2026 [Data set]. NYU Stern School of Business. https://pages.stern.nyu.edu/~adamodar/New_Home_Page/home.htm",
    f"Mastercard Incorporated. (2024, November 13). Current report (Form 8-K): 2025 to 2027 performance objectives. {E}1141391/000114139124000211/ma-20241113.htm",
    f"Mastercard Incorporated. (2026a, February 11). Annual report on Form 10-K for 2025. {E}1141391/000114139126000013/ma-20251231.htm",
    f"Mastercard Incorporated. (2026b, October 29). Third quarter 2026 results and quarterly report on Form 10-Q. {E}1141391/000114139126000124/ma-20260930.htm",
    f"Mastercard Incorporated. (2026c, January 29). Fourth quarter and full year 2025 results (Form 8-K, Exhibit 99.1). {E}1141391/000114139126000003/ma12312025-exx991xearnings.htm",
    "Mastercard Incorporated. (2026d, October 29). Third quarter 2026 earnings call [Transcript]. The Motley Fool. https://www.fool.com/earnings/call-transcripts/2026/10/29/mastercard-ma-q3-2026-earnings-call-transcript/",
    "Mortgage News Daily. (2026, December 23). Daily newsletter: 10 year Treasury yield. https://www.mortgagenewsdaily.com/newsletter/n/20261223",
    "Payments Dive. (2026a, June 9). Court approves Visa-Mastercard settlement. https://www.paymentsdive.com/news/court-approves-visa-mastercard-settlement/822440/",
    "Payments Dive. (2026b, August 20). Visa, DOJ lawyers clash ahead of trial. https://www.paymentsdive.com/news/visa-doj-lawyers-clash-ahead-of-trial/828378/",
    "StockAnalysis. (2026). Statistics: Beta (5Y) [Data set]. https://stockanalysis.com/",
    "U.S. Securities and Exchange Commission. (2026). EDGAR company facts: Visa Inc. (CIK 1403161) and Mastercard Incorporated (CIK 1141391) [Data set]. https://data.sec.gov/",
    "Visa Inc. (2025, October 28). Fiscal fourth quarter and full year 2025 results. https://s1.q4cdn.com/050606653/files/doc_financials/2025/q4/Q4-2025-Earnings-Release_vF.pdf",
    "Visa Inc. (2026a, October 27). Fiscal fourth quarter and full year 2026 results. https://s1.q4cdn.com/050606653/files/content_files/4Q26-Earnings-Release_vFINAL.pdf",
    "Visa Inc. (2026b, October 27). Fiscal fourth quarter 2026 earnings call [Transcript]. https://s1.q4cdn.com/050606653/files/doc_financials/2026/q4/V-US-CORRECTED-TRANSCRIPT-Visa-Inc-V-US-Q4-2026-Earnings-Call-27-October-2026-500-ET-PM.pdf",
    f"Visa Inc. (2026c, November 5). Annual report on Form 10-K for fiscal 2026. {E}1403161/000140316126000134/v-20260930.htm",
]
# Services revenue: Visa fiscal years (2026c), Mastercard nine months and calendar 2025 (2026a, 2026b), $ millions
SV = {"V": {"now": 14200, "before": 10900, "rev": 45903, "rev_before": 40000}, "MA": {"now": 11334, "before": 9429, "rev": 27482, "rev_before": 23985, "ttm": 13315 - 9429 + 11334}}


def calc():
    R = M.results()
    o = {"R": R, "B": {c: R[c]["base"] for c in M.COS}, "need": {c: M.needed(c) for c in M.COS}, "tests": M.robustness(), "hist": M.history(), "five": dict(zip(M.COS, M.cagr(5))), "eq": M.margin_equal()}
    o["lead"] = o["need"]["MA"] - o["need"]["V"]
    o["five_lead"] = o["five"]["MA"] - o["five"]["V"]
    o["ret"] = {c: M.offered(c, R[c]["base"]["I"]["g"]) for c in M.COS}
    o["ret_five"] = {c: M.offered(c, o["five"][c]) for c in M.COS}
    o["last"] = o["hist"][-1]
    o["above"] = sum(1 for h in o["hist"][-20:] if h["lead"] > o["lead"])
    s = SV
    o["sv"] = {"V": {"g": s["V"]["now"] / s["V"]["before"] - 1, "rest": (s["V"]["rev"] - s["V"]["now"]) / (s["V"]["rev_before"] - s["V"]["before"]) - 1, "share": s["V"]["now"] / s["V"]["rev"]},
               "MA": {"g": s["MA"]["now"] / s["MA"]["before"] - 1, "rest": (s["MA"]["rev"] - s["MA"]["now"]) / (s["MA"]["rev_before"] - s["MA"]["before"]) - 1, "share": s["MA"]["ttm"] / 36288}}
    return o


def build():
    C, d = calc(), P.Doc(STEM)
    n, B, need = d.n, C["B"], C["need"]
    p1 = lambda v: n(v * 100, "d1")  # noqa: E731
    T = {t["name"]: t["lead"] for t in C["tests"]}
    sh = [t["lead"] for t in C["tests"][:SHARED]]
    own = [t["lead"] for t in C["tests"][SHARED:]]
    title = "Visa or Mastercard: Is the Faster Grower Still Worth Paying Up For?"
    lede = (f"Mastercard's share price needs revenue to grow {p1(C['lead'])} points a year faster than Visa's. It has done almost twice that over five years, "
            f"but its lead has shrunk from {p1(max(h['lead'] for h in C['hist'][-8:]))} points to {p1(C['last']['lead'])} in a year.")
    desc = ("Equity research on Visa (NYSE: V) and Mastercard (NYSE: MA) from public filings: the revenue growth each share price needs, how much faster Mastercard has to grow, "
            "fair value ranges, an Excel model and an interactive growth board.")
    stats = [(n(need["V"], "pct"), "growth a year Visa's price needs for five years"), (n(need["MA"], "pct"), "growth a year Mastercard's price needs"), (f"{p1(C['lead'])} points", "lead Mastercard's price needs"),
             (f"{p1(C['last']['lead'])} points", "Mastercard's lead in the year to September 2026")]
    down = '<div class="downloads">' + P.dl(d, "Excel model", XLSX, True, True) + '<a class="jump" href="#explorer">Jump to the growth board</a></div>'
    hero = (f'<section class="hero">\n<div class="wrap stack">\n{P.shell.logos("visa", "mastercard")}\n<p class="eyebrow">Financial services equity research, V against MA, data to {DATE}</p>\n<h1>{P.esc(title)}</h1>\n'
            f'<p class="lede">{lede}</p>\n{P.stats(stats)}\n{P.NEUTRAL}\n{down}\n</div>\n</section>\n')

    takes = [
        (f"The two prices ask for almost the same thing: {n(need['V'], 'pct')} and {n(need['MA'], 'pct')} growth",
         f"Both closed at record highs on 24 December. Both companies guide to low double digit growth, so I use {n(B['V']['I']['g'], 'pct0')} for Visa and {n(B['MA']['I']['g'], 'pct0')} for Mastercard. "
         f"At those rates each share is worth about a tenth less than its price, and each offers about {n((C['ret']['V'] + C['ret']['MA']) / 2, 'pct')} a year."),
        (f"Mastercard's lead was {p1(C['five_lead'])} points a year over five years. In the last year it was {p1(C['last']['lead'])}",
         f"It was above the {p1(C['lead'])} points the price needs at {n(C['above'], 'm')} of the last {d.s('20', 'count of quarters')} quarter ends, but not at the latest one. "
         f"Part of the 2025 peak was bought: acquisitions added {d.s('1 point', 'Mastercard (2026c)')} to Mastercard's growth that year."),
        ("Changing the shared assumptions hardly moves the lead. Changing one company alone does",
         f"Discount rate, long run growth and fade leave it between {p1(min(sh))} and {p1(max(sh))} points. "
         f"With each company's own cash record Mastercard needs no lead at all, and a {d.s('3 point', 'model.py tests()')} rise in one company's margin moves it by about {p1(abs(T['Mastercard' + chr(39) + 's margin rises 3 points'] - C['lead']))}. The gap is too small to call one share cheaper."),
        ("Visa's services, its fastest growing part, now grow faster than Mastercard's",
         f"Services such as fraud checks, data and advice grew {n(C['sv']['V']['g'], 'pct0')} at Visa and {n(C['sv']['MA']['g'], 'pct0')} at Mastercard. They are {n(C['sv']['V']['share'], 'pct0')} of Visa's revenue and {n(C['sv']['MA']['share'], 'pct0')} of Mastercard's. "
         "Each company draws the line around services itself, so read the direction, not the decimals."),
    ]
    figs = [
        ("Both prices need more than guidance and less than the last five years.", "Revenue growth a year for five years. The last five years start in the rebound after the pandemic.",
         CH.needs(d, "c1", takes[0][0], "Base case growth, growth the price needs and growth over the last five years.", [(M.NAMES[c], B[c]["I"]["g"], C["five"][c], need[c]) for c in M.COS])),
        ("Mastercard's growth lead over Visa, and what its price needs.", "Revenue of the last four quarters against the four before, Mastercard less Visa. Reported figures, with currency and acquisitions in them.",
         CH.lead_bars(d, "c2", takes[1][0], "Mastercard's growth lead at each quarter end since September 2019 against the lead its price needs.", C["hist"], C["lead"])),
        ("One changed assumption per row.", "Above the line: something both companies share. Below: something about one company, or different for each.",
         CH.tests(d, "c3", takes[2][0], "Lead Mastercard's price needs under twelve tests.", [(t["name"], t["lead"]) for t in C["tests"]], SHARED,
                  [("Last year", C["last"]["lead"], "naive"), ("Five years", C["five_lead"], "naive")])),
        ("Services against the rest of the business.", "Upper bar Visa, fiscal 2026. Lower bar Mastercard, first nine months of 2026 for growth, twelve months to September for the share.",
         P.pair_bars(d, "c4", takes[3][0], "Growth in services, growth in the rest and services as a share of revenue.",
                     [("Growth in services", C["sv"]["V"]["g"], C["sv"]["MA"]["g"]), ("Growth in the rest", C["sv"]["V"]["rest"], C["sv"]["MA"]["rest"]), ("Services, share of revenue", C["sv"]["V"]["share"], C["sv"]["MA"]["share"])],
                     0, 0.5, 0.1, ("Visa", "Mastercard")).replace(">+", ">")),
    ]
    for k in C["sv"].values():
        for v in k.values():
            n(v, "pct")
    find = P.section('<div class="takes">\n<h2>Key findings</h2>\n' + "".join(P.take(i, *t) + P.fig(*f) for i, (t, f) in enumerate(zip(takes, figs), 1)) + "</div>")
    data = {c: {"name": M.NAMES[c], "five": C["five"][c], "last": C["last"][c], **M.inputs(c)} for c in M.COS}
    dash = P.section('<h2 style="margin:0 0 .5rem">Set your own growth for each</h2>\n<p style="max-width:68ch;color:var(--ink-soft)">Drag each dot to the growth you believe in and see which share offers the better yearly return. '
                     f'The model runs in your browser and matches the Excel file.</p>\n<div class="er-dash bk-dash" data-cards></div>\n<script type="application/json" id="card-data">{json.dumps(data, separators=(",", ":"))}</script>', "band", "explorer")

    watch = [("Late January 2027", "Visa's first quarter and Mastercard's full year results. Mastercard gives its 2027 guidance. A lead below the one its price needs for a second quarter would matter."),
             ("Any day", "Ruling on the merchant settlement: US credit card fees 0.10 points lower for five years. The fees go to banks, but merchants could also turn some cards away."),
             ("Fiscal 2027", "About 25% of Visa's payments volume is up for renewal, against 20% in 2026. Renewals usually mean larger incentives to banks."),
             ("2028, likely", "Trial in the Justice Department's debit case against Visa. Mastercard is not a defendant.")]
    for w, x in watch:
        d.st(w + " " + x, "Visa (2026b); Mastercard (2026d); Payments Dive (2026a, 2026b)")
    change = (f"Mastercard looks the better value if its lead returns to the {p1(C['five_lead'])} points of the last five years: it would then offer {n(C['ret_five']['MA'], 'pct')} a year against {n(C['ret_five']['V'], 'pct')} for Visa, with both repeating their five year growth. "
              f"Visa looks better if the lead stays near {p1(C['last']['lead'])} points, unless Mastercard's margin rises. A gain of {p1(C['eq'])} points over five years would remove the need for any lead.")
    case = lambda c, s: C["R"][c][s]  # noqa: E731
    vals = P.table(["", "Visa", "Mastercard"], [[lab] + [f(c) for c in M.COS] for lab, f in [
        ("Share price", lambda c: n(B[c]["I"]["price"], "usd")), ("Fair value, bear", lambda c: n(case(c, "bear")["fair_value"], "usd0")), ("Fair value, base", lambda c: n(B[c]["fair_value"], "usd0")),
        ("Fair value, bull", lambda c: n(case(c, "bull")["fair_value"], "usd0")), ("Base value against the price", lambda c: n(B[c]["upside"], "spct")), ("Yearly return offered, base", lambda c: n(C["ret"][c], "pct"))]])
    value = P.section('<h2 style="margin:0 0 .5rem">What each share is worth</h2>\n<p style="max-width:68ch;color:var(--ink-soft)">Growth is two points lower in the bear case and two points higher in the bull case, and the margin moves two points the same way.</p>\n' + vals.replace("<table>", '<table class="wrap-first">')
                      + '<div class="er-two"><div><h3>What to watch</h3>' + P.table(["When", "What"], watch, num=False).replace("<table>", '<table class="text-cells wrap-first">') + f"</div><div><h3>What would change my mind</h3><p>{change}</p></div></div>")

    V, X = B["V"], B["MA"]
    pe = {"V": V["I"]["price"] / 13.27, "MA": X["I"]["price"] / (17.01 - 12.25 + 14.94)}
    side = P.table(["Twelve months to September 2026", "Visa", "Mastercard"], [
        ["Net revenue", n(V["I"]["rev"], "bn"), n(X["I"]["rev"], "bn")], ["Revenue growth", n(C["last"]["V"], "pct"), n(C["last"]["MA"], "pct")], ["Adjusted operating margin", n(V["m0"], "pct"), n(X["m0"], "pct")],
        ["Price to adjusted earnings", n(pe["V"], "x1"), n(pe["MA"], "x1")], ["Market value", n(V["mcap"], "bn0"), n(X["mcap"], "bn0")], ["Cash kept from adjusted profit, three years", n(M.conversion("V"), "pct"), n(M.conversion("MA"), "pct")],
        ["Legal costs, share of revenue, five years", n(M.legal("V"), "pct"), n(M.legal("MA"), "pct")]])
    path = P.table(["Base case", "2027", "2029", "2031", "2036"], [[f"{M.NAMES[c]}, {lab}"] + [n(B[c][k][i], f) for i in (0, 2, 4, 9)] for c in M.COS for lab, k, f in (("growth", "gs", "pct"), ("revenue", "rev", "bn"), ("free cash flow", "fcf", "bn"))])
    tab = P.table(["Test", "Visa needs", "Mastercard needs", "Lead, points"], [[t["name"], n(t["V"], "pct"), n(t["MA"], "pct"), p1(t["lead"])] for t in C["tests"]])
    for t in C["tests"]:
        d.st(t["name"], "model.py tests()")
    I = V["I"]
    how = [("Side by side", side),
           ("The model", f"<p>Revenue grows at one rate for five years, then fades in a straight line to {n(I['gt'], 'pct0')} by year ten. It earns today's adjusted operating margin, pays tax, and {n(I['conv'], 'pct0')} of the result becomes free cash flow, "
            f"with stock pay counted as a cost. Cash is discounted at {n(V['r'], 'pct')}: the {n(I['rf'], 'pct2')} Treasury yield plus {n(I['beta'], 'x')} times a {n(I['erp'], 'pct2')} equity risk premium. "
            "The same rate is used for both, because their published betas are almost equal and the companies face the same risks. Solving backwards gives the growth at which value equals the price.</p>" + path),
           ("Every test", tab),
           ("What the model gets wrong", f"<p>The level of the needed growth is soft: a discount rate one point lower cuts it to {n(C['tests'][1]['V'], 'pct')} for Visa and {n(C['tests'][1]['MA'], 'pct')} for Mastercard, inside guidance. The lead is steadier, but it rests on both companies turning profit into cash equally well. "
            "The growth history is as reported, so currency moves and acquisitions are in it. Visa's year ends in September and Mastercard's in December, so I use twelve months to September for both.</p>"
            f"<p>Both leave legal costs out of adjusted expenses. Over five years they came to {n(M.legal('V'), 'pct')} of Visa's revenue and {n(M.legal('MA'), 'pct')} of Mastercard's. I leave them out of the base case, because holders of Visa's class B shares carry much of the US cost, and test them above.</p>"),
           ("Reconciliation", f"<p>The Python engine, the Excel model and the tool on this page are three separate builds of the same model, compared in every case, and a fourth calculation follows the cash for twelve hundred years without a terminal value formula. Every number on this page is traced to the model or a source. See {SEE}.</p>"),
           ("Sources", P.refs(REFS))]
    brief = P.brief([("Business question", "Visa and Mastercard run the same business. How much faster does Mastercard have to grow to be worth its price as much as Visa is?"),
                     ("Data", f"Public: annual and quarterly filings, earnings releases and calls, quarterly revenue from SEC EDGAR, Treasury yields and Damodaran's equity risk premium. Closing prices of {DATE}. No licensed data."),
                     ("Method", "One discounted cash flow model for both, solved backwards for the growth each price needs. The difference is then compared with the lead Mastercard has had, and tested twelve ways."),
                     ("Tools", '<div class="meta"><span class="chip">Excel (formula driven model)</span><span class="chip">Python (engine and checks)</span><span class="chip">JavaScript</span><span class="chip">SEC EDGAR XBRL</span></div>'),
                     ("What I would do next", "Take currency and acquisitions out of the growth history, then rerun it after both report in January 2027.")])
    body = (P.head(title + " | Patrik Vilbergsson", desc, STEM, STEM) + hero + find + dash + value + P.section(brief + P.how("The side by side table, the model, every test and the sources", how))
            + P.foot("Data on this page: public filings, releases and calls by Visa and Mastercard and public market prices. An analytical study, not investment advice.", dash=False)
            .replace('<script src="main.js"></script>', '<script src="main.js"></script>\n<script src="projects/visa-mastercard/card_dash.js" defer></script>'))
    view = {"V": "Priced for more growth than it guides to", "MA": "Priced to keep growing faster than Visa"}
    with open(os.path.join(VM, "data", "coverage.json"), "w") as f:
        json.dump([{"slug": STEM, "logo": M.NAMES[c].lower(), "ticker": c, "name": M.NAMES[c], "sector": "banks", "price": B[c]["I"]["price"], "date": DATE, "base": B[c]["fair_value"],
                    "bear": case(c, "bear")["fair_value"], "bull": case(c, "bull")["fair_value"], "implied": need[c], "view": view[c]} for c in M.COS], f, indent=1)
    return P.write(STEM, d, body)


if __name__ == "__main__":
    print("wrote", os.path.relpath(build(), REPO))
