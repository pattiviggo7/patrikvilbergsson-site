"""The words, tables and charts of the bank research, shared by the web pages (site/build_pages.py) and the PDF reports
(build_reports.py). Figures come from model.py or data/*.csv through Doc.n(); facts typed from a filing go through
Doc.s() with their source, so checks.py can trace every number a reader sees."""
import html

import charts as CH
import model as M

esc = html.escape
COS = M.COS
STEM = {"JPM": "jpmorgan", "BAC": "bank-of-america", "WFC": "wells-fargo", "C": "citigroup"}
FILE = {"JPM": "JPMorgan", "BAC": "Bank-of-America", "WFC": "Wells-Fargo", "C": "Citigroup"}
DATE = "24 Dec 2026"
Q3 = "10-Q, third quarter of 2026"


def calc():
    """Everything the pages use, computed once."""
    R = M.results()
    B = {c: R[c]["base"] for c in COS}
    num = lambda r: {k: (float(v) if v not in ("",) and k != "company" else v) for k, v in r.items()}  # noqa: E731
    hist = {c: [num(r) for r in M.read("history.csv") if r["company"] == c] for c in COS}
    ytd = {r["company"]: num(r) for r in M.read("ytd.csv")}
    seg = {c: {r["segment"]: (float(r["ytd2025"]), float(r["ytd2026"])) for r in M.read("segments.csv") if r["company"] == c} for c in COS}
    o = {"R": R, "B": B, "hist": hist, "ytd": ytd, "seg": seg, "rob": M.robustness(), "stress": {r["company"]: num(r) for r in M.read("stress.csv")},
         "peers": M.peers(), "bar": {c: M.bar_history(c) for c in ("JPM", "BAC")}, "shocks": {c: M.shocks(c) for c in COS},
         "ret": {c: M.implied_return(c) for c in COS}, "ret_t": {c: M.implied_return(c, B[c]["target"]) for c in COS}}
    o["rng"] = {c: (M.run(c, lr_shift=-0.01)["fair_value"], M.run(c, lr_shift=0.01)["fair_value"]) for c in COS}   # one point either way
    o["at"] = {c: {"avg": M.run(c, lr=B[c]["I"]["avg"])["fair_value"], "target": M.run(c, lr=B[c]["target"])["fair_value"], "now": M.run(c, lr=ytd[c]["rotce"])["fair_value"]} for c in COS}
    o["years"] = {c: sum(1 for h in hist[c] if h["rotce"] >= B[c]["implied"]) for c in COS}     # years the bank earned what the price needs
    o["beat"] = {c: (sum(1 for h in b if h["next"] and h["next"] > h["need"]), sum(1 for h in b if h["next"])) for c, b in o["bar"].items()}
    o["wfc_tax"] = M.run("WFC", tax=0.21)
    o["over"] = {c: sum(1 for r in o["rob"] if r[c] > B[c]["target"]) for c in COS}
    return o


# ------------------------------------------------------------------ sector
def target(d, c):
    I = M.inputs(c)
    return d.n(I["t_lo"], "pct0") if I["t_lo"] == I["t_hi"] else f"{d.n(I['t_lo'], 'pct0')} to {d.n(I['t_hi'], 'pct0')}"


