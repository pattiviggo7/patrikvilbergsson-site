"""Content for the three decks (NEE, DUK, comparison) as JSON for make_decks.js. Every figure is formatted through
Doc.n() so checks_reports.py can trace each number on every slide to the models.

    python3 reports/deck_data.py && NODE_PATH=<dir with pptxgenjs>/node_modules node reports/make_decks.js
"""
import json, os

from lib import HERE, Doc
from common import C, SCEN, YEARS


def r2(v):
    return round(v, 4)


def company(t):
    CC = C.build()
    M = CC["M"][t]
    R = CC["R_n"] if t == "NEE" else CC["R_d"]
    o, m = R["base"], M["base"]
    mod = C.NEE if t == "NEE" else C.DUK
    I, Iall = C.inputs(mod), mod.load_inputs()
    sh = {s["key"]: s for s in CC["shocks"]}
    name = "NextEra Energy" if t == "NEE" else "Duke Energy"
    d = Doc(name)
    n = d.n
    S = []
    title = ("A great utility priced for a growth engine it has to fund" if t == "NEE"
             else "Steady rate base growth, priced close to what it is worth")
    S.append({"type": "title", "eyebrow": f"Equity research · NYSE: {t} · data to 19 Dec 2026", "title": f"{name}: {title}",
              "sub": f"Estimated fair value {n(m['fv_low'], 'usd0')} to {n(m['fv_high'], 'usd0')} (base {n(m['fair_value'], 'usd')}) against a {n(m['price'], 'usd')} price, close 18 Dec 2026. Neutral format: no rating, no price target."})
    S.append({"type": "stats", "title": "The answer in three numbers",
              "stats": [[f"{n(m['fv_low'], 'usd0')} to {n(m['fv_high'], 'usd0')}", "Estimated fair value range"],
                        [n(m["upside"], "spct"), "Base fair value vs price"], [n(m["eps_cagr_25_30"], "pct"), "EPS growth a year, 2025 to 2030"]],
              "text": (f"The price implies a {n(m['implied_coe'], 'pct')} return in the dividend model against a {n(m['coe'], 'pct')} cost of equity."),
              "notes": "Lead with the range, then say where the price sits in it."})
    if t == "NEE":
        mix = {"type": "stack", "title": f"NEER supplies {n(1 - m['reg_share_2027'], 'pct0')} of 2027E segment earnings",
               "cats": [str(y) for y in YEARS], "series": [["FPL (regulated)", [r2(o['fpl_ni'][y] / 1000) for y in YEARS]],
                                                          ["NEER", [r2(o['neer_ni'][y] / 1000) for y in YEARS]]],
               "unit": "Net income, $bn", "text": [f"FPL: authorized ROE {d.s('10.95%', 'NEE 10-K 2025')} to {d.s('2029', 'NEE 10-K 2025')}; model earns {n(I['fpl_roe'], 'pct')}.",
                                                    f"NEER: management forecast times {n(I['neer_real'], 'pct0')} delivery.",
                                                    f"NEER supplies {n(1 - m['reg_share_ni_growth'], 'pct0')} of earnings growth to 2030."]}
    else:
        mix = {"type": "stack", "title": "All of Duke's earnings are rate regulated",
               "cats": [str(y) for y in YEARS], "series": [["Electric (after Brookfield)", [r2(o['eui_ni'][y] / 1000) for y in YEARS]],
                                                          ["Gas", [r2(o['gas_ni'][y] / 1000) for y in YEARS]]],
               "unit": "Net income, $bn", "text": [f"Six utilities; net plant grows {n(m['ratebase_cagr_25_30'], 'pct')} a year on the {d.s('$103', 'DUK Q4 2025 release')} billion plan.",
                                                    f"North Carolina: {d.s('9.8%', 'DUK 8-K 17 Nov 2026')} ROE on {d.s('53%', 'DUK 8-K 17 Nov 2026')} equity from {d.s('1 Jan 2027', 'DUK 8-K 17 Nov 2026')}.",
                                                    f"Brookfield takes {n(I['nci_final'], 'pct')} of Florida Progress for {n(I['brookfield_total'], 'm')} million."]}
    S.append(mix)
    S.append({"type": "line", "title": f"EPS grows {n(m['eps_cagr_25_30'], 'pct')} a year to {n(o['eps'][2030], 'usd')} in the base case",
              "cats": ["2025"] + [str(y) for y in YEARS],
              "series": [[s.title(), [r2(I["eps_2025"])] + [r2(R[s]["eps"][y]) for y in YEARS]] for s in SCEN], "unit": "EPS, $",
              "text": [f"2026 is guidance ({n(I['eps_2026'], 'usd')}), not reported.", f"Bear {n(M['bear']['eps_cagr_25_30'], 'pct')}, bull {n(M['bull']['eps_cagr_25_30'], 'pct')} a year."]})
    S.append({"type": "bar", "title": f"Capex is {n(m['capex_to_cfo'], 'xx')} operating cash flow; debt reaches {n(o['debt'][2030], 'bn0')}",
              "cats": [str(y) for y in YEARS], "series": [["Debt, $bn", [r2(o['debt'][y] / 1000) for y in YEARS]]], "unit": "Debt, $bn",
              "text": [f"Debt / EBITDA {n(o['debt_to_ebitda'][2026], 'xx')} in 2026 and {n(o['debt_to_ebitda'][2030], 'xx')} in 2030.",
                       f"New debt and equity 2026 to 2030: {n(m['external_to_mcap'], 'pct0')} of market value.",
                       f"Cash flow / debt {n(o['cfo_to_debt'][2030], 'pct')} in 2030."]})
    meth = [("DDM", o["ddm"]), ("P/E 2027E", o["pe_value"]), ("Sum of parts", o["sotp"]), ("DCF (check)", o["dcf"]), ("P/B (check)", o["pb_value"])]
    S.append({"type": "hbar", "title": f"Fair value {n(m['fv_low'], 'usd0')} to {n(m['fv_high'], 'usd0')} against a {n(m['price'], 'usd')} price",
              "cats": [k for k, _ in meth], "series": [["Value per share, $", [r2(v) for _, v in meth]]], "unit": "$ per share",
              "text": [f"{k}: {n(v, 'usd')}" for k, v in meth[:3]] + [f"Weighted 30/40/30: {n(m['fair_value'], 'usd')}"]})
    d.s("30/40/30", "method weights")
    S.append({"type": "table", "title": "Bull, base and bear", "head": ["", "Bear", "Base", "Bull"],
              "rows": [["Fair value"] + [n(M[s]["fair_value"], "usd") for s in SCEN], ["vs price"] + [n(M[s]["upside"], "spct") for s in SCEN],
                       ["EPS 2027E"] + [n(R[s]["eps"][2027], "usd") for s in SCEN], ["EPS growth to 2030"] + [n(M[s]["eps_cagr_25_30"], "pct") for s in SCEN],
                       ["Debt / EBITDA 2030E"] + [n(R[s]["debt_to_ebitda"][2030], "xx") for s in SCEN],
                       ["P/E on 2027E"] + [n(Iall["pe_mult"][s], "x1") for s in SCEN]],
              "text": f"Upside to bull is {n(m['up_down_ratio'], 'x')} times the downside to bear."})
    if t == "NEE":
        dv = CC["dominion"]["base"]
        S.append({"type": "stats", "title": "Dominion: more regulated, slightly accretive, near neutral on value",
                  "stats": [[n(dv["accretion"][2028], "spct"), "2028 EPS if it closes end 2027"], [f"{n(dv['reg_share_sa'], 'pct0')} to {n(dv['reg_share_pf'], 'pct0')}", "Regulated share of segment earnings"],
                            [n(dv["prob_weighted_effect"], "susd"), "Probability weighted value a share"]],
                  "text": f"Pending: Virginia decision due {d.s('11 Jan 2027', 'NEE Rule 425')}; never treated as completed. Pro forma debt / EBITDA {n(dv['pf_debt_to_ebitda'][2030], 'xx')} in 2030."})
    else:
        S.append({"type": "stats", "title": "Regulation is the swing factor, and it is mostly settled",
                  "stats": [[n(sh["roe_50"]["duk"], "spct"), "2030 EPS if ROE is half a point lower"], [n(sh["rate_100_common"]["duk"], "spct"), "2030 EPS if debt costs one point more"],
                            [d.s("1 Jan 2027", "DUK 8-K 17 Nov 2026"), "New North Carolina rates"]],
                  "text": f"Indiana filed for {d.s('10.2%', 'DUK 8-K 30 Nov 2026')} on {d.s('30 Nov 2026', 'DUK 8-K 30 Nov 2026')}. Ratings {d.s('Baa2', 'DUK 10-K 2025')} / {d.s('BBB+', 'DUK 10-K 2025')}."})
    S.append({"type": "bullets", "title": "Risks to the view",
              "items": ([f"NEER delivery, tax credit rules and supply chains", f"Funding costs: one point on debt costs is {n(sh['rate_100_common']['nee'], 'spct')} on 2030 EPS",
                         "Florida regulation after 2029; storm costs", "Dominion conditions or a termination fee",
                         f"Exit multiple: one turn lower is {n(sh['pe_minus1']['nee'], 'spct')} on fair value"] if t == "NEE" else
                        [f"Allowed returns across six states: half a point is {n(sh['roe_50']['duk'], 'spct')} on 2030 EPS", "Affordability as bills rise with the plan",
                         f"Capex delivery: 10% below plan is {n(sh['capex_90']['duk'], 'spct')} on 2030 EPS", "Storms in the Carolinas and Florida",
                         f"Exit multiple: one turn lower is {n(sh['pe_minus1']['duk'], 'spct')} on fair value"])})
    S.append({"type": "close", "title": "Summary",
              "items": [f"Estimated fair value {n(m['fv_low'], 'usd0')} to {n(m['fv_high'], 'usd0')}, base {n(m['fair_value'], 'usd')} vs {n(m['price'], 'usd')}",
                        f"EPS growth {n(m['eps_cagr_25_30'], 'pct')} a year to 2030",
                        "Full report, Excel model and sources on patrikvilbergsson.com"],
              "foot": "Independent student research from public sources. Not investment advice. No rating or price target."})
    d.s("10%", "shock definition")
    return d, {"file": f"{name.replace(' ', '-')}-deck.pptx", "title": name, "slides": S}


