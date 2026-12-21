"""NEE vs DUK comparison report (PDF). Conclusion approved by Patrik on 20 Dec 2026: DUK favoured, by a narrow margin.

    python3 reports/build_comparison.py
"""
from lib import Doc, esc
from common import C, SCEN, DISCLAIMER, refs

RATING_LABEL = "Ratings, Moody's / S&amp;P (Feb 2026)"
UNIT = {"pct": "pct", "x": "x", "usd": "usd", "musd": "m"}


def build():
    CC = C.build()
    M, Rn, Rd = CC["M"], CC["R_n"], CC["R_d"]
    n_, d_ = M["NEE"]["base"], M["DUK"]["base"]
    be, sh, dv, H = CC["breakevens"], {s["key"]: s for s in CC["shocks"]}, CC["dominion"]["base"], CC["hist"]
    In, Id = C.inputs(C.NEE), C.inputs(C.DUK)
    d = Doc("NextEra vs Duke: comparison report")
    n = d.n
    for t, src in (("30%", "w_ddm and w_sotp"), ("40%", "w_pe"), ("40", "w_pe"), ("$1", "metric definition")):
        d.s(t, src)
    pos = sum(1 for a in SCEN for b in SCEN if CC["matrix"][a][b] > 0)
    gap = d_["upside"] - n_["upside"]

    d.add(f"""<div class='cover'><div class='eye'>Equity research · Utilities · NEE vs DUK · data to 19 Dec 2026</div>
<h1>NextEra or Duke? The evidence favours Duke, by a narrow margin</h1>
<p class='lede'>Both stocks trade above their base case fair values. Duke is closer: {n(abs(d_['upside']), 'pct')} above against {n(abs(n_['upside']), 'pct')} for NextEra,
with a better balance of upside and downside and a funding plan half the size relative to its value. NextEra grows faster and suits an investor who wants
growth and accepts NEER and financing risk. The margin is narrow: a relative price move of {n(abs(be['relative_move_at_parity']), 'pct')} would erase it.</p>
<div class='stats'>
<div class='stat'><b>{n(gap * 100, 'd1')} points</b><span>Duke's lead in fair value vs price (base cases)</span></div>
<div class='stat'><b>{9 - pos} of 9</b><span>Pairs of cases in which Duke offers more value for its price</span></div>
<div class='stat'><b>{n(d_['up_down_ratio'], 'x1')} vs {n(n_['up_down_ratio'], 'x1')}</b><span>Upside to bull per unit of downside to bear, DUK vs NEE</span></div></div>
{d.table(['Base case', 'NEE', 'DUK'], [
    ['Price, close 18 Dec 2026', n(n_['price'], 'usd'), n(d_['price'], 'usd')],
    ['Fair value range', f"{n(n_['fv_low'], 'usd0')} to {n(n_['fv_high'], 'usd0')}", f"{n(d_['fv_low'], 'usd0')} to {n(d_['fv_high'], 'usd0')}"],
    ['Base fair value', n(n_['fair_value'], 'usd'), n(d_['fair_value'], 'usd')], ['Fair value vs price', n(n_['upside'], 'spct'), n(d_['upside'], 'spct')],
    ['EPS growth 2025 to 2030', n(n_['eps_cagr_25_30'], 'pct'), n(d_['eps_cagr_25_30'], 'pct')],
    ['Dividend yield (2027E)', n(n_['div_yield'], 'pct'), n(d_['div_yield'], 'pct')]])}
<p class='small'>Neutral format: estimated fair value ranges and a relative view, no ratings and no price targets. {DISCLAIMER}</p></div>""")

    d.add(f"""<h2>1. The answer, and for whom</h2>
<p>The question: after adjusting for growth, valuation, capital intensity, leverage, financing risk and regulatory exposure, is NextEra (NEE) a more attractive
investment than Duke (DUK)? Neither company was assumed to be the better one; both were modelled with the same method, the same market inputs and the same
checks, and every figure here comes from those two models.</p>
<div class='find'><div class='k'>1</div><div><b>Valuation favours Duke on four of five methods.</b> Duke's value is higher relative to its price under the dividend model, the P/E method,
the sum of the parts and the DCF cross check; only the justified price to book favours NEE. The lead survives giving NEE the same cost of equity as Duke
(NEE then {n(be['nee_upside_same_coe_as_duk'], 'spct')}) and adding the Dominion deal.</div></div>
<div class='find'><div class='k'>2</div><div><b>NEE grows faster, but needs far more outside money.</b> Base case EPS growth is {n(n_['eps_cagr_25_30'], 'pct')} a year for NEE
and {n(d_['eps_cagr_25_30'], 'pct')} for Duke. NEE's plan needs new debt and equity worth {n(n_['external_to_mcap'], 'pct0')} of its market value by 2030;
Duke's needs {n(d_['external_to_mcap'], 'pct0')}. In the bear cases the growth gap almost disappears
({n(M['NEE']['bear']['eps_cagr_25_30'], 'pct')} vs {n(M['DUK']['bear']['eps_cagr_25_30'], 'pct')}).</div></div>
<div class='find'><div class='k'>3</div><div><b>They carry different risks.</b> NEE is exposed to debt markets and NEER delivery: a one point rise in debt costs lowers its 2030
EPS by {n(abs(sh['rate_100_common']['nee']), 'pct')} against {n(abs(sh['rate_100_common']['duk']), 'pct')} for Duke. Duke is exposed to regulators: half a point
less allowed ROE lowers its 2030 EPS by {n(abs(sh['roe_50']['duk']), 'pct')} against {n(abs(sh['roe_50']['nee']), 'pct')} for NEE.</div></div>
<div class='find'><div class='k'>4</div><div><b>The lead is narrow.</b> Duke's gap to fair value is smaller by {n(gap * 100, 'd1')} points. NEE would draw level at a price of
{n(be['nee_price_at_parity'], 'usd')} ({n(be['relative_move_at_parity'], 'spct')}), or if the market paid {n(be['nee_pe_at_parity'], 'x1')} 2027E EPS
instead of {n(In['pe_mult'], 'x1')}.</div></div>
<div class='box'><h3>Which investor each stock suits</h3><ul>
<li><b>Duke</b>: an income investor who wants a {n(d_['div_yield'], 'pct')} yield, fully regulated earnings, a smaller funding need and a price close to fair value.
The trade off is slower growth and dividend growth of about {n(Id['dps_g'], 'pct0')} a year.</li>
<li><b>NextEra</b>: a growth investor who expects NEER to deliver and funding costs to stay contained, and accepts paying above the base case fair value for
{n(In['dps_g_2728'], 'pct0')} dividend growth and faster EPS growth. The Dominion deal, if it closes, makes NEE more regulated without changing its value much.</li></ul></div>
{d.fig('cmp_ranges', 'Figure 1. Bear, base and bull fair value against today&#39;s price.')}""")

    def mrow(k, lab=None):
        row = [r for r in C.TABLE if r[1] == k][0]
        u = {"pct": "pct", "x": "x", "usd": "usd", "musd": "m"}[row[3]]
        a, b = n_[k], d_[k]
        return [lab or row[2], n(a, u), n(b, u), C.edge(row[4], a, b) or ""]

    d.add(f"""<div class='sec'></div><h2>2. Valuation</h2>
{d.fig('cmp_methods', 'Figure 2. Value under each method against the price, base cases.')}
{d.table(['Metric', 'NEE', 'DUK', 'Favours'], [mrow(k) for k in ('pe_2027', 'peg', 'div_yield', 'ev_ebitda_2027', 'p_book', 'implied_coe', 'coe', 'return_gap', 'upside')])}
<p><b>Is it only the risk premium?</b> NEE's cost of equity includes a {n(In['coe_premium'], 'pct2')} premium for NEER and its funding need; Duke's has none.
Removing it lifts NEE's fair value to {n(be['nee_fv_same_coe_as_duk'], 'usd')}, still {n(abs(be['nee_upside_same_coe_as_duk']), 'pct')} below the price. Adding
the same premium to Duke takes Duke to {n(be['duk_upside_with_nee_premium'], 'spct')}, still ahead. NEE would need a cost of equity
{n(abs(be['nee_premium_at_parity']), 'pct2')} below Duke's to draw level. The premium is not what decides the comparison.</p>
<p><b>Where the methods disagree.</b> The return implied by today's price in the dividend model is higher for NEE ({n(n_['implied_coe'], 'pct')} vs
{n(d_['implied_coe'], 'pct')}), because NEE's dividends grow faster; on cash returns alone and at equal risk NEE would look cheaper. The multiple based
methods disagree: on the sum of the parts NEER is worth {n(In['neer_pe'], 'x1')} its earnings, and NEE's P/E of {n(n_['pe_2027'], 'x1')} already pays more than
that for the group. The justified price to book favours NEE because NEE earns a higher return on book equity.</p>""")

    d.add(f"""<div class='sec'></div><h2>3. Growth</h2>
{d.table(['Metric', 'NEE', 'DUK', 'Favours'], [mrow(k) for k in ('eps_cagr_25_30', 'dps_cagr_26_30', 'ratebase_cagr_25_30', 'reg_share_ni_growth')] + [
    ['Adjusted EPS growth 2021 to 2025 (reported)', n(H['NEE']['adj_eps_cagr_21_25'], 'pct'), n(H['DUK']['adj_eps_cagr_21_25'], 'pct'), 'NEE'],
    ['Dividend growth 2021 to 2025 (reported)', n(H['NEE']['dps_cagr_21_25'], 'pct'), n(H['DUK']['dps_cagr_21_25'], 'pct'), 'NEE'],
    ['Management long term EPS growth (guidance)', d.s('8%+', 'NEE Q3 2026 release'), d.s('5% to 7%', 'DUK Q4 2025 release'), '']])}
<p>NEE's regulated utility grows about as fast as Duke's: FPL net plant grows {n(n_['ratebase_cagr_25_30'], 'pct')} a year against {n(d_['ratebase_cagr_25_30'], 'pct')}
for Duke's utilities. The extra growth comes from NEER, which supplies {n(1 - n_['reg_share_ni_growth'], 'pct0')} of NEE's earnings growth. Duke's regulated growth
exceeds its total growth (share above {n(1.0, 'pct0')}) because parent costs and Brookfield's share of Florida rise.</p>
{d.fig('cmp_growth_funding', 'Figure 3. Growth and the outside money it needs, base cases.')}
<h2>4. Capital intensity and financing</h2>
{d.table(['Metric', 'NEE', 'DUK', 'Favours'], [mrow(k) for k in ('capex_26_30', 'capex_to_mcap', 'capex_to_cfo', 'capex_per_ni_gain', 'external_to_mcap', 'equity_to_mcap', 'share_growth_25_30', 'cost_debt_2030', 'interest_to_ebitda_2030')] + [
    ['Capex / operating cash flow 2021 to 2025 (reported)', n(H['NEE']['capex_to_cfo_21_25'], 'xx'), n(H['DUK']['capex_to_cfo_21_25'], 'xx'), 'DUK']])}
<p>Per dollar of added earnings the two plans cost about the same ({n(n_['capex_per_ni_gain'], 'x1')} vs {n(d_['capex_per_ni_gain'], 'x1')}). The difference is scale:
NEE's plan is {n(n_['capex_to_cfo'], 'xx')} its operating cash flow, so most of it is borrowed. The history says the same: from 2021 to 2025 NEE spent
{n(H['NEE']['capex_to_cfo_21_25'], 'xx')} its cash flow and Duke {n(H['DUK']['capex_to_cfo_21_25'], 'xx')}.</p>""")

    d.add(f"""<h2>5. Leverage and credit</h2>
{d.table(['Metric', 'NEE', 'DUK', 'Favours'], [mrow(k) for k in ('debt_ebitda_2026', 'debt_ebitda_2030', 'cfo_debt_2026', 'cfo_debt_2030', 'debt_cagr_25_30')] + [
    [RATING_LABEL, d.s('Baa1 / A-', 'NEE 10-K 2025'), d.s('Baa2 / BBB+', 'DUK 10-K 2025'), 'NEE']])}
<p>NEE starts with the stronger ratings and lower leverage, but its leverage rises while Duke's falls: by 2030 NEE's debt to EBITDA is
{n(n_['debt_ebitda_2030'], 'xx')} against {n(d_['debt_ebitda_2030'], 'xx')}, and cash flow to debt {n(n_['cfo_debt_2030'], 'pct')} against
{n(d_['cfo_debt_2030'], 'pct')}. EBITDA is a segment proxy in both models; the trend is more reliable than the level.</p>
<h2>6. Regulatory exposure</h2>
{d.table(['', 'NEE', 'DUK'], [
    ['Rate regulated share of 2027E segment earnings', n(n_['reg_share_2027'], 'pct0'), n(d_['reg_share_2027'], 'pct0')],
    ['Retail jurisdictions', 'Florida', 'North Carolina, South Carolina, Florida, Indiana, Ohio, Kentucky'],
    ['Main allowed ROE', f"{d.s('10.95%', 'NEE 10-K 2025')} (range {d.s('9.95%', 'NEE 10-K 2025')} to {d.s('11.95%', 'NEE 10-K 2025')}), FPL to {d.s('2029', 'NEE 10-K 2025')}",
     f"{d.s('9.8%', 'DUK 8-K 17 Nov 2026')} North Carolina from {d.s('1 Jan 2027', 'DUK 8-K 17 Nov 2026')}; {d.s('10.3%', 'DUK 10-K 2025')} Florida"],
    ['Equity ratio allowed', d.s('59.6%', 'NEE 10-K 2025'), d.s('53%', 'DUK 8-K 17 Nov 2026') + ' (North Carolina)'],
    ['Model base earned ROE', n(In['fpl_roe'], 'pct'), n(Id['util_roe'], 'pct')],
    ['2030 EPS if allowed ROE is half a point lower', n(sh['roe_50']['nee'], 'spct'), n(sh['roe_50']['duk'], 'spct')]], num_from=9)}
<p>NEE has one regulator and a settled four year agreement with a mechanism that steadies earned returns; its regulatory risk until 2029 is low, but the Dominion
approvals add Virginia, the Carolinas and federal reviews. Duke answers to six state commissions, but its largest state is now settled from January 2027.
Duke's earnings depend more on regulators because all of them are regulated; NEE's depend more on markets because {n(1 - n_['reg_share_2027'], 'pct0')} are not.</p>
{d.fig('cmp_shocks', 'Figure 4. The same shocks applied to both base cases.')}""")

    d.add(f"""<div class='sec'></div><h2>7. Scenarios against each other</h2>
<p>Each company has its own bear, base and bull case, and they need not happen together. The matrix compares every pair: NEE's gap to fair value minus Duke's.
NEE comes out ahead in {pos} of the 9 pairs, each time when its case is better than Duke's; in the three like for like pairs Duke is ahead.</p>
<div class='two'><div>{d.fig('cmp_matrix', 'Figure 5. NEE gap minus DUK gap, by scenario pair.')}</div><div>
{d.table(['Fair value', 'Bear', 'Base', 'Bull'], [['NEE'] + [n(M['NEE'][s]['fair_value'], 'usd') for s in SCEN], ['DUK'] + [n(M['DUK'][s]['fair_value'], 'usd') for s in SCEN],
    ['NEE vs price'] + [n(M['NEE'][s]['upside'], 'spct') for s in SCEN], ['DUK vs price'] + [n(M['DUK'][s]['upside'], 'spct') for s in SCEN]])}
<p>NEE's range is lopsided: its bull case is {n(M['NEE']['bull']['upside'], 'spct')} and its bear case {n(M['NEE']['bear']['upside'], 'spct')}. Duke's is closer to symmetric,
{n(M['DUK']['bull']['upside'], 'spct')} and {n(M['DUK']['bear']['upside'], 'spct')}.</p></div></div>
<h2>8. Does Dominion change the answer?</h2>
<p>No. If the combination closes at the end of 2027 it lifts NEE's 2028 EPS by {n(dv['accretion'][2028], 'pct')} and its regulated share of earnings from
{n(dv['reg_share_sa'], 'pct0')} to {n(dv['reg_share_pf'], 'pct0')}, closer to Duke. But it adds {n(dv['deal_value_effect'], 'susd')} a share if it closes and
{n(dv['prob_weighted_effect'], 'susd')} weighted by the {n(dv['p_close'], 'pct0')} chance of closing, so NEE's fair value moves from {n(dv['fair_value_sa'], 'usd')} to
{n(dv['fair_value_pw'], 'usd')}. Pro forma debt to EBITDA is higher ({n(dv['pf_debt_to_ebitda'][2030], 'xx')} in 2030), though all three rating agencies have said the
deal would improve NEE's downgrade thresholds. The deal is pending (Virginia decision due {d.s('11 Jan 2027', 'NEE Rule 425, 17 Dec 2026')}) and is never treated as completed.</p>
<h2>9. What would flip the conclusion</h2><ul>
<li>NEE's price falling to about {n(be['nee_price_at_parity'], 'usd')} with Duke's unchanged (or Duke rising by a similar amount).</li>
<li>The market paying {n(be['nee_pe_at_parity'], 'x1')} NEE's 2027E EPS, a level that needs confidence in NEER's full plan.</li>
<li>NEE's bull case against Duke's base case: NEE leads by {n(CC['matrix']['bull']['base'] * 100, 'd1')} points.</li>
<li>A weaker Duke rate outcome: Duke's bear case against NEE's base case puts NEE ahead by {n(CC['matrix']['base']['bear'] * 100, 'd1')} points.</li></ul>""")

    def side(key, kind, first_n=None, first_d=None):
        out = []
        for t, R, f in (("NEE", Rn, first_n), ("DUK", Rd, first_d)):
            out.append([f"{t}"] + [n(f, kind) if f is not None else ""] + [n(R["base"][key][y], kind) for y in C.YEARS])
        return out
    fc = []
    for lab, key, kind, fn, fd in (("EPS ($)", "eps", "x", In["eps_2025"], Id["eps_2025"]), ("Dividend per share ($)", "dps", "x", None, None),
                                   ("Payout ratio", "payout", "pct0", None, None), ("Capital expenditure ($m)", "capex", "m", In["nee_capex_2025"], Id["nee_capex_2025"]),
                                   ("Operating cash flow ($m)", "cfo", "m", None, None), ("Debt ($m)", "debt", "m", Rn["base"]["debt"][2025], Rd["base"]["debt"][2025]),
                                   ("Debt / EBITDA", "debt_to_ebitda", "x", None, None), ("Cash flow / debt", "cfo_to_debt", "pct", None, None),
                                   ("Average cost of debt", "cost", "pct", Rn["base"]["cost"][2025], Rd["base"]["cost"][2025])):
        fc.append([f"<b>{lab}</b>", "", "", "", "", "", ""])
        fc += side(key, kind, fn, fd)
    db = {}
    import csv, os
    for r in csv.DictReader(open(os.path.join(C.ROOT, "shared", "data", "database.csv"))):
        db[(r["ticker"], r["period"])] = r
    disc = {(r["ticker"], r["period"], r["metric"]): r["value"] for r in csv.DictReader(open(os.path.join(C.ROOT, "shared", "data", "company_disclosures.csv")))}
    hist = []
    for lab, f, kind in (("Adjusted EPS ($)", lambda t, y: float(disc[(t, f"FY{y}", "adjusted_eps")]), "x"),
                         ("Dividends declared per share ($)", lambda t, y: float(db[(t, f"FY{y}")]["dps_declared"]), "x"),
                         ("Operating cash flow ($m)", lambda t, y: float(db[(t, f"FY{y}")]["cfo"]) / 1e6, "m"),
                         ("Capital expenditure ($m)", lambda t, y: float(db[(t, f"FY{y}")]["capex"]) / 1e6, "m"),
                         ("Total debt ($m)", lambda t, y: float(db[(t, f"FY{y}")]["total_debt"]) / 1e6, "m"),
                         ("Shareholders' equity ($m)", lambda t, y: float(db[(t, f"FY{y}")]["equity"]) / 1e6, "m")):
        hist.append([f"<b>{lab}</b>", "", "", "", "", ""])
        for t in ("NEE", "DUK"):
            hist.append([t] + [n(f(t, y), kind, "Stage 2 database") for y in range(2021, 2026)])
    d.add(f"""<div class='sec'></div><h2>10. Side by side forecast, base cases</h2>
<p>The two base cases line by line. 2025 is reported (EPS on the companies' adjusted basis); 2026 is guidance based; 2027 to 2030 are model estimates.</p>
{d.table(['', '2025A', '2026E', '2027E', '2028E', '2029E', '2030E'], fc)}
<h2>11. Reported history, 2021 to 2025</h2>
<p>From the companies' 10-K filings (XBRL) and earnings releases. NEE's debt rose {n(float(db[('NEE', 'FY2025')]['total_debt']) / float(db[('NEE', 'FY2021')]['total_debt']) - 1, 'pct0')} over the period and Duke's
{n(float(db[('DUK', 'FY2025')]['total_debt']) / float(db[('DUK', 'FY2021')]['total_debt']) - 1, 'pct0')}.</p>
{d.table(['', '2021', '2022', '2023', '2024', '2025'], hist)}""")

    rows = []
    for dim, k, lab, unit, better in C.TABLE:
        u = {"pct": "pct", "x": "x", "usd": "usd", "musd": "m"}[unit]
        rows.append([esc(dim), esc(lab)] + [n(M[t][s][k], u) for t in ("NEE", "DUK") for s in SCEN] + [C.edge(better, n_[k], d_[k])])
    d.add(f"""<div class='sec'></div><h2>Appendix A. Every comparison metric, all cases</h2>
<p class='small'>Same definition for both companies; from comparison/compare.py and nee_vs_duk.xlsx. "Favours" is for the base cases; within 2% is Even.
A count of metrics is not a verdict: they overlap and carry different weight.</p>
{d.table(['Dimension', 'Metric', 'NEE bear', 'NEE base', 'NEE bull', 'DUK bear', 'DUK base', 'DUK bull', 'Favours'], rows, num_from=2)}
<h2>Appendix B. Method</h2><ul>
<li>Both models: utility earnings from rate base times equity share times earned ROE; funding with debt as the balancing item; three stage dividend model,
forward P/E and sum of the parts weighted 30/40/30; cost of equity from the {n(In['rf'], 'pct2')} ten year Treasury, a beta of {n(In['beta'], 'x')} and Damodaran's
{n(In['erp'], 'pct2')} implied equity risk premium.</li>
<li>Shocks change one input in both base cases. The debt cost shock is shown on one definition for both (shock times the share of debt not recovered in rates
times cumulative gross issuance, after tax), because the Duke model reprices only new parent debt.</li>
<li>Labels: Reported, Reported (non-GAAP), Guidance, Market, Management forecast, Assumption. No consensus estimates are used.</li>
<li>checks.py ties every comparison input to the company workbooks, recomputes every metric, shock and break even, and attacks each finding.</li></ul>
<h2>Sources</h2>{refs(d, [
    "Company sources are listed in the NextEra Energy and Duke Energy reports.",
    "Duke Energy Corporation. (2026). Current report on Form 8-K: North Carolina Utilities Commission orders (accession 0001104659-26-128747). U.S. Securities and Exchange Commission. https://www.sec.gov/",
    "NextEra Energy, Inc. (2026). Rule 425 communication: Regulatory update on the proposed combination with Dominion Energy (accession 0001104659-26-138570). U.S. Securities and Exchange Commission. https://www.sec.gov/",
    "Damodaran, A. (2026). Implied equity risk premium, December 1, 2026 [Data set]. NYU Stern School of Business. https://pages.stern.nyu.edu/~adamodar/New_Home_Page/home.htm",
    "U.S. Department of the Treasury. (2026). Daily Treasury par yield curve rates, December 18, 2026 [Data set]. https://home.treasury.gov/"])}""")
    return d.write("NEE-vs-DUK-comparison-report")


if __name__ == "__main__":
    print(build())
