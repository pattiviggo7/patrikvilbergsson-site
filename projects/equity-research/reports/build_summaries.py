"""One page summaries for NEE, DUK and the comparison (PDF), every figure from the engines.

    python3 reports/build_summaries.py
"""
from lib import Doc
from common import C, SCEN

HEAD = """<div style='background:#101B2B;color:#F3F0E9;padding:12pt 14pt 10pt;margin-bottom:8pt'>
<div style="font:7.5pt 'Plex Mono',monospace;color:#C5A46D;text-transform:uppercase;letter-spacing:.06em">{eye}</div>
<div style="font:600 16pt 'Source Serif',serif;margin:3pt 0 4pt;color:#fff">{title}</div>
<div style='font-size:9pt;color:#d9dde3'>{lede}</div></div>"""
NOTE = ("<p class='small'>Independent student research from public sources (SEC filings, company releases, U.S. Treasury, Damodaran, public price pages). "
        "Estimated fair value range, not a rating or price target; not investment advice. Prices: close 18 Dec 2026. Full report, model and sources: "
        "patrikvilbergsson.com.</p>")
CSS1 = "<style>body{font-size:8.9pt} h3{font-size:10pt;margin:6pt 0 2pt} .fig img{width:100%} .stats{margin:6pt 0}</style>"


def stat_row(d, items):
    return "<div class='two' style='grid-template-columns:repeat(3,1fr);gap:8pt;margin:4pt 0 6pt'>" + "".join(
        f"<div style='border-top:1.5px solid #C5A46D;padding-top:3pt'><div style=\"font:600 15pt 'Source Serif',serif;color:#101B2B\">{v}</div>"
        f"<div class='small'>{lab}</div></div>" for v, lab in items) + "</div>"


def company(t):
    CC = C.build()
    M = CC["M"][t]
    R = CC["R_n"] if t == "NEE" else CC["R_d"]
    m = M["base"]
    mod = C.NEE if t == "NEE" else C.DUK
    I = C.inputs(mod)
    sh = {s["key"]: s for s in CC["shocks"]}
    k = t.lower()
    name = "NextEra Energy" if t == "NEE" else "Duke Energy"
    d = Doc(f"{name} ({t}): one page summary")
    n = d.n
    d.add(CSS1)
    if t == "NEE":
        title = "A great utility priced for a growth engine it has to fund"
        lede = (f"Base fair value {n(m['fair_value'], 'usd')} (range {n(m['fv_low'], 'usd0')} to {n(m['fv_high'], 'usd0')}) against a {n(m['price'], 'usd')} price. "
                f"FPL is high quality; NEER drives growth and most of the funding need. Dominion is pending and excluded.")
        dv = CC["dominion"]["base"]
        finds = [f"EPS grows {n(m['eps_cagr_25_30'], 'pct')} a year to 2030; NEER supplies {n(1 - m['reg_share_ni_growth'], 'pct0')} of that growth.",
                 f"Capex of {n(m['capex_26_30'], 'bn0')} is {n(m['capex_to_cfo'], 'xx')} operating cash flow; debt reaches {n(R['base']['debt'][2030], 'bn0')} by 2030.",
                 f"The price implies a {n(m['implied_coe'], 'pct')} return against an {n(m['coe'], 'pct')} cost of equity.",
                 f"Dominion, if it closes, adds {n(dv['accretion'][2028], 'pct')} to 2028 EPS but {n(dv['prob_weighted_effect'], 'susd')} of probability weighted value."]
        risks = (f"NEER delivery and policy; funding costs (one point on debt costs: {n(sh['rate_100_common']['nee'], 'spct')} 2030 EPS); "
                 f"deal conditions; the exit multiple.")
        chart = "nee_football"
    else:
        title = "Steady rate base growth, priced close to what it is worth"
        lede = (f"Base fair value {n(m['fair_value'], 'usd')} (range {n(m['fv_low'], 'usd0')} to {n(m['fv_high'], 'usd0')}) against a {n(m['price'], 'usd')} price. "
                f"Fully regulated; North Carolina rates are set from January 2027.")
        finds = [f"EPS grows {n(m['eps_cagr_25_30'], 'pct')} a year to 2030, inside the {d.s('5% to 7%', 'DUK guidance')} guidance, on net plant growth of {n(m['ratebase_cagr_25_30'], 'pct')}.",
                 f"Capex is {n(m['capex_to_cfo'], 'xx')} operating cash flow; Brookfield, forwards and units cover most equity; debt / EBITDA eases to {n(m['debt_ebitda_2030'], 'xx')}.",
                 f"The price implies a {n(m['implied_coe'], 'pct')} return against a {n(m['coe'], 'pct')} cost of equity.",
                 f"Upside to the bull case is {n(m['up_down_ratio'], 'x')} times the downside to the bear case."]
        risks = (f"Allowed returns (half a point less ROE: {n(sh['roe_50']['duk'], 'spct')} 2030 EPS); affordability; capex delivery; storms; the exit multiple.")
        chart = "duk_football"
    d.add(HEAD.format(eye=f"Equity research · NYSE: {t} · data to 19 Dec 2026", title=f"{name}: {title}", lede=lede))
    d.add(stat_row(d, [(f"{n(m['fv_low'], 'usd0')} to {n(m['fv_high'], 'usd0')}", "Estimated fair value range"),
                       (n(m["upside"], "spct"), "Base fair value vs price"), (n(m["eps_cagr_25_30"], "pct"), "EPS growth a year, 2025 to 2030")]))
    d.add("<div class='two'><div><h3>Key findings</h3><ul>" + "".join(f"<li>{f}</li>" for f in finds) + "</ul>"
          + d.table(["", "Bear", "Base", "Bull"], [["Fair value"] + [n(M[s]["fair_value"], "usd") for s in SCEN],
                                                  ["vs price"] + [n(M[s]["upside"], "spct") for s in SCEN],
                                                  ["EPS 2027E"] + [n(R[s]["eps"][2027], "usd") for s in SCEN],
                                                  ["EPS growth to 2030"] + [n(M[s]["eps_cagr_25_30"], "pct") for s in SCEN],
                                                  ["Debt / EBITDA 2030E"] + [n(R[s]["debt_to_ebitda"][2030], "xx") for s in SCEN]])
          + f"</div><div>{d.fig(chart, 'Value per share by method, base case.')}{d.fig(k + '_eps', 'EPS by scenario.')}</div></div>")
    d.add(f"<h3>Valuation, base case</h3>" + d.table(["P/E 2027E", "EV/EBITDA 2027E", "P/B 2026E", "Dividend yield", "Cost of equity"],
                                                       [[n(m["pe_2027"], "x1"), n(m["ev_ebitda_2027"], "x1"), n(m["p_book"], "x1"), n(m["div_yield"], "pct"), n(m["coe"], "pct")]], num_from=0))
    d.add(f"<h3>Main risks</h3><p>{risks}</p>{NOTE}")
    return d.write(f"{name.replace(' ', '-')}-one-page-summary")