def sector(d, C):
    B, n = C["B"], d.n
    j, b, w, c = (B[k] for k in COS)
    tests = len(C["rob"])
    names = [("JPMorgan", "dot big"), ("Bank of America", "dot"), ("Wells Fargo", "dot short"), ("Citigroup", "dot alt")]
    beat, of = C["beat"]["JPM"]
    t = [
        (f"JPMorgan's price needs a {n(j['implied'], 'pct')} return for good. Its finance chief expects {n(j['target'], 'pct0')}",
         f"Bank of America's price needs {n(b['implied'], 'pct')} against a target of {target(d, 'BAC')}, Wells Fargo's {n(w['implied'], 'pct')} against {target(d, 'WFC')}, and Citigroup's {n(c['implied'], 'pct')} "
         f"against {target(d, 'C')}. Investors pay for more than JPMorgan promises and for less than the other three do."),
        (f"JPMorgan is the most demanding price in all {tests} tests",
         f"No change of assumption moves JPMorgan off the top. The level does move: with the industry's own beta of {d.s('0.76', 'Damodaran betas')}, even JPMorgan's price needs less than its target. "
         f"JPMorgan needs more than it expects in {n(C['over']['JPM'], 'm')} of {tests} tests, the others in none."),
        (f"The case against me: JPMorgan beat the bar {beat} times out of {of}",
         f"I turned each year end price since 2016 into the return it needed, then compared it with what the bank earned next. JPMorgan always earned more. But the bar has moved from {n(C['bar']['JPM'][0]['need'], 'pct')} to "
         f"{n(j['implied'], 'pct')}, and it has only once earned that much over a full year before {d.s('2023', 'history.csv')}."),
        ("The same recession costs JPMorgan's holders the least",
         f"In the Federal Reserve's severe scenario, the profit lost over nine quarters is worth {n(j['hit_ps'] / j['I']['price'], 'pct0')} of JPMorgan's share price, and close to {d.s('30%', 'rounded from the chart')} at the other three. "
         "Safety is part of what the higher price buys."),
    ]
    figs = [
        ("Only one price sits to the right of its target.", "Return on tangible common equity. Filled dot: what the share price needs in the long run, at a 10.1% cost of equity.",
         CH.board(d, "c1", t[0][0], "Ten year average return, management target and the return each share price needs.",
                  [(M.SHORT[k], B[k]["I"]["avg"], B[k]["I"]["t_lo"], B[k]["I"]["t_hi"], B[k]["implied"]) for k in COS])),
        ("One changed assumption per row. JPMorgan is always furthest right.", "Return the price needs less the middle of the bank's own target, in points.",
         CH.gaps(d, "c2", t[1][0], "Gap between needed return and target for four banks under each test.",
                 [(r["name"], [r[k] - B[k]["target"] for k in COS]) for r in C["rob"]], names)),
        ("JPMorgan cleared every past bar, and the bar kept rising.", "Each year end price at that year's Treasury yield and risk premium. The last two years have fewer than three years of results after them.",
         CH.bar_vs(d, "c3", t[2][0], "Return each JPMorgan year end price needed and the return earned after.", [(h["year"], h["need"], h["next"]) for h in C["bar"]["JPM"]], j["implied"])),
        ("A severe recession, as a share of today's price.", "Normal profit for nine quarters less the result in the Federal Reserve's 2026 test, after tax. A one time loss.",
         CH.recession(d, "c4", t[3][0], "Cost of the severe scenario as a share of price.", [(M.SHORT[k], B[k]["hit_ps"], B[k]["hit_ps"] / B[k]["I"]["price"]) for k in COS]))]
    d.n(j["ke"], "pct")
    return {"title": "What Return Is Each Big US Bank's Share Price Paying For?",
            "lede": f"A bank is worth more than its equity only if it earns more than that equity costs. JPMorgan's price needs a {n(j['implied'], 'pct0')} return for good, above what it expects itself. "
                    f"Bank of America, Wells Fargo and Citigroup need less than they have promised.",
            "takes": [(x, y, f) for (x, y), f in zip(t, figs)],
            "stats": [(n(B[k]["implied"], "pct"), f"{'return ' if k == 'JPM' else ''}{M.SHORT[k]}'s price needs{', target ' + target(d, k)}") for k in COS]}


def compare_table(d, C):
    B, n = C["B"], d.n
    row = lambda lab, f: [lab] + [f(k) for k in COS]  # noqa: E731
    return [""] + [M.SHORT[c] for c in COS], [
        row(f"Share price, {DATE}", lambda k: n(B[k]["I"]["price"], "usd")),
        row("Price to tangible book", lambda k: n(B[k]["ptbv"], "xx")),
        row("Price to 2027E earnings", lambda k: n(B[k]["pe2027"], "x1")),
        row("Return the price needs", lambda k: n(B[k]["implied"], "pct")),
        row("Management target", lambda k: target(d, k)),
        row("Average return, 2016 to 2025", lambda k: n(B[k]["I"]["avg"], "pct")),
        row("Long run return in my base case", lambda k: n(B[k]["lr"], "pct")),
        row("Base fair value", lambda k: n(B[k]["fair_value"], "usd")),
        row("One point of return either way", lambda k: f"{n(C['rng'][k][0], 'usd0')} to {n(C['rng'][k][1], 'usd0')}"),
        row("Bear to bull case", lambda k: f"{n(C['R'][k]['bear']['fair_value'], 'usd0')} to {n(C['R'][k]['bull']['fair_value'], 'usd0')}"),
        row("Yearly return offered in my base case", lambda k: n(C["ret"][k], "pct")),
        row("CET1 capital ratio, and requirement", lambda k: f"{n(B[k]['I']['cet1'], 'pct')}, {n(B[k]['I']['req'], 'pct')}"),
        row("Dividend yield", lambda k: n(B[k]["I"]["dps"] / B[k]["I"]["price"], "pct"))]


def industry(d, C):
    """Industry overview, the same text in the sector page and the four reports."""
    p = C["peers"]
    return [
        ("How a big bank makes money", "Two engines: lending, where the bank earns the gap between what loans pay and what deposits cost, and fees from cards, trading, deals and managing wealth. Against that stand costs, loan losses, and a "
         "thick layer of equity that rules require. That is why the return on that equity, not revenue growth, decides what a bank is worth."),
        ("Rates", f"The Federal Reserve raised its rate to between {d.s('4%', 'FOMC 9 Dec 2026')} and {d.s('4.25%', 'FOMC 9 Dec 2026')} on 9 December 2026, and the 10 year Treasury pays {d.s('5.03%', 'Mortgage News Daily')}. "
         f"All four banks report more lending income when rates rise and less when they fall. But the return investors ask of the shares rises too, and in the model that effect is larger."),
        ("Capital rules", f"Regulators finalised new capital rules on 10 December 2026, in force from January {d.s('2028', 'Mayer Brown')}. With stress test changes they lower the requirement of the largest banks by about {d.s('4.1%', 'Mayer Brown')} in total. "
         "That frees some equity for buybacks. It is not in the base case."),
        ("What the market pays for", f"Across nine large banks, this year's return explains {n_(d, p['r2'])} of the differences in price to tangible book. Nine banks are a small sample, so I use the line only as a check.")]


