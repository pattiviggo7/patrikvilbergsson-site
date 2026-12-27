"""The words, tables and charts of the oil research, shared by the web pages (site/build_pages.py) and the PDF reports
(reports/build_reports.py). Figures come from model.py or data/*.csv through Doc.n(); facts typed from a filing go through
Doc.s() with their source, so checks.py can trace every number a reader sees."""
import html

import charts as CH
import model as M

esc = html.escape
COS, PLAN = M.COS, M.PLAN
STEM = {"XOM": "exxonmobil", "CVX": "chevron", "COP": "conocophillips"}
LEGAL = {"XOM": "ExxonMobil Holdings Corporation", "CVX": "Chevron Corporation", "COP": "ConocoPhillips"}
FILE = {"XOM": "ExxonMobil", "CVX": "Chevron", "COP": "ConocoPhillips"}


def calc():
    """Everything the pages use, computed once."""
    R = M.results()
    B = {c: R[c]["base"] for c in COS}
    hist = {c: [{k: float(v) if k != "company" else v for k, v in r.items()} for r in M.read("history.csv") if r["company"] == c] for c in COS}
    seg = {c: {r["segment"]: {k: float(r[k]) for k in ("fy2024", "fy2025", "ytd2025", "ytd2026")} for r in M.read("segments.csv") if r["company"] == c} for c in COS}
    rob = M.robustness()
    o = {"R": R, "B": B, "X": M.cross_checks(B), "hist": hist, "seg": seg, "rob": rob, "bt": {c: M.backtest(c) for c in COS},
         "growth": {c: M.growth_value(c) for c in COS}, "need": {c: M.delivery_needed(c) for c in COS}, "ret": {c: M.implied_return(c) for c in COS},
         "willow": M.willow_value(), "willow_delay": M.willow_delay(), "tengiz": {c: M.tengiz_value(c) for c in COS}, "shocks": {c: M.shocks(c) for c in COS},
         "facts": {(r["company"], r["key"]): r for r in M.read("facts.csv")}}
    o["at"] = {c: {p: M.run(c, "base", brent_lr=p)["fair_value"] for p in (60, 76)} for c in COS}
    o["div"] = {c: {y: M.real(B[c], M.dividend_breakeven(B[c], y), y) for y in PLAN} for c in COS}
    # Chevron with no cash from Tengiz after 2033: the oil price its share price would then need
    o["cvx_no_tengiz"] = B["CVX"]["implied"] + o["tengiz"]["CVX"] / B["CVX"]["slope"]
    # Chevron's cash after capital spending and the dividend in 2028, before any buyback
    o["cvx_left"] = B["CVX"]["fcf"][2028] - B["CVX"]["I"]["dps"] * B["CVX"]["I"]["shares"]
    f = {c: {r["key"]: float(r["value"]) for r in M.read("facts.csv") if r["company"] == c} for c in COS}
    o["f"] = f
    o["life"] = {c: f[c]["reserves"] / (f[c]["prod_2025"] * 365 / 1e6) for c in COS}
    o["ref"] = {c: f[c]["ref_ytd2026"] - f[c]["ref_ytd2025"] for c in ("XOM", "CVX")}
    o["ups"] = {c: f[c]["ups_ytd2026"] - f[c]["ups_ytd2025"] for c in COS}
    o["capture"] = f["XOM"]["price_effect"] / (94.05 - (75.66 + 67.82 + 69.07) / 3) * 4 / 3
    return o


def fact(d, C, co, key, kind):
    r = C["facts"][(co, key)]
    return d.n(float(r["value"]), kind, r["source"])