def comparison():
    CC = C.build()
    M = CC["M"]
    nn, dd = M["NEE"]["base"], M["DUK"]["base"]
    be, sh, dv = CC["breakevens"], {s["key"]: s for s in CC["shocks"]}, CC["dominion"]["base"]
    pos = sum(1 for a in SCEN for b in SCEN if CC["matrix"][a][b] > 0)
    d = Doc("NEE vs DUK")
    n = d.n
    S = [{"type": "title", "eyebrow": "Equity research · NEE vs DUK · data to 19 Dec 2026",
          "title": "NextEra or Duke? The evidence favours Duke, by a narrow margin",
          "sub": "Growth, valuation, capital intensity, leverage, financing risk and regulation, on one method for both. Prices: close 18 Dec 2026."},
         {"type": "stats", "title": "Duke leads, narrowly",
          "stats": [[f"{n((dd['upside'] - nn['upside']) * 100, 'd1')} pts", "Duke's lead in fair value vs price"], [f"{9 - pos} of 9", "Pairs of cases where Duke offers more value for its price"],
                    [n(abs(be["relative_move_at_parity"]), "pct"), "Relative price move that erases the lead"]],
          "text": f"Duke {n(dd['upside'], 'spct')} vs fair value; NEE {n(nn['upside'], 'spct')}. Duke for income and lower risk; NEE for growth."},
         {"type": "cbar", "title": "Duke offers more value for its price on every method but P/B",
          "cats": ["DDM", "P/E", "SOTP", "Weighted", "DCF", "P/B"],
          "series": [[t, [r2(M[t]["base"][k] / M[t]["base"]["price"] - 1) for k in ("ddm", "pe_value", "sotp", "fair_value", "dcf", "pb_value")]] for t in ("NEE", "DUK")],
          "unit": "Value vs price", "pct": True,
          "text": [f"Same cost of equity: NEE still {n(be['nee_upside_same_coe_as_duk'], 'spct')}.", f"NEE draws level at {n(be['nee_price_at_parity'], 'usd')} or {n(be['nee_pe_at_parity'], 'x1')} P/E."]},
         {"type": "table", "title": "Side by side, base cases", "head": ["", "NEE", "DUK"],
          "rows": [[lab, n(nn[k], u), n(dd[k], u)] for k, lab, u in (
              ("eps_cagr_25_30", "EPS growth 2025 to 2030", "pct"), ("div_yield", "Dividend yield 2027E", "pct"), ("pe_2027", "P/E 2027E", "x1"),
              ("ev_ebitda_2027", "EV / EBITDA 2027E", "x1"), ("capex_to_cfo", "Capex / cash flow 2026 to 2030", "xx"),
              ("external_to_mcap", "New debt and equity / value", "pct0"), ("debt_ebitda_2030", "Debt / EBITDA 2030E", "xx"),
              ("reg_share_2027", "Regulated share of earnings", "pct0"))],
          "text": "Same definitions for both companies; model estimates unless stated."},
         {"type": "cbar", "title": "NEE grows faster but needs twice the outside money",
          "cats": ["EPS growth 2025 to 2030", "Debt and equity / value"],
          "series": [[t, [r2(M[t]["base"]["eps_cagr_25_30"]), r2(M[t]["base"]["external_to_mcap"])]] for t in ("NEE", "DUK")], "unit": "", "pct": True,
          "text": [f"In the bear cases growth is close: {n(M['NEE']['bear']['eps_cagr_25_30'], 'pct')} vs {n(M['DUK']['bear']['eps_cagr_25_30'], 'pct')}.",
                   f"Capex / cash flow {n(nn['capex_to_cfo'], 'xx')} vs {n(dd['capex_to_cfo'], 'xx')}."]},
         {"type": "cbar", "title": "NEE is exposed to debt markets; Duke to regulators",
          "cats": ["Debt cost +1 pt", "Cost of equity +0.5", "ROE -0.5 pt", "Capex -10%", "P/E -1 turn"],
          "series": [[t, [r2(s[k]) for s in CC["shocks"] if s["key"] != "rate_100"]] for t, k in (("NEE", "nee"), ("DUK", "duk"))], "unit": "Change", "pct": True,
          "text": ["EPS 2030 for debt cost, ROE and capex; fair value for cost of equity and P/E."]},
         {"type": "table", "title": "Leverage and regulation", "head": ["", "NEE", "DUK"],
          "rows": [["Debt / EBITDA 2026E", n(nn["debt_ebitda_2026"], "xx"), n(dd["debt_ebitda_2026"], "xx")],
                   ["Debt / EBITDA 2030E", n(nn["debt_ebitda_2030"], "xx"), n(dd["debt_ebitda_2030"], "xx")],
                   ["Ratings Moody's / S&P", d.s("Baa1 / A-", "NEE 10-K 2025"), d.s("Baa2 / BBB+", "DUK 10-K 2025")],
                   ["Main allowed ROE", d.s("10.95% FPL to 2029", "NEE 10-K 2025"), d.s("9.8% North Carolina from 2027", "DUK 8-K 17 Nov 2026")],
                   ["Retail states", "1", "6"]],
          "text": "NEE starts stronger on credit; Duke's leverage falls while NEE's rises."},
         {"type": "table", "title": f"Duke is ahead in {9 - pos} of 9 scenario pairs", "head": ["NEE gap minus DUK gap", "DUK bear", "DUK base", "DUK bull"],
          "rows": [[f"NEE {a}"] + [n(CC["matrix"][a][b], "spct") for b in SCEN] for a in SCEN],
          "text": "NEE leads only when its case is better than Duke's."},
         {"type": "stats", "title": "Dominion does not change the answer",
          "stats": [[n(dv["accretion"][2028], "spct"), "NEE 2028 EPS if it closes"], [n(dv["prob_weighted_effect"], "susd"), "Probability weighted value a share"],
                    [f"{n(dv['reg_share_pf'], 'pct0')}", "NEE regulated share pro forma"]],
          "text": f"NEE fair value {n(dv['fair_value_sa'], 'usd')} standalone, {n(dv['fair_value_pw'], 'usd')} with the deal weighted. Pending; never treated as completed."},
         {"type": "bullets", "title": "What would flip the conclusion",
          "items": [f"NEE at {n(be['nee_price_at_parity'], 'usd')} with Duke unchanged", f"The market paying {n(be['nee_pe_at_parity'], 'x1')} NEE's 2027E EPS",
                    f"NEE bull against Duke base: NEE ahead by {n(CC['matrix']['bull']['base'] * 100, 'd1')} points",
                    f"Duke bear against NEE base: NEE ahead by {n(CC['matrix']['base']['bear'] * 100, 'd1')} points"]},
         {"type": "close", "title": "Conclusion",
          "items": [f"Duke favoured, by a narrow margin: {n(dd['upside'], 'spct')} vs {n(nn['upside'], 'spct')} to fair value",
                    "Duke: income and lower risk investors", "NextEra: growth investors who accept NEER and funding risk"],
          "foot": "Independent student research from public sources. Not investment advice. No ratings or price targets."}]
    for t in ("+1", "0.5", "-0.5", "-10%", "-1"):
        d.s(t, "shock labels")
    return d, {"file": "NEE-vs-DUK-deck.pptx", "title": "NEE vs DUK", "slides": S}


def build():
    out = []
    for f in (lambda: company("NEE"), lambda: company("DUK"), comparison):
        d, deck = f()
        stem = deck["file"].replace(".pptx", "")
        json.dump(d.reg, open(os.path.join(HERE, "out", stem + ".numbers.json"), "w"), indent=0)
        out.append(deck)
    json.dump(out, open(os.path.join(HERE, "out", "decks.json"), "w"), indent=1)
    return out


if __name__ == "__main__":
    print([x["file"] for x in build()])