def n_(d, v):
    return d.n(v, "pct0")


FORCES = [("Rivalry", "High", "The four compete in nearly every product, and with regional banks, card lenders and private credit"),
          ("New entrants", "Low", "Licences, capital rules and cheap deposits protect the largest banks"),
          ("Depositors as suppliers", "Medium", "Most deposits stay put, but savers move cash when rates rise"),
          ("Borrowers", "Medium", "Large companies can go to bond markets; households have fewer choices"),
          ("Substitutes", "Rising", "Private credit, payment apps and stablecoins take pieces of lending and payments")]


# ------------------------------------------------------------------ companies
def company(d, C, co):
    B, n, S = C["B"][co], d.n, C["shocks"][co]
    I, nm, P, R, Y = B["I"], M.SHORT[co], B["I"]["price"], C["R"][co], C["ytd"][co]
    p, at, rg = C["peers"]["pts"][co], C["at"][co], C["rng"][co]
    H = [(int(h["year"]), h["rotce"]) for h in C["hist"][co]]
    need, tg = n(B["implied"], "pct"), target(d, co)
    yrs = n(C["years"][co], "m")
    o = {"co": co, "name": nm, "implied": need}
    ret_fig = lambda cid, lead: (lead, "Return on tangible common equity. Reported by the bank for 2016 to 2025, modelled for 2027 to 2031. 2026 is left out because the year is not reported yet.",  # noqa: E731
                                 CH.returns(d, cid, f"{nm}: return on tangible common equity", "Ten years reported and five modelled, with the cost of equity and the return the price needs.", H,
                                            [(y, v) for y, v in B["path"].items()], B["ke"], B["implied"]))
    lows, highs = min(R["bear"]["fair_value"], at["avg"]), max(R["bull"]["fair_value"], at["target"], P, p["value"])
    step = {"JPM": 50, "BAC": 10, "WFC": 20, "C": 25}[co]
    lo_v, hi_v = step * int((lows - step * 0.2) // step), step * (int((highs + step * 0.2) // step) + 1)
    a, b = sorted((at["avg"], at["target"]))
    rng_fig = ("The top bar is the range I would defend.", "Top bar: my long run return, one point either way. The nine bank line is a cross check with no weight.",
               CH.ranges(d, "c3", f"{nm}: value by method", f"Value a share under each method against the {n(P, 'usd')} price.",
                         [("One point either way", rg[0], rg[1], B["fair_value"], True), ("Bear to bull case", R["bear"]["fair_value"], R["bull"]["fair_value"], B["fair_value"], False),
                          ("Ten year average to target", a, b, None, False), ("Nine bank line", p["value"], p["value"], None, False)], P, lo_v, hi_v, step, True))
    tb, x1, x2 = I["tbvps"], B["pv"] / I["shares"], B["pv_tv"] / I["shares"]
    top = {"JPM": 350, "BAC": 60, "WFC": 100, "C": 150}[co]
    br_fig = lambda cid, lead: (lead, "Base case value a share: the equity already there, plus the value today of profit above the cost of that equity.",  # noqa: E731
                                CH.bridge(d, cid, f"{nm}: what the value is made of", "Tangible equity, excess profit to 2031, excess profit after, and the total.",
                                          [("Tangible|equity", tb, "start"), ("Excess profit|2027 to 2031", x1, "add"), ("Excess profit|after 2031", x2, "add"), ("Fair value", B["fair_value"], "total")], P, top, {"JPM": 50, "BAC": 10, "WFC": 20, "C": 25}[co]))
    F = f"{n(rg[0], 'usd0')} to {n(rg[1], 'usd0')}"
    if co == "JPM":
        bt, of = C["beat"]["JPM"]
        o["title"] = f"JPMorgan: A Price That Needs a {n(B['implied'], 'pct0')} Return for Good"
        o["lede"] = (f"The best of the big banks is also the only one priced for more than it promises. The {n(P, 'usd')} share price needs a return of {need} on tangible equity for good. The finance chief calls {tg} a reasonable expectation.")
        o["takes"] = [
            (f"At the {tg} it expects, the shares offer {n(C['ret_t'][co], 'pct')} a year",
             f"I ask {n(B['ke'], 'pct')} for a bank share, so that is about one point short. JPMorgan has earned what the price needs in {yrs} of the last ten years, all since {d.s('2021', 'history.csv')}.",
             ret_fig("c1", "The price needs the best years to become normal.")),
            (f"It has cleared every past bar: {bt} out of {of}",
             f"Each year end price since 2016 needed less than the bank went on to earn. That is the strongest argument against my view. The bar was {n(C['bar'][co][0]['need'], 'pct')} then and is {need} now.",
             ("The bar has never been this high.", "Return each year end price needed, and the average return earned over the next three years (fewer for the last two).",
              CH.bar_vs(d, "c2", "JPMorgan: needed and earned", "Return needed by each year end price and return earned after.", [(h["year"], h["need"], h["next"]) for h in C["bar"][co]], B["implied"]))),
            (f"Other banks' prices say {n(p['value'], 'usd0')}, if this year lasts",
             f"JPMorgan earned {n(Y['rotce'], 'pct0')} in nine months, helped by {d.s('$5.6bn', 'Q2 2026 release: Visa $4.6bn and equity gains $1.0bn')} of one time gains. On the line through nine banks that return is worth about today's price. "
             f"So the question is not whether the market is consistent, but whether {n(Y['rotce'], 'pct0')} is normal.", rng_fig),
            (f"Handing back spare capital would not close the gap",
             f"JPMorgan holds about {n(B['spare'], 'bn0')} above its requirement and a one point buffer. Paid out at once, it lowers the return the price needs only a little, from {need} to {n(next(r for r in C['rob'] if r['name'].startswith('Spare'))[co], 'pct')}.", None)]
    elif co == "BAC":
        o["title"] = f"Bank of America: Priced for {n(B['implied'], 'pct0')}, Aiming for {tg}"
        o["lede"] = (f"The {n(P, 'usd')} share price needs a {need} return on tangible equity, which is what the bank has averaged for ten years. The {tg} it now promises comes free.")
        o["takes"] = [
            (f"The price pays for the past, not the plan",
             f"Bank of America averaged {n(I['avg'], 'pct')} from 2016 to 2025 and earned what the price needs in {yrs} of those ten years. Halfway to the target the shares are worth {n(B['fair_value'], 'usd0')}. At the target they are worth {n(at['target'], 'usd0')}.",
             ret_fig("c1", "The return the price needs is the ten year average.")),
            (f"One point of return is worth {n(B['slope'], 'usd')} a share",
             f"That is {n(B['slope'] / P, 'pct0')} of the price. The bank earned {n(Y['rotce'], 'pct')} in the first nine months of 2026, after a {d.s('$1.2bn', Q3)} settlement over money laundering controls that cannot be deducted from tax.", rng_fig),
            ("More than half of the value is equity that is already there",
             f"Tangible equity is {n(tb, 'usd')} a share, {n(tb / P, 'pct0')} of the price. The rest is the value of earning more than the {n(B['ke'], 'pct')} the equity costs.", br_fig("c2", "About six tenths of the price is equity that is already there.")),
            (f"Rates cut both ways",
             f"A one point fall in rates would take {d.s('$1.9bn', Q3)} off a year's lending income, and a rise would add {d.s('$1.4bn', Q3)}. Older loans and bonds made at low fixed rates keep being replaced at today's rates, which management names as a source of growth.", None)]
    elif co == "WFC":
        o["title"] = f"Wells Fargo: Free to Grow, and Priced for It"
        o["lede"] = (f"The Federal Reserve lifted Wells Fargo's size limit in June 2025. The {n(P, 'usd')} share price already needs {need}, a return the bank has reached in only {yrs} of the last ten years. My base value is {n(B['fair_value'], 'usd0')}, close to the price.")
        o["takes"] = [
            (f"The price needs {need}. The ten year average is {n(I['avg'], 'pct')}",
             f"Those years include a sales scandal, a cap on assets and heavy repair costs, so the past is a harsh guide. The target is {tg}. Meeting it would make the shares worth {n(at['target'], 'usd0')}; a repeat of the last ten years, {n(at['avg'], 'usd0')}.",
             ret_fig("c1", "The price needs a return the bank has reached twice in ten years.")),
            (f"Growth has started: deposits rose {n(1502652 / 1367361 - 1, 'pct0')} in a year",
             f"Balance sheet growth earns little at first. The model gives a {n(B['r2027'], 'pct')} return in 2027, then settles at {n(B['lr'], 'pct')}, halfway between the record and the target.", rng_fig),
            (f"The thinnest capital, and the largest loss in the Fed's test",
             f"The core capital ratio is {n(I['cet1'], 'pct')}, down from {n(C['stress'][co]['cet1_start'], 'pct')} at the start of the year, as the bank grew and bought back shares. In the Federal Reserve's severe scenario it loses {n(-I['fed_pretax'], 'bn')} before tax, the most of the four.",
             br_fig("c2", "More than half the price is equity that is already there.")),
            (f"A low tax rate flatters the result",
             f"Tax took {d.s('15.6%', Q3)} of profit in the first nine months of 2026. I use {n(I['tax'], 'pct0')} for 2027. At the full {d.s('21%', 'federal rate')} the 2027 return would be {n(C['wfc_tax']['r2027'], 'pct')} instead of {n(B['r2027'], 'pct')}.", None)]
    else:
        o["title"] = "Citigroup: Priced as If the Turnaround Stops Here"
        o["lede"] = (f"The {n(P, 'usd')} share price needs a {need} return on tangible equity, almost exactly what that equity costs. Citigroup earned {n(Y['rotce'], 'pct')} in the first nine months of 2026 and aims for {tg} from {d.s('2029', 'Investor Day 2026')}.")
        o["takes"] = [
            ("The price gives no credit for the next step",
             f"The bank guides to {d.s('11% to 13%', 'Investor Day 2026')} for 2027 and 2028. The price needs {need} for good. The doubt is fair: Citigroup averaged {n(I['avg'], 'pct')} over ten years and reached {need} in only {yrs} of them.",
             ret_fig("c1", "The return the price needs is the cost of equity.")),
            (f"It is the most sensitive of the four: one point is worth {n(B['slope'], 'usd0')}",
             f"That is {n(B['slope'] / P, 'pct0')} of the price, against {n(C['B']['JPM']['slope'] / C['B']['JPM']['I']['price'], 'pct0')} at JPMorgan. If the last ten years repeat, the shares are worth {n(at['avg'], 'usd0')}. If the target is met, {n(at['target'], 'usd0')}.", rng_fig),
            (f"Buybacks are cheap at this price",
             f"At {n(B['ptbv'], 'xx')} tangible book, the {d.s('$30bn', 'Investor Day 2026')} buyback plan would retire about {n(30000 / B['mcap'], 'pct0')} of the company at today's price. The model leaves this out. If my base value is right, each share bought at today's price adds value for those who stay.",
             br_fig("c2", "Nine tenths of the price is tangible equity.")),
            ("Two repairs are not finished",
             f"The sale of Banamex in Mexico will bring a currency loss of about {d.s('$9bn', 'company guidance')} through earnings when it leaves the accounts, planned for early 2027. It has no effect on the core capital ratio. The risk control orders of {d.s('2020', Q3)} from two regulators remain open.", None)]
    o["stats"] = [(F, f"estimated fair value, my long run return one point either way, base {n(B['fair_value'], 'usd0')}"),
                  (need, f"return on tangible equity the {n(P, 'usd')} price needs ({DATE})"),
                  (n(C["ret"][co], "pct"), f"yearly return the price offers if the bank earns {n(B['lr'], 'pct')} for good")]
    return o


BUSINESS = {
    "JPM": lambda d, y: (f"The largest US bank, with {d.n(y['assets'], 'bn0')} of assets and {d.n(y['deposits'], 'bn0')} of deposits. It leads or is close to the lead in cards, branch banking, trading, investment banking and payments.",
                         ["Consumer and Community Banking: branches, cards, home and car loans. The Apple Card portfolio moves here over about two years from January 2026",
                          "Commercial and Investment Bank: trading, deals, payments and lending to companies. Half of profit in 2026",
                          "Asset and Wealth Management: fees on client money"]),
    "BAC": lambda d, y: (f"The second largest US bank, with {d.n(y['assets'], 'bn0')} of assets. Its strength is cheap deposits: {d.n(y['deposits'], 'bn0')}, much of it in everyday accounts that pay little.",
                         ["Consumer Banking: the largest source of profit, built on checking accounts and the mobile app", "Wealth and Investment Management: Merrill and the private bank",
                          "Global Banking and Global Markets: company lending, payments, deals and trading"]),
    "WFC": lambda d, y: (f"The most domestic of the four, with {d.n(y['assets'], 'bn0')} of assets. From 2018 to June 2025 the Federal Reserve did not let it grow past its size at the end of 2017, after staff opened accounts customers had not asked for.",
                         ["Consumer Banking and Lending: branches, cards, car and home loans, and small businesses", "Commercial Banking: lending to mid sized companies",
                          "Corporate and Investment Banking: the part management most wants to grow", "Wealth and Investment Management: one of the largest US adviser networks"]),
    "C": lambda d, y: (f"The most international of the four, with {d.n(y['assets'], 'bn0')} of assets. It moves money for multinationals in many countries and has sold most of its consumer banks abroad.",
                       ["Services: payments and custody for large companies, the most profitable segment", "Markets and Banking: trading and deals", "Wealth, and US Consumer Cards",
                        f"All Other: businesses being closed or sold. A first {d.s('49%', 'Q3 2026 release')} of Banamex in Mexico is already in other hands"])}


def business(d, C, co):
    return BUSINESS[co](d, C["ytd"][co])


def segments(d, C, co):
    rows = [[esc(s), d.n(a / 1000, "d1"), d.n(b / 1000, "d1")] for s, (a, b) in C["seg"][co].items()]
    v = list(C["seg"][co].values())
    rows.append(["Total", d.n(sum(a for a, _ in v) / 1000, "d1"), d.n(sum(b for _, b in v) / 1000, "d1")])
    return ["Net income, $ billions", "9M 2025", "9M 2026"], rows


def history(d, C, co):
    H = C["hist"][co][-5:]
    b = lambda k: [d.n(h[k] / 1000, "d1") for h in H]  # noqa: E731
    return [""] + [str(int(h["year"])) for h in H], [
        ["Net interest income, $bn"] + b("nii"), ["Revenue, $bn"] + b("rev"), ["Expenses, $bn"] + b("exp"), ["Provision for credit losses, $bn"] + b("prov"), ["Net income, $bn"] + b("ni"),
        ["Earnings a share"] + [d.n(h["eps"], "x") for h in H], ["Dividends a share"] + [d.n(h["dps"], "x") for h in H], ["Share buybacks, $bn"] + b("buyback"),
        ["Tangible book value a share"] + [d.n(h["tbvps"], "x") for h in H], ["ROTCE"] + [d.n(h["rotce"], "pct") for h in H]]


def forecast(d, C, co):
    """2025 reported, nine months of 2026 at a yearly rate, 2027 in the three cases."""
    h, y, R = C["hist"][co][-1], C["ytd"][co], C["R"][co]
    m = lambda v: d.n(v / 1000, "d1")  # noqa: E731
    r = lambda lab, a, k: [lab, m(a), m(y[k] * 4 / 3)] + [m(R[s]["I"][k]) for s in M.SCEN]  # noqa: E731
    return ["$ billions", "2025", "2026, nine months at a yearly rate", "2027 bear", "2027 base", "2027 bull"], [
        r("Net interest income", h["nii"], "nii"), r("Fees and other income", h["rev"] - h["nii"], "fees"), r("Expenses", h["exp"], "exp"), r("Provision for credit losses", h["prov"], "prov"),
        ["Profit for common shareholders", m(h["ni"] - PREF25[co]), m((y["ni"] - y["pref"]) * 4 / 3)] + [m(R[s]["common"]) for s in M.SCEN],
        ["ROTCE", d.n(h["rotce"], "pct"), d.n(y["rotce"], "pct")] + [d.n(R[s]["r2027"], "pct") for s in M.SCEN]]


PREF25 = {"JPM": 57048 - 55681, "BAC": 30509 - 29055, "WFC": 21338 - 20285, "C": 14306 - 13021}  # net income less income to common, 10-K


def path(d, C, co):
    B = C["B"][co]
    b = lambda k: [d.n(B[k][y] / 1000, "d1") for y in M.YEARS]  # noqa: E731
    return ["$ billions unless stated"] + [f"{y}E" for y in M.YEARS], [
        ["Tangible equity, start of year"] + b("begin"), ["ROTCE"] + [d.n(B["path"][y], "pct") for y in M.YEARS], ["Profit for common shareholders"] + b("earn"),
        ["Cost of the equity"] + [d.n(B["ke"] * B["begin"][y] / 1000, "d1") for y in M.YEARS], ["Excess profit"] + b("extra")]


def cases(d, C, co):
    R = C["R"][co]
    r = lambda lab, f: [lab] + [f(R[s]) for s in M.SCEN]  # noqa: E731
    return ["", "Bear", "Base", "Bull"], [
        r("ROTCE in 2027", lambda o: d.n(o["r2027"], "pct")), r("Long run ROTCE", lambda o: d.n(o["lr"], "pct")), r("Growth of equity and profit", lambda o: d.n(o["I"]["g"], "pct")),
        r("Fair value", lambda o: d.n(o["fair_value"], "usd")), r("Against the price", lambda o: d.n(o["upside"], "spct"))]


def grid(d, co):
    rs, ks = (0.10, 0.12, 0.14, 0.16, 0.18, 0.20), (-0.01, -0.005, 0, 0.005, 0.01)
    ke = M.run(co)["ke"]
    return ["Cost of equity"] + [d.s(f"{r:.0%}", "axis") for r in rs], [[d.n(ke + k, "pct")] + [d.n(M.run(co, lr=r, ke_shift=k)["fair_value"], "usd0") for r in rs] for k in ks]


def bridge_table(d, C, co):
    B = C["B"][co]
    m = lambda v: d.n(v / 1000, "d1")  # noqa: E731
    return ["From equity to a share", "$ billions"], [
        ["Tangible common equity today", m(B["tce0"])], ["Excess profit 2027 to 2031, today", m(B["pv"])], ["Excess profit after 2031, today", m(B["pv_tv"])], ["Equity value", m(B["equity"])],
        ["Shares, millions", d.n(B["I"]["shares"], "m")], ["Fair value a share, dollars", d.n(B["fair_value"], "x")]]


def stress_table(d, C):
    S = C["stress"]
    r = lambda lab, f: [lab] + [f(c) for c in COS]  # noqa: E731
    return ["Nine quarters, severe scenario"] + [M.SHORT[c] for c in COS], [
        r("Profit before losses", lambda c: d.n(S[c]["ppnr"], "bn")), r("Provisions for loan losses", lambda c: d.n(S[c]["provisions"], "bn")), r("Trading and counterparty losses", lambda c: d.n(S[c]["trading"], "bn")),
        r("Losses on securities and other", lambda c: d.n(S[c]["other"], "bn")),
        r("Profit before tax", lambda c: ("-" if S[c]["pretax"] < 0 else "") + d.n(abs(S[c]["pretax"]), "bn")), r("Loan losses, share of loans", lambda c: d.n(S[c]["loan_loss"], "pct")),
        r("Core capital ratio, start and low point", lambda c: f"{d.n(S[c]['cet1_start'], 'pct')}, {d.n(S[c]['cet1_min'], 'pct')}")]


def risks(d, C, co):
    s, B = C["shocks"][co], C["B"][co]
    m = lambda x: d.s(("-" if x < 0 else "+") + f"${abs(x):,.0f}", "model shock")  # noqa: E731
    d.s("1 point", "shock definition")
    rows = [("The Fed's severe recession arrives", "Unemployment to 10%, house prices down 30%", m(s["recession"]), "Card losses, unemployment claims"),
            ("Investors want one point more return", "A higher risk premium with rates unchanged", m(s["ke"]), "Bank shares against the market"),
            ("Rates rise one point", "Lending income up, required return up more", m(s["up"]), "10 year Treasury yield"),
            ("Long run return one point lower", "Competition for deposits, private credit, higher costs", m(s["roe"]), "ROTCE without one time items")]
    for t in ("10%", "30%"):
        d.s(t, "Federal Reserve 2026 scenario")
    extra = {"JPM": ("The bank earns its ten year average", f"{d.n(B['I']['avg'], 'pct')} for good, close to my base case", m(s["avg"]), "Return after one time gains"),
             "BAC": ("The bank earns its ten year average", "The plan changes nothing", m(s["avg"]), "Revenue growth less cost growth"),
             "WFC": ("The bank earns its ten year average", "Growth comes at poor margins", m(s["avg"]), "Return on new business, cost savings"),
             "C": ("The bank earns its ten year average", "The turnaround fails", m(s["avg"]), "ROTCE against the 11% to 13% guidance")}[co]
    if co == "C":
        d.s("11% to 13%", "Investor Day 2026")
    return ["Risk", "What would cause it", "Effect on value a share", "What to watch"], [list(r) for r in [extra] + rows]


ESG = {
    "JPM": lambda d: [f"Board: one person is chair and chief executive, with a lead independent director. The 2025 pay vote passed with {d.s('91%', '2026 proxy')} support.",
                      "Succession: the same person has led the bank for about two decades. The proxy says the full board discusses succession regularly.",
                      "What it means for value: a price this high leans on management. A change at the top is a risk my model does not put a number on."],
    "BAC": lambda d: [f"Board: one person is chair and chief executive, with a lead independent director. The 2025 pay vote passed with {d.s('73.6%', '2026 proxy')} support, the weakest of the four.",
                      f"Controls: regulators settled over money laundering and sanctions controls in October 2026, at a cost of {d.s('$1.2bn', Q3)}.",
                      "What it means for value: the fine is paid, but better controls cost money every year."],
    "WFC": lambda d: [f"Board: the chief executive also became chair in 2025, with a lead independent director. The 2025 pay vote passed with {d.s('92.4%', '2026 proxy')} support.",
                      "Controls: the size limit went in June 2025. The rest of the 2018 order was still in place in the 2025 annual report. The bank dropped its climate targets for the companies it finances.",
                      "What it means for value: this is the one bank where a governance failure capped growth for seven years."],
    "C": lambda d: [f"Board: the chief executive also became chair in October 2025, with a lead independent director. The 2025 pay vote passed with {d.s('91%', '2026 proxy')} support.",
                    f"Controls: orders from {d.s('2020', Q3)} by the Federal Reserve and the bank's main regulator still require better risk management and data.",
                    f"Sustainability: a goal of {d.s('$1 trillion', '2026 proxy')} in sustainable finance by {d.s('2030', '2026 proxy')}. No value effect in my model."]}

CATALYSTS = {
    "JPM": [("14 January 2027", "Fourth quarter results: the return without one time gains"), ("Early 2027", "Company update: does 17% stay the number?"), ("Mid 2027", "Federal Reserve stress test, which sets capital needs from 2028")],
    "BAC": [("15 January 2027", "Fourth quarter results and the first full view of 2027 costs"), ("During 2027", "Is revenue growing two to three points faster than costs?"), ("January 2028", "New capital rules take effect")],
    "WFC": [("14 January 2027", "Fourth quarter results and the first 2027 income guidance"), ("During 2027", "The target may rise once it is reached"), ("Mid 2027", "Federal Reserve stress test after two years of growth")],
    "C": [("14 January 2027", "Fourth quarter results"), ("Early 2027", "Banamex leaves the accounts"), ("During 2027", "Return inside the 11% to 13% range without help from sales")]}

CHANGE = {"JPM": "Two more years above 20% without one time gains, including one with rising loan losses, would show that the high return is normal. A lower risk premium would also close the gap.",
          "BAC": "If costs keep pace with revenue in 2027, the target is out of reach and the price already says so. A return above 16% for a full year would move my long run number up.",
          "WFC": "A full year at 17% on a normal tax rate would raise my long run return. Rising losses on the loans added since the cap went would lower it.",
          "C": "A return under 11% in 2027 would say the price is right. Closing the 2020 orders would remove the main reason to doubt the target."}


SEC = "U.S. Securities and Exchange Commission. https://www.sec.gov/Archives/edgar/data/"
REFS = {
    "ALL": ["Board of Governors of the Federal Reserve System. (2026a, June 24). Dodd-Frank Act stress test 2026: Supervisory stress test results. https://www.federalreserve.gov/publications/files/2026-dfast-results-20260624.pdf",
            "Board of Governors of the Federal Reserve System. (2026b, December 10). Agencies finalize capital rules [Press release]. https://www.federalreserve.gov/newsevents/pressreleases/bcreg20261210a.htm",
            "CoinGlass. (2026). Stock prices, December 24, 2026 [Data set]. https://www.coinglass.com/stocks/WFC",
            "Damodaran, A. (2026a). Betas by sector (US) [Data set]. NYU Stern School of Business. https://pages.stern.nyu.edu/~adamodar/New_Home_Page/datafile/Betas.html",
            "Damodaran, A. (2026b). Implied equity risk premiums: December 1, 2026, and historical [Data set]. NYU Stern School of Business. https://pages.stern.nyu.edu/~adamodar/New_Home_Page/home.htm",
            "Mayer Brown. (2026, December 14). US banking regulators finalize reforms to capital requirements. https://www.mayerbrown.com/en/insights/publications/2026/12/us-banking-regulators-finalize-reforms-to-capital-requirements",
            "Mortgage News Daily. (2026, December 23). Daily newsletter: 10 year Treasury yield. https://www.mortgagenewsdaily.com/newsletter/n/20261223",
            "StockAnalysis. (2026). Statistics: Beta (5Y) [Data set]. https://stockanalysis.com/"],
    "JPM": [f"JPMorgan Chase & Co. (2026a). Annual report on Form 10-K for fiscal 2025. {SEC}19617/000162828026008131/",
            "JPMorgan Chase & Co. (2026b, February 23). 2026 company update: Firm overview [Transcript]. https://www.jpmorganchase.com/content/dam/jpmc/jpmorgan-chase-and-co/investor-relations/documents/2026-company-updates/company-update-firm-overview-transcript.pdf",
            f"JPMorgan Chase & Co. (2026c, April 6). Proxy statement (Schedule 14A). {SEC}19617/000001961726000096/",
            f"JPMorgan Chase & Co. (2026d). Third quarter 2026 results (Form 8-K, Exhibits 99.1 and 99.2). {SEC}19617/000162828026065582/",
            f"JPMorgan Chase & Co. (2026e). Quarterly report on Form 10-Q for the third quarter of 2026. {SEC}19617/000162828026069523/",
            "JPMorgan Chase at the Goldman Sachs 2026 U.S. Financial Services Conference [Transcript]. (2026, December). StockAnalysis. https://stockanalysis.com/stocks/jpm/transcripts/799364-goldman-sachs-2026-u-s-financial-services-conference/"],
    "BAC": [f"Bank of America Corporation. (2026a). Annual report on Form 10-K for fiscal 2025. {SEC}70858/000007085826000157/",
            f"Bank of America Corporation. (2026b). Proxy statement (Schedule 14A). {SEC}70858/000119312526118929/",
            f"Bank of America Corporation. (2026c). Third quarter 2026 results (Form 8-K). {SEC}70858/000007085826000481/",
            f"Bank of America Corporation. (2026d). Quarterly report on Form 10-Q for the third quarter of 2026. {SEC}70858/000007085826000548/",
            "Bank of America raises return target in bid to catch up with rivals. (2025, November 5). Kitco. https://www.kitco.com/news/off-the-wire/2025-11-05/bank-america-raises-return-target-bid-catch-rivals"],
    "WFC": [f"Wells Fargo & Company. (2026a). Annual report on Form 10-K for fiscal 2025. {SEC}72971/000007297126000133/",
            f"Wells Fargo & Company. (2026b, March 18). Proxy statement (Schedule 14A). {SEC}72971/000007297126000200/",
            f"Wells Fargo & Company. (2026c). Third quarter 2026 results (Form 8-K). {SEC}72971/000007297126000318/",
            f"Wells Fargo & Company. (2026d). Quarterly report on Form 10-Q for the third quarter of 2026. {SEC}72971/000007297126000327/",
            "Wells Fargo (WFC) Q3 2025 earnings call transcript. (2025, October 14). The Motley Fool. https://www.fool.com/earnings/call-transcripts/2025/10/14/wells-fargo-wfc-q3-2025-earnings-call-transcript/"],
    "C": [f"Citigroup Inc. (2026a). Annual report on Form 10-K for fiscal 2025. {SEC}831001/000083100126000011/",
          f"Citigroup Inc. (2026b). Proxy statement (Schedule 14A). {SEC}831001/000120677426000185/",
          "Citigroup Inc. (2026c, May). Investor Day 2026: Frequently asked questions. https://www.citigroup.com/global/investors/events-and-presentations/investor-day-2026/faqs",
          f"Citigroup Inc. (2026d). Third quarter 2026 results (Form 8-K, Exhibits 99.1 and 99.2). {SEC}831001/000110465926115323/",
          f"Citigroup Inc. (2026e). Quarterly report on Form 10-Q for the third quarter of 2026. {SEC}831001/000083100126000056/"]}
PEER_REFS = [f"The Goldman Sachs Group, Inc. (2026). Third quarter 2026 results (Form 8-K). {SEC}886982/000088698226000529/", f"Morgan Stanley. (2026). Third quarter 2026 results (Form 8-K). {SEC}895421/000089542126000288/",
             f"The PNC Financial Services Group, Inc. (2026). Third quarter 2026 results (Form 8-K). {SEC}713676/000162828026065936/", f"Truist Financial Corporation. (2026). Third quarter 2026 results (Form 8-K). {SEC}92230/000009223026000108/",
             f"U.S. Bancorp. (2026). Third quarter 2026 results (Form 8-K). {SEC}36104/000003610426000054/"]


def refs(*cos):
    out = REFS["ALL"] + PEER_REFS
    for c in cos:
        out = out + REFS[c]
    return sorted(out, key=lambda t: t.lower().removeprefix("the "))