# ------------------------------------------------------------------ sector
def sector(d, C):
    B, n = C["B"], d.n
    x, c, p = (B[k] for k in COS)
    lr = x["I"]["brent_lr"]
    names = [("ExxonMobil", "dot"), ("ConocoPhillips", "dot short"), ("Chevron", "dot big")]
    top = sum(1 for r in C["rob"] if r["CVX"] > max(r["XOM"], r["COP"]))
    assert top == len(C["rob"])
    t = [
        (f"The futures market prices late 2028 oil at {d.s('$71', 'ICE futures 18 Dec 2026')}, not today's {d.s('$90', 'ICE futures 18 Dec 2026')}",
         f"In 2026 dollars that is about {n(lr, 'usd0')}. ExxonMobil's share price needs {n(x['implied'], 'usd0')} for good, ConocoPhillips' {n(p['implied'], 'usd0')}, "
         f"Chevron's {n(c['implied'], 'usd0')}. Two of the three are priced for the futures curve. Chevron is priced for something better."),
        (f"Chevron needs the highest oil price in all {len(C['rob'])} tests",
         "Changing the discount rate, the share of the plan that arrives, the oil sensitivity or the cost of projects moves all three together. "
         "ExxonMobil and ConocoPhillips swap places in some tests, so I draw no conclusion between those two."),
        ("A large part of 2026's extra profit came from refining, which futures cannot tell you about",
         f"Refining and fuels added {n(C['ref']['XOM'], 'bn')} to ExxonMobil's nine month earnings, more than the {n(C['ups']['XOM'], 'bn')} from oil and gas production. "
         f"At Chevron the split was {n(C['ref']['CVX'], 'bn')} and {n(C['ups']['CVX'], 'bn')}. In the model half of a year's refining gain carries into 2027 and none after."),
        ("Behind each oil price is a different bet",
         f"ExxonMobil: a growth plan still to be delivered, {n(C['growth']['XOM'], 'usd0')} of the {n(x['fair_value'], 'usd0')} value. Chevron: a Kazakh oil field whose licence ends in "
         f"{d.s('2033', 'Chevron 10-K')}, {n(C['tengiz']['CVX'], 'usd0')} a share. ConocoPhillips: one Alaskan project, Willow, {n(C['willow'], 'usd0')} a share."),
    ]
    order = {"XOM": 0, "COP": 1, "CVX": 2}
    figs = [
        ("Two share prices sit near the futures curve; Chevron's needs more.", "Upper dots: Brent futures by delivery date, and the late 2028 price in 2026 dollars. Lower dots: the long run Brent price at which my fair value equals the share price.",
         CH.strip(d, "c1", t[0][0], "Futures prices by date and the oil price each share price needs.",
                  [("Feb 2027", 90.02), ("Dec 2027", 75.68), ("Dec 2028", 71.03), ("in 2026 $", lr)],
                  sorted([(M.NAMES[k], B[k]["implied"]) for k in COS], key=lambda q: q[1]))),
        ("Chevron is furthest right in every row.", "Long run Brent each share price needs, one changed assumption per row.",
         CH.dots(d, "c2", t[1][0], "Oil price needed by each company under each test.",
                 [(r["name"], [r[k] for k in sorted(COS, key=order.get)]) for r in C["rob"]], names, 50, 85, 5)),
        ("Refining added more than production at ExxonMobil.", "Change in nine month earnings, 2025 to 2026, as reported.",
         CH.pairs(d, "c3", t[2][0], "Change in production and refining earnings, $ billions.",
                  [(M.NAMES["XOM"], C["ups"]["XOM"] / 1000, C["ref"]["XOM"] / 1000), (M.NAMES["CVX"], C["ups"]["CVX"] / 1000, C["ref"]["CVX"] / 1000),
                   (M.NAMES["COP"], C["ups"]["COP"] / 1000, None)], ("Production", "Refining"), 9, 3, "Change in nine month earnings, $ billions")),
        None,
    ]
    return {"title": "Which Oil Price Is Each US Oil Major Paying For?",
            "lede": f"Oil trades near {d.s('$90', 'ICE futures')}, but nobody values an oil company on that. ExxonMobil's share price needs {n(x['implied'], 'usd0')} oil in the long run, "
                    f"ConocoPhillips' {n(p['implied'], 'usd0')} and Chevron's {n(c['implied'], 'usd0')}.",
            "takes": [(a, b, f) for (a, b), f in zip(t, figs)],
            "stats": [(n(x["implied"], "usd0"), "long run Brent ExxonMobil's price needs"), (n(p["implied"], "usd0"), "for ConocoPhillips"), (n(c["implied"], "usd0"), "for Chevron")]}


def compare_table(d, C):
    B, X, n = C["B"], C["X"], d.n
    row = lambda lab, f: [lab] + [f(k) for k in COS]  # noqa: E731
    return ["", "ExxonMobil", "Chevron", "ConocoPhillips"], [
        row("Share price, 18 Dec 2026", lambda k: n(B[k]["I"]["price"], "usd")),
        row("Base fair value", lambda k: n(B[k]["fair_value"], "usd")),
        row(f"Value at {d.s('$60', 'range')} to {d.s('$76', 'range')} oil", lambda k: f"{n(C['at'][k][60], 'usd0')} to {n(C['at'][k][76], 'usd0')}"),
        row("Bear to bull case", lambda k: f"{n(C['R'][k]['bear']['fair_value'], 'usd0')} to {n(C['R'][k]['bull']['fair_value'], 'usd0')}"),
        row("Long run Brent the price needs", lambda k: n(B[k]["implied"], "usd1")),
        row("Return the price offers at base oil", lambda k: n(C["ret"][k], "pct")),
        row("Effect of $1 of oil on value, share of price", lambda k: n(B[k]["slope"] / B[k]["I"]["price"], "pct")),
        row("Brent that pays capex and dividend, 2028", lambda k: n(C["div"][k][2028], "usd0")),
        row("Proved reserves, years of output", lambda k: n(C["life"][k], "d1")),
        row("Enterprise value / 2028E cash flow", lambda k: n(X[k]["ev_dacf"], "x1"))]


INDUSTRY_REFS = ("dunnahoe", "cmb")