def comparison():
    CC = C.build()
    M = CC["M"]
    nn, dd = M["NEE"]["base"], M["DUK"]["base"]
    be, sh = CC["breakevens"], {s["key"]: s for s in CC["shocks"]}
    pos = sum(1 for a in SCEN for b in SCEN if CC["matrix"][a][b] > 0)
    d = Doc("NEE vs DUK: one page summary")
    n = d.n
    d.add(CSS1)
    d.add(HEAD.format(eye="Equity research · NEE vs DUK · data to 19 Dec 2026", title="NextEra or Duke? The evidence favours Duke, by a narrow margin",
                      lede=(f"Duke trades {n(abs(dd['upside']), 'pct')} above its base fair value, NextEra {n(abs(nn['upside']), 'pct')}. Duke suits income and lower risk "
                            f"investors; NextEra suits growth investors who accept NEER and funding risk.")))
    d.add(stat_row(d, [(f"{n((dd['upside'] - nn['upside']) * 100, 'd1')} pts", "Duke's lead in fair value vs price"),
                       (f"{9 - pos} of 9", "Pairs of cases where Duke offers more value for its price"),
                       (n(abs(be['relative_move_at_parity']), 'pct'), "Relative price move that would erase the lead")]))
    rows = []
    for k, lab, u in (("upside", "Fair value vs price", "spct"), ("eps_cagr_25_30", "EPS growth 2025 to 2030", "pct"), ("div_yield", "Dividend yield 2027E", "pct"),
                      ("pe_2027", "P/E 2027E", "x1"), ("capex_to_cfo", "Capex / cash flow 2026 to 2030", "xx"), ("external_to_mcap", "New debt and equity / market value", "pct0"),
                      ("debt_ebitda_2030", "Debt / EBITDA 2030E", "xx"), ("reg_share_2027", "Rate regulated share of earnings", "pct0")):
        rows.append([lab, n(nn[k], u), n(dd[k], u)])
    d.add(f"""<div class='two'><div><h3>Side by side, base cases</h3>{d.table(['', 'NEE', 'DUK'], rows)}
<h3>Why Duke, and why only narrowly</h3><ul>
<li>Closer to fair value on four of five methods, and still ahead with the same cost of equity ({n(be['nee_upside_same_coe_as_duk'], 'spct')} for NEE) or with Dominion.</li>
<li>Half NEE's funding need relative to value, and a better balance of upside to downside ({n(dd['up_down_ratio'], 'x1')} vs {n(nn['up_down_ratio'], 'x1')}).</li>
<li>NEE grows faster ({n(nn['eps_cagr_25_30'], 'pct')} vs {n(dd['eps_cagr_25_30'], 'pct')}) and draws level at {n(be['nee_price_at_parity'], 'usd')} a share.</li></ul></div>
<div>{d.fig('cmp_methods', 'Value under each method vs price.')}{d.fig('cmp_shocks', 'The same shocks to both base cases.')}</div></div>
<h3>Different risks</h3><p>NEE: debt markets and NEER (one point on debt costs: {n(sh['rate_100_common']['nee'], 'spct')} 2030 EPS vs {n(sh['rate_100_common']['duk'], 'spct')} for Duke).
Duke: regulators (half a point less ROE: {n(sh['roe_50']['duk'], 'spct')} vs {n(sh['roe_50']['nee'], 'spct')} for NEE).</p>{NOTE}""")
    return d.write("NEE-vs-DUK-one-page-summary")


if __name__ == "__main__":
    for p in (company("NEE"), company("DUK"), comparison()):
        print(p)