def industry(d, C):
    """Industry overview, the same text in the sector page and the three reports."""
    return [
        ("Where the oil price stands", f"The conflict in the Gulf took oil off the market through the Strait of Hormuz in 2026. Brent averaged {d.s('$104.52', 'COP supplemental')} in the second quarter "
         f"against {d.s('$69.06', 'COP supplemental')} for all of 2025. The U.S. Energy Information Administration expects exports to recover by mid 2027 and Brent to average "
         f"{d.s('$85', 'EIA STEO')} in 2027, ending the year at {d.s('$77', 'EIA STEO')}. Futures agree: {d.s('$90.02', 'ICE')} for February 2027, {d.s('$71.03', 'ICE')} for December 2028."),
        ("Why the long run price is what matters", f"The four years to 2030 are only about a fifth of each company's value here. The rest depends on cash flow after 2030, so a year of "
         f"{d.s('$90', 'ICE')} oil is worth far less than one more dollar on the price that lasts."),
        ("How the companies compete", "Oil is a commodity: nobody sets the price, so the winners are those with the lowest cost barrels and the discipline to stop spending. "
         "Scale helps in Guyana, liquefied gas and refining, where projects cost billions and take years. The main outside threats are OPEC+ supply, governments that change terms, and slower demand as transport electrifies.")]


FORCES = [("Rivalry", "High", "One world price, so companies compete on cost and on which projects they skip"),
          ("New entrants", "Low", "Large projects need billions and decades of experience; US shale is the exception"),
          ("Suppliers and host states", "High", "Governments own the oil outside the US and can change terms: see Tengiz"),
          ("Buyers", "Low", "Refiners and traders are many; no buyer sets the price"),
          ("Substitutes", "Rising", "Electric transport and efficiency slow demand growth, mostly after 2030")]


# ------------------------------------------------------------------ companies
def company(d, C, co):
    B, n, f = C["B"][co], d.n, C["f"][co]
    I, nm, P = B["I"], M.NAMES[co], B["I"]["price"]
    R, sh, bt = C["R"][co], C["shocks"][co], C["bt"][co]
    F = lambda k, kind="x": fact(d, C, co, k, kind)  # noqa: E731
    lr = n(I["brent_lr"], "usd0")
    hist = [(int(h["year"]), (h["cfo"] - h["capex"]) / 1000) for h in C["hist"][co]]
    pay = [(h["div"] + h["bb"]) / 1000 for h in C["hist"][co]]
    fc = [(y, B["fcf"][y] / 1000) for y in PLAN]
    o = {"co": co, "name": nm, "implied": n(B["implied"], "usd0")}
    lo_v = 20 * int((R["bear"]["fair_value"] - 5) // 20)
    hi_v = 20 * (int(max(R["bull"]["fair_value"], C["at"][co][76]) // 20) + 1)
    rng = CH.ranges(d, "c3", f"{nm}: value by method", f"Value a share under each method against the {n(P, 'usd')} price.",
                    [(f"Oil at {d.s('$60', 'range')} to {d.s('$76', 'range')}", C["at"][co][60], C["at"][co][76], B["fair_value"], True),
                     ("Bear to bull case", R["bear"]["fair_value"], R["bull"]["fair_value"], B["fair_value"], False),
                     ("Peers' cash flow multiple", C["X"][co]["multiple_value"], C["X"][co]["multiple_value"], None, False)], P, lo_v, hi_v, 40 if hi_v - lo_v > 160 else 20)
    rng_fig = ("The solid bar is the range I would defend.", "Solid bar: base case with long run Brent from $60 to $76. The multiple is a cross check and has no weight.", rng)
    d.s("$60", "range"), d.s("$76", "range")
    top = {"XOM": 60, "CVX": 40, "COP": 20}[co]
    cash_fig = lambda cid, lead: (lead, "Operating cash flow less capital expenditure, $ billions. 2026 is left out because the year is not reported yet. 2027 and 2028 use futures prices.",  # noqa: E731
                                  CH.cash(d, cid, f"{nm}: free cash flow", "Free cash flow reported 2019 to 2025 and modelled 2027 to 2030.", hist, fc, pay, top, {"XOM": 20, "CVX": 10, "COP": 5}[co]))
    order = sorted(COS, key=lambda k: C["B"][k]["implied"])
    if co == "XOM":
        g = C["growth"][co]
        o["title"] = f"ExxonMobil: Priced for {n(B['implied'], 'usd0')} Oil, If the 2030 Plan Arrives"
        o["lede"] = (f"At long run oil of {lr} ExxonMobil is worth {n(B['fair_value'], 'usd0')} a share against a price of {n(P, 'usd')}. "
                     f"More than half of that value is growth the company has promised and not yet delivered.")
        o["takes"] = [
            (f"{n(g, 'usd0')} of the {n(B['fair_value'], 'usd0')} is growth still to come",
             f"Management plans {F('plan_cf', 'bn0')} more yearly cash flow by 2030 than in 2024. I count {n(I['delivery'], 'pct0')} of it. The share price needs {n(C['need'][co], 'pct0')}, so there is little room for a miss.",
             ("Without new growth the shares would be worth about half the price.", "Base case value a share, split into today's business and planned growth after 2025.",
              CH.bridge(d, "c1", "ExxonMobil: what the value is made of", "Value a share from today's business and from planned growth.",
                        [("Business as|of 2025", B["fair_value"] - g, "start"), ("Planned growth,|85% delivered", g, "add"), ("Fair value", B["fair_value"], "total")], P, 200, 50))),
            ("Refining added more to 2026 profit than production did",
             f"Energy Products earned {n(C['ref'][co], 'bn')} more in nine months than a year earlier, production {n(C['ups'][co], 'bn')} more. Higher oil prices were worth about "
             f"{n(C['capture'], 'm')} million dollars a year for each $1, against the {F('sens', 'm')} million in the company's own rule of thumb.",
             cash_fig("c2", "2027 still leans on refining margins that will not last.")),
            (f"The dividend is safe down to about {n(C['div'][co][2028], 'usd0')} oil",
             f"In 2028 capital spending and the dividend are covered at that price in 2026 dollars, the lowest of the three. The {F('buyback_2027', 'bn0')} of buybacks planned for 2027 is the part that would flex.",
             rng_fig),
            (f"My model says ExxonMobil should have made {n(abs(bt[2026]['gap_pct']), 'pct0')} more cash in 2026",
             f"The same model was {n(bt[2025]['gap_pct'], 'pct0')} too low for 2025. Lost Middle East volumes explain part of the shortfall. It is the weakest of my three backtests and the reason to watch cash flow, not earnings.", None)]
        d.s("85%", "delivery input")
    elif co == "CVX":
        tz = C["tengiz"][co]
        o["title"] = f"Chevron: A Price That Needs {n(B['implied'], 'usd0')} Oil and a Deal in Kazakhstan"
        o["lede"] = (f"At long run oil of {lr} Chevron is worth {n(B['fair_value'], 'usd0')} a share against a price of {n(P, 'usd')}. "
                     f"And {n(tz, 'usd0')} of that value comes from one field after its licence runs out in {d.s('2033', 'Chevron 10-K')}.")
        o["takes"] = [
            (f"Tengiz after {d.s('2033', 'Chevron 10-K')} is worth {n(tz, 'usd0')} a share, and is not yet Chevron's",
             f"Chevron expects {F('tengiz', 'bn0')} of free cash flow from the Kazakh field in 2026 at {d.s('$70', 'Q4 2025 call')} oil. Kazakhstan reportedly wants {F('tengiz_ask', 'bn0')} "
             f"and a larger state stake to extend. With no extension at all, the share price would need {n(C['cvx_no_tengiz'], 'usd0')} oil.",
             ("Take Tengiz out after 2033 and the gap to the price more than doubles.", "Base case value a share. The outlined bar is the part of the value that depends on an extension; zero is the worst case, not a forecast.",
              CH.bridge(d, "c1", "Chevron: value with and without a Tengiz extension", "Base value, the part from Tengiz after 2033, and value without it.",
                        [("Fair value", B["fair_value"], "total"), ("Of which Tengiz|after 2033", tz, "part"), ("Without an|extension", B["fair_value"] - tz, "start")], P, 250, 50))),
            (f"Chevron needs the highest oil price in all {len(C['rob'])} tests",
             f"The price needs {n(B['implied'], 'usd1')} oil, or {n(C['need'][co], 'pct0')} of the planned growth at {lr}. At that oil price it offers a return of {n(C['ret'][co], 'pct')} a year, "
             f"against {n(C['ret']['XOM'], 'pct')} for ExxonMobil and {n(C['ret']['COP'], 'pct')} for ConocoPhillips.", rng_fig),
            ("The plan itself looks believable",
             f"The company's plan, moved to actual oil prices, explains 2026 cash flow to within {n(abs(bt[2026]['gap_pct']), 'pct0')}, once the refining gain is added. That is one year, not proof. "
             "My disagreement is with the price, not with management.", cash_fig("c2", "Cash flow after 2027 has to cover the dividend without a refining boom.")),
            (f"The dividend needs about {n(C['div'][co][2028], 'usd0')} oil, the thinnest cushion of the three",
             f"That is the 2028 price, in 2026 dollars, that pays for capital spending and the dividend, against {n(C['div']['XOM'][2028], 'usd0')} at ExxonMobil. At {lr} about {n(C['cvx_left'], 'bn')} is left for buybacks in 2028, "
             f"below the {F('buyback_low', 'bn0')} bottom of the company's own range.", None)]
    else:
        w = C["willow"]
        o["title"] = f"ConocoPhillips: Fairly Priced for {n(B['implied'], 'usd0')} Oil, With {n(w, 'usd0')} Riding on Willow"
        o["lede"] = (f"At long run oil of {lr} ConocoPhillips is worth {n(B['fair_value'], 'usd0')} a share against a price of {n(P, 'usd')}. "
                     f"More than a quarter of that value is one Alaskan project that has not produced a barrel.")
        o["takes"] = [
            (f"Willow is {n(w, 'usd0')} of the {n(B['fair_value'], 'usd0')}",
             f"First oil is due in early 2029 and management expects {F('willow_fcf', 'bn0')} of yearly free cash flow from it. A year's delay costs only {n(C['willow_delay'], 'usd')} a share. "
             "What would hurt is a project that earns less than planned.",
             ("Without Willow the shares would be worth well under the price.", "Base case value a share, split into the rest of the company and Willow at 85% of plan.",
              CH.bridge(d, "c1", "ConocoPhillips: what the value is made of", "Value a share without Willow, Willow, and the total.",
                        [("Everything|else", B["fair_value"] - w, "start"), ("Willow, 85%|of plan", w, "add"), ("Fair value", B["fair_value"], "total")], P, 150, 50))),
            ("Cash flow goes sideways until 2029",
             f"Free cash flow is {n(B['fcf'][2027], 'bn')} in 2027 at futures prices and {n(B['fcf'][2028], 'bn')} in 2028 as oil falls, then {n(B['fcf'][2029], 'bn')} once Willow starts. "
             f"The company returns {F('payout', 'pct0')} of operating cash flow, so buybacks shrink first.",
             cash_fig("c2", "The step up arrives in 2029, not before.")),
            ("It is the purest bet on oil of the three",
             f"One dollar on long run Brent moves the value by {n(B['slope'] / P, 'pct')} of the price, against {n(C['B']['XOM']['slope'] / C['B']['XOM']['I']['price'], 'pct')} at ExxonMobil. "
             f"The company publishes no figure in its filings, so I measured it: about {n(I['sens'], 'm')} million dollars a year for each $1, from seven quarters of its own results. That is a small sample.", rng_fig),
            ("The price is within reach of fair value on every reading but one",
             f"The base case is {n(B['upside'], 'spct')}. The model explains 2026 cash flow to within {n(abs(bt[2026]['gap_pct']), 'pct0')}. On the other two companies' cash flow multiple it would be worth "
             f"{n(C['X'][co]['multiple_value'], 'usd0')}, but they own refineries and it does not.", None)]
        d.s("85%", "delivery input")
    o["stats"] = [(f"{n(C['at'][co][60], 'usd0')} to {n(C['at'][co][76], 'usd0')}", f"estimated fair value with long run oil at {d.s('$60', 'range')} to {d.s('$76', 'range')}, base {n(B['fair_value'], 'usd0')}"),
                  (n(B["implied"], "usd0"), f"long run oil the {n(P, 'usd')} price needs (18 Dec 2026)"),
                  (n(C["ret"][co], "pct"), f"yearly return the price offers if oil settles at {lr}")]
    return o


BUSINESS = {
    "XOM": lambda d, F: (f"The largest US oil company. It produced {F('prod_2025', 'm')} thousand barrels of oil equivalent a day in 2025, about two thirds of it from the Permian Basin, Guyana and liquefied gas, "
                         f"and runs one of the largest refining and chemical systems. On 1 July 2026 it moved its legal home from New Jersey to Texas under a new parent, ExxonMobil Holdings Corporation.",
                         [f"Permian Basin: {d.s('1.6', '10-K')} million barrels a day in 2025, planned to reach about {d.s('2.5', '10-K')} million by 2030",
                          "Guyana: operator of the Stabroek block, with four production ships running and more approved",
                          "Liquefied gas: Golden Pass in Texas started in 2026; Papua New Guinea and Mozambique are next",
                          f"Costs: {F('savings', 'bn')} of yearly savings since 2019, with {F('savings_target', 'bn0')} planned by 2030"]),
    "CVX": lambda d, F: (f"The second largest US oil company. It produced {F('prod_2025', 'm')} thousand barrels of oil equivalent a day in 2025, {d.s('12%', '10-K')} more than in 2024, mostly from buying Hess in July 2025. "
                         f"Refining is smaller than ExxonMobil's: {d.s('1.8', '10-K')} million barrels a day of capacity including affiliates.",
                         [f"Guyana: {d.s('30%', '10-K')} of the Stabroek block, bought with Hess and operated by ExxonMobil",
                          f"Kazakhstan: {d.s('50%', '10-K')} of Tengizchevroil, whose concession expires in {d.s('2033', '10-K')}; its oil leaves through a pipeline that crosses Russia",
                          "United States: Permian, Gulf of America and Bakken, about half of output",
                          f"Venezuela: joint ventures plan to invest {F('venezuela', 'bn0')} over five years"]),
    "COP": lambda d, F: (f"The largest US company that only finds and produces oil and gas. It produced {F('prod_2025', 'm')} thousand barrels of oil equivalent a day in 2025, {d.s('20%', '10-K')} more than in 2024 after buying Marathon Oil. "
                         "It owns no refineries, so nothing cushions a fall in the oil price.",
                         ["Lower 48: more than 60% of output, led by the Permian Basin",
                          "Alaska: Willow, first oil planned for early 2029; module building was more than 75% complete in the third quarter of 2026",
                          "Canada: the Surmont oil sands project",
                          f"Liquefied gas: stakes in Qatar and Port Arthur, and {d.s('13', 'Q3 2026 release')} million tonnes a year of purchase deals"])}


def business(d, C, co):
    if co == "COP":
        d.s("75%", "Q3 2026 release"), d.s("60%", "10-K: Lower 48 1,484 of 2,375 MBOED")
    return BUSINESS[co](d, lambda k, kind="x": fact(d, C, co, k, kind))


def segments(d, C, co):
    rows = [[esc(s)] + [d.n(v[k] / 1000, "d1") for k in ("fy2024", "fy2025", "ytd2025", "ytd2026")] for s, v in C["seg"][co].items()]
    rows.append(["Total"] + [d.n(sum(v[k] for v in C["seg"][co].values()) / 1000, "d1") for k in ("fy2024", "fy2025", "ytd2025", "ytd2026")])
    return ["Earnings, $ billions", "2024", "2025", "9M 2025", "9M 2026"], rows


def history(d, C, co):
    H = C["hist"][co]
    b = lambda k: [d.n(h[k] / 1000, "d1") for h in H]  # noqa: E731
    return [""] + [str(int(h["year"])) for h in H], [
        ["Operating cash flow, $bn"] + b("cfo"), ["Capital expenditure, $bn"] + b("capex"),
        ["Free cash flow, $bn"] + [d.n((h["cfo"] - h["capex"]) / 1000, "d1") for h in H],
        ["Dividends and buybacks, $bn"] + [d.n((h["div"] + h["bb"]) / 1000, "d1") for h in H],
        ["Net income, $bn"] + b("ni"), ["Earnings a share"] + [d.n(h["eps"], "x") for h in H], ["Ordinary dividends a share" if co == "COP" else "Dividends a share"] + [d.n(h["dps"], "x") for h in H]]


def forecast(d, C, co):
    B = C["B"][co]
    b = lambda k: [d.n(B[k][y] / 1000, "d1") for y in PLAN]  # noqa: E731
    return ["$ billions unless stated"] + [f"{y}E" for y in PLAN], [
        ["Brent, dollars a barrel"] + [d.n(B["brent"][y], "usd0") for y in PLAN], ["Brent in the company's plan"] + [d.n(B["ref"][y], "usd0") for y in PLAN],
        ["Cash flow at the plan's price"] + b("plan"), ["Effect of the oil price"] + [d.n(B["sens"][y] * (B["brent"][y] - B["ref"][y]) / 1000, "d1") for y in PLAN],
        ["Extra refining"] + b("windfall"), ["Operating cash flow"] + b("cfo"), ["Capital expenditure"] + b("capex"), ["Free cash flow"] + b("fcf")]


def cases(d, C, co):
    R = C["R"][co]
    r = lambda lab, f: [lab] + [f(R[s]) for s in M.SCEN]  # noqa: E731
    return ["", "Bear", "Base", "Bull"], [
        r("Long run Brent, 2026 dollars", lambda o: d.n(o["I"]["brent_lr"], "usd0")), r("Planned growth delivered", lambda o: d.n(o["I"]["delivery"], "pct0")),
        r("Growth after 2035", lambda o: d.n(o["I"]["g_term"], "pct2")), *([] if co == "COP" else [r("Extra refining cash, 2027", lambda o: d.n(o["I"]["windfall_2027"], "bn"))]),
        r("Fair value", lambda o: d.n(o["fair_value"], "usd")), r("Against the price", lambda o: d.n(o["upside"], "spct"))]


def grid(d, co):
    ps, ws = (55, 60, 65, 70, 75, 80), (-0.01, -0.005, 0, 0.005, 0.01)
    b = M.run(co)
    return ["Discount rate"] + [d.s(f"${p}", "axis") for p in ps], [
        [d.n(b["wacc"] + w, "pct")] + [d.n(M.run(co, "base", brent_lr=p, wacc_shift=w)["fair_value"], "usd0") for p in ps] for w in ws]


def bridge_table(d, C, co):
    B = C["B"][co]
    m = lambda v: d.n(v / 1000, "d1")  # noqa: E731
    return ["From cash flow to a share", "$ billions"], [
        ["Present value of 2027 to 2030", m(B["pv_plan"])], ["Present value of 2031 to 2035", m(B["pv_fade"])], ["Present value after 2035", m(B["pv_tv"])],
        ["Enterprise value", m(B["ev"])], ["Less net debt", m(B["net_debt"])], ["Less other owners' share", m(B["nci"])], ["Equity value", m(B["equity"])],
        ["Shares, millions", d.n(B["I"]["shares"], "m")], ["Fair value a share, dollars", d.n(B["fair_value"], "x")]]


def risks(d, C, co):
    s, B = C["shocks"][co], C["B"][co]
    def neg(x):
        t = f"-${abs(x):,.0f}"
        return d.s(t, "model shock")
    rows = [("Oil settles at $60, not $68", "OPEC+ returns barrels as the Gulf reopens", neg(s["oil"]), "Futures for December 2028 and later"),
            ("Investors want one point more return", "Higher Treasury yields or a higher risk premium", neg(s["rate"]), "10 year Treasury yield"),
            ("Only 70% of planned growth arrives", "Late projects, weaker wells, lower margins", neg(s["plan"]), "Cash flow against plan each quarter"),
            ("Projects cost 10% more", "Cost inflation, tariffs, delays", neg(s["cost"]), "Yearly capital guidance")]
    for t in ("$60", "$68", "70%", "10%"):
        d.s(t, "shock definition")
    extra = {"XOM": [("Tengiz concession ends in 2033", "ExxonMobil owns 25% of the same Kazakh field", neg(C["tengiz"]["XOM"]), "Kazakh talks with Chevron"),
                     ("Refining margins normalise at once", "No carry over of 2026 margins into 2027", neg(s["wind"]), "Energy Products earnings")],
             "CVX": [("Tengiz concession ends in 2033", "Worst case: no extension and no payment", neg(C["tengiz"]["CVX"]), "Kazakh talks; reported ask of $10bn"),
                     ("Refining margins normalise at once", "No carry over of 2026 margins into 2027", neg(s["wind"]), "Downstream earnings")],
             "COP": [("Willow earns nothing", "Worst case: the project is stopped by costs, courts or law", neg(C["willow"]), "Winter building season, Alaska rulings"),
                     ("Willow starts a year late", "One missed season", d.s(f"-${C['willow_delay']:,.0f}", "model"), "First oil guidance")]}[co]
    d.s("25%", "10-K"), d.s("$10bn", "Bloomberg via Kursiv")
    return ["Risk", "What would cause it", "Effect on value a share", "What to watch"], [list(r) for r in extra[:1] + rows + extra[1:]]


ESG = {
    "XOM": lambda d: [f"Board: {d.s('12', '2026 proxy')} of {d.s('13', '2026 proxy')} directors are independent; one person is chair and chief executive, with a lead independent director.",
                      f"Emissions: plans a {d.s('20 to 30%', '10-K')} cut in company wide greenhouse gas intensity by 2030 from 2016. The 2050 net zero ambition covers its own operations, not the fuel it sells.",
                      "What it means for value: no carbon cost is in my base case. The move to Texas law is a point to watch for shareholder rights."],
    "CVX": lambda d: [f"Board: one person is chair and chief executive, with an independent lead director. The 2025 pay vote passed with {d.s('94.0%', '2026 proxy')} support. A new finance chief starts on 1 January 2027.",
                      f"Emissions: targets {d.s('24', '10-K')} kg of CO2 a barrel for oil by 2028. The company says it has changed or dropped some goals and may do so again.",
                      "What it means for value: the governance question with money attached is Kazakhstan, where a government sets the terms."],
    "COP": lambda d: [f"Board: {d.s('11', '2026 proxy')} of {d.s('13', '2026 proxy')} nominees were independent in the 2026 proxy. Andy O'Brien became chief executive on 1 September 2026; Ryan Lance stays as executive chair for now.",
                      f"Emissions: targets a {d.s('50 to 60%', '10-K')} cut in the intensity of its own emissions by 2030 from 2016. It sets no target for emissions from the fuel it sells.",
                      "What it means for value: Willow is both the growth project and the main environmental dispute."]}

CATALYSTS = {
    "XOM": [("Early 2027", "Fourth quarter results: does cash flow close the gap to the plan?"), ("During 2027", "Gulf exports recover; refining margins show what lasts"),
            ("Late 2027", "Next corporate plan: is the 2030 target raised or trimmed?")],
    "CVX": [("Early 2027", "Fourth quarter results and the new finance chief's first call"), ("During 2027", "Any terms for Tengiz after 2033"),
            ("2027", "Whiptail, the sixth Guyana development, is due to start")],
    "COP": [("Early 2027", "Fourth quarter results and the 2027 capital budget"), ("Winter 2027", "Willow's building season on the North Slope"),
            ("Early 2029", "First oil from Willow")]}

CHANGE = {"XOM": "Two quarters of cash flow in line with the plan at the oil price of the time would make me count more of the growth. Another shortfall would make me count less.",
          "CVX": "A signed Tengiz extension on terms close to today's, or growth above 10% a year without a refining boom, would close much of the gap.",
          "COP": "Willow costs above budget would lower the value most. Clear guidance on cash flow per dollar of oil would replace my own estimate."}


def ap(author, date, title, kind, url):
    return f"{author} ({date}). {title}{' [' + kind + ']' if kind else ''}. {url}"


SEC = "U.S. Securities and Exchange Commission. https://www.sec.gov/Archives/edgar/data/"
REFS = {
    "ALL": ["CMB News. (2026, December 18). Crude oil prices ease as forward curve turns steeply backwardated. https://commodity-board.com/crude-oil-prices-ease-as-forward-curve-turns-steeply-backwardated",
            "Damodaran, A. (2026a). Betas by sector (US) [Data set]. NYU Stern School of Business. https://pages.stern.nyu.edu/~adamodar/New_Home_Page/datafile/Betas.html",
            "Damodaran, A. (2026b). Implied equity risk premium, December 1, 2026 [Data set]. NYU Stern School of Business. https://pages.stern.nyu.edu/~adamodar/New_Home_Page/home.htm",
            "Oil & Gas Journal. (2026, December). EIA: Brent to average $85/bbl in 2027 as global oil inventories build. https://www.ogj.com/general-interest/economics-markets/news/55423792/eia-brent-to-average-85-bbl-in-2027-as-global-oil-inventories-build",
            "U.S. Department of the Treasury. (2026). Daily Treasury par yield curve rates, December 18, 2026 [Data set]. https://home.treasury.gov/"],
    "PRICE": ["Hollow Point Trading. (2026, December). CVX, XOM, COP: Chevron reclaimed $200. https://hollowpointtrading.substack.com/p/cvx-xom-cop-chevron-reclaimed-200"],
    "XOM": ["Exxon Mobil Corporation. (2025, December). Corporate plan update. https://corporate.exxonmobil.com/",
            f"Exxon Mobil Corporation. (2026a, January 30). Fourth quarter 2025 results (Form 8-K, Exhibit 99.1). {SEC}34088/000003408826000033/",
            f"Exxon Mobil Corporation. (2026b, February 18). Annual report on Form 10-K for fiscal 2025. {SEC}34088/000003408826000045/",
            f"Exxon Mobil Corporation. (2026c, April 8). Proxy statement (Schedule 14A). {SEC}34088/000119312526147614/",
            f"ExxonMobil Holdings Corporation. (2026a, October 30). Third quarter 2026 results (Form 8-K, Exhibit 99.1). {SEC}2115436/000211543626000018/",
            f"ExxonMobil Holdings Corporation. (2026b, November 2). Quarterly report on Form 10-Q. {SEC}2115436/000211543626000020/"],
    "CVX": [f"Chevron Corporation. (2026a, January 30). Fourth quarter 2025 results (Form 8-K, Exhibit 99.1). {SEC}93410/000009341026000019/",
            f"Chevron Corporation. (2026b, February 24). Annual report on Form 10-K for fiscal 2025. {SEC}93410/000009341026000078/",
            f"Chevron Corporation. (2026c, April 7). Proxy statement (Schedule 14A). {SEC}93410/000119312526145617/",
            f"Chevron Corporation. (2026d, October 30). Third quarter 2026 results (Form 8-K, Exhibit 99.1). {SEC}93410/000009341026000196/",
            f"Chevron Corporation. (2026e, November 5). Quarterly report on Form 10-Q. {SEC}93410/000009341026000200/",
            "Chevron (CVX) Q4 2025 earnings call transcript. (2026, January 30). The Motley Fool. https://www.fool.com/earnings/call-transcripts/2026/01/30/chevron-cvx-q4-2025-earnings-call-transcript/",
            "Kursiv Media. (2026, September 29). Kazakhstan ready to extend Tengiz agreement, but on new terms. https://kz.kursiv.media/en/2026-09-29/engk-tank-kazakhstan-ready-to-extend-tengiz-agreement-but-on-new-terms/"],
    "COP": [f"ConocoPhillips. (2026a, February 5). Fourth quarter 2025 results and supplemental data (Form 8-K, Exhibits 99.1 and 99.2). {SEC}1163165/000116316526000005/",
            f"ConocoPhillips. (2026b, February 17). Annual report on Form 10-K for fiscal 2025. {SEC}1163165/000116316526000009/",
            f"ConocoPhillips. (2026c, March 30). Proxy statement (Schedule 14A). {SEC}1163165/000110465926036366/",
            f"ConocoPhillips. (2026d, August 11). Planned leadership succession (Form 8-K). {SEC}1163165/000110465926094062/",
            f"ConocoPhillips. (2026e, November 5). Third quarter 2026 results and supplemental data (Form 8-K, Exhibits 99.1 and 99.2). {SEC}1163165/000116316526000043/",
            f"ConocoPhillips. (2026f, November 5). Quarterly report on Form 10-Q. {SEC}1163165/000116316526000045/"]}


def refs(*cos):
    out = REFS["ALL"] + REFS["PRICE"]
    for c in cos:
        out = out + REFS[c]
    if cos == ("XOM",):
        out = out + [REFS["CVX"][-1]]
    return sorted(out, key=str.lower)
