"""NextEra Energy report (PDF) and one page summary, every figure from the approved engine.

    python3 reports/build_nextera.py
"""
from lib import Doc
from common import (C, SCEN, YEARS, DISCLAIMER, assumptions_table, coe_table, ddm_grid, forecast_table, history,
                    pe_grid, peers_table, refs, scenario_table, valuation_table)

REFS = [
    "Damodaran, A. (2026a). Betas by sector (US) [Data set]. NYU Stern School of Business. https://pages.stern.nyu.edu/~adamodar/New_Home_Page/datafile/Betas.html",
    "Damodaran, A. (2026b). Implied equity risk premium, December 1, 2026 [Data set]. NYU Stern School of Business. https://pages.stern.nyu.edu/~adamodar/New_Home_Page/home.htm",
    "Dominion Energy, Inc., & NextEra Energy, Inc. (2026). Joint proxy statement/prospectus (Form DEFM14A, accession 0001104659-26-087585). U.S. Securities and Exchange Commission. https://www.sec.gov/",
    "NextEra Energy, Inc. (2026a). Annual report on Form 10-K for the fiscal year ended December 31, 2025 (accession 0000753308-26-000015). U.S. Securities and Exchange Commission. https://www.sec.gov/",
    "NextEra Energy, Inc. (2026b). Quarterly report on Form 10-Q for the quarter ended September 30, 2026 (accession 0000753308-26-000081). U.S. Securities and Exchange Commission. https://www.sec.gov/",
    "NextEra Energy, Inc. (2026c). NextEra Energy reports third-quarter 2026 financial results (Form 8-K, Exhibit 99, accession 0000753308-26-000077). U.S. Securities and Exchange Commission. https://www.sec.gov/",
    "NextEra Energy, Inc. (2026d). Fourth-quarter and full-year 2025 financial results (Form 8-K, Exhibit 99, accession 0000753308-26-000007). U.S. Securities and Exchange Commission. https://www.sec.gov/",
    "NextEra Energy, Inc. (2026e). Rule 425 communication: Regulatory update on the proposed combination with Dominion Energy (accession 0001104659-26-138570). U.S. Securities and Exchange Commission. https://www.sec.gov/Archives/edgar/data/753308/000110465926138570/tm2627455d17_425.htm",
    "Florida Power & Light Company. (2026). First mortgage bonds offering (Form 8-K filed by NextEra Energy, accession 0000753308-26-000092). U.S. Securities and Exchange Commission. https://www.sec.gov/",
    "Peer earnings releases (Form 8-K, Exhibit 99.1), Q3 2026: American Electric Power (0000004904-26-000069), Constellation Energy (0001868275-26-000116), Dominion Energy (0001193125-26-439883), Duke Energy (0001326160-26-000048), Entergy (0000065984-26-000322), Eversource Energy (0001104659-26-122703), Southern Company (0000092122-26-000071), Xcel Energy (0000072903-26-000178).",
    "StockAnalysis. (2026). Historical stock prices, close of December 18, 2026. https://stockanalysis.com/",
    "U.S. Department of the Treasury. (2026). Daily Treasury par yield curve rates, December 18, 2026 [Data set]. https://home.treasury.gov/",
]


def build():
    CC = C.build()
    R, M = CC["R_n"], CC["M"]
    o, m = R["base"], M["NEE"]["base"]
    I = C.inputs(C.NEE)
    Iall = C.NEE.load_inputs()
    dv = CC["dominion"]["base"]
    d = Doc("NextEra Energy (NEE): equity research report")
    n = d.n
    P = I["price"]
    fpl27, neer27 = o["fpl_ni"][2027], o["neer_ni"][2027]

    # ------------------------------------------------------------ cover
    d.add(f"""<div class='cover'><div class='eye'>Equity research · Utilities · NYSE: NEE · data to 19 Dec 2026</div>
<h1>NextEra Energy: a great utility priced for a growth engine it has to fund</h1>
<p class='lede'>FPL earns a high, contracted return and NEER grows fast, but at {n(P, 'usd', 'close 18 Dec 2026')} the shares sit above
every primary method except P/E. The base case fair value is {n(m['fair_value'], 'usd')}, in a range of {n(m['fv_low'], 'usd0')} to
{n(m['fv_high'], 'usd0')}. The pending Dominion combination raises earnings per share but adds little value per share.</p>
<div class='stats'>
<div class='stat'><b>{n(m['fv_low'], 'usd0')} to {n(m['fv_high'], 'usd0')}</b><span>Estimated fair value range (base {n(m['fair_value'], 'usd')})</span></div>
<div class='stat'><b>{n(m['upside'], 'spct')}</b><span>Base fair value vs {n(P, 'usd')} price</span></div>
<div class='stat'><b>{n(m['eps_cagr_25_30'], 'pct')}</b><span>EPS growth a year, 2025 to 2030 (base)</span></div></div>
{d.table(['Scenario', 'Fair value', 'vs price', 'EPS 2027E', 'EPS growth 2025 to 2030'],
         [[s.title(), n(M['NEE'][s]['fair_value'], 'usd'), n(M['NEE'][s]['upside'], 'spct'), n(R[s]['eps'][2027], 'usd'),
           n(M['NEE'][s]['eps_cagr_25_30'], 'pct')] for s in SCEN])}
<p class='small'>Neutral format: an estimated fair value range, no rating and no price target. Labels used throughout: Reported,
Reported (non-GAAP), Guidance, Market, Management forecast, Assumption. {DISCLAIMER}</p></div>""")

    # ------------------------------------------------------------ 1 summary
    d.add(f"""<h2>1. Investment summary</h2>
<div class='find'><div class='k'>1</div><div><b>The utility is worth its premium; the whole company is priced for more.</b>
FPL is valued at {n(I['fpl_pe'], 'x1')} its 2027E earnings in the sum of the parts and earns {n(I['fpl_roe'], 'pct')} on equity in the base
case, inside its authorized range of {d.s('9.95%', 'FPL 2025 rate agreement')} to {d.s('11.95%', 'FPL 2025 rate agreement')}. Adding NEER at
{n(I['neer_pe'], 'x1')} and corporate costs gives {n(o['sotp'], 'usd')} a share, {n(abs(o['sotp'] / P - 1), 'pct')} below the price.</div></div>
<div class='find'><div class='k'>2</div><div><b>Growth is real but leans on NEER and on outside money.</b> Base case EPS grows
{n(m['eps_cagr_25_30'], 'pct')} a year to {n(o['eps'][2030], 'usd')} in 2030, close to management's
{d.s('8%+', 'Q3 2026 release: 8%+ standalone through 2032')} target. NEER supplies {n(1 - m['reg_share_ni_growth'], 'pct0')} of the earnings growth.
Capital spending of {n(m['capex_26_30'], 'bn0')} over 2026 to 2030 is {n(m['capex_to_cfo'], 'xx')} operating cash flow, so debt rises from
{n(o['debt'][2025], 'bn0')} to {n(o['debt'][2030], 'bn0')}.</div></div>
<div class='find'><div class='k'>3</div><div><b>The market already pays for the good case.</b> The return implied by today's price in the
dividend model is {n(o['implied_coe'], 'pct')}, below the {n(o['coe'], 'pct')} cost of equity. The P/E method at
{n(I['pe_mult'], 'x1')} 2027E EPS gives {n(o['pe_value'], 'usd')}, about today's price; the dividend model gives {n(o['ddm'], 'usd')}.</div></div>
<div class='find'><div class='k'>4</div><div><b>Dominion: more regulated, slightly accretive, close to neutral on value.</b> If it closes at the end of 2027,
EPS is {n(dv['accretion'][2028], 'pct')} higher in 2028 and the regulated share of segment earnings rises from {n(dv['reg_share_sa'], 'pct0')}
to {n(dv['reg_share_pf'], 'pct0')}. On 2028E run rate earnings the deal is worth {n(dv['deal_value_effect'], 'susd')} a share if it closes, and
{n(dv['prob_weighted_effect'], 'susd')} weighted by an {n(dv['p_close'], 'pct0')} chance of closing. The standalone fair value excludes it.</div></div>
<div class='box'><h3>What would change the view</h3><ul>
<li>NEER delivering its plan in full and the market keeping a {n(Iall['pe_mult']['bull'], 'x1')} multiple: the bull case gives {n(M['NEE']['bull']['fair_value'], 'usd')}.</li>
<li>A lower cost of equity: with no company premium (the cost of equity used for Duke), the fair value is {n(CC['breakevens']['nee_fv_same_coe_as_duk'], 'usd')}.</li>
<li>Higher funding costs or slower NEER: the bear case gives {n(M['NEE']['bear']['fair_value'], 'usd')}.</li></ul></div>
{d.fig('nee_football', 'Figure 1. Value per share by method, base case. Primary methods weighted 30% DDM, 40% P/E, 30% sum of the parts.')}""")

    # ------------------------------------------------------------ 2 business
    d.add(f"""<div class='sec'></div><h2>2. The business</h2>
<p>NextEra has two engines. <b>Florida Power &amp; Light (FPL)</b> is a regulated electric utility. Its earnings follow its rate base (net plant),
the equity share of that rate base and the return on equity the Florida Public Service Commission allows. FPL earned
{n(I['fpl_ni_2025'], 'm', 'NEE 10-K 2025')} million in 2025 on net plant of {n(I['fpl_ppe_2025'], 'bn')}.</p>
<p><b>NextEra Energy Resources (NEER)</b> builds and owns wind, solar, storage, nuclear and gas assets, mostly under long term contracts.
Its backlog stood at {d.s('36.7', 'Q3 2026 release')} GW at 30 Sep 2026. NEER grows faster than FPL but needs more capital per dollar of
earnings and depends on tax credits, supply chains and power prices. A corporate segment holds holding company debt.</p>
{d.fig('nee_mix', f"Figure 2. Segment net income, base case. NEER is {n(neer27 / (fpl27 + neer27), 'pct0')} of 2027E segment earnings.")}
<h3>Regulation in Florida</h3>
<p>The FPSC approved FPL's 2025 rate agreement in January 2026. It runs from January 2026 to at least December 2029 with an authorized ROE of
{d.s('10.95%', 'NEE 10-K 2025')} (range {d.s('9.95%', 'NEE 10-K 2025')} to {d.s('11.95%', 'NEE 10-K 2025')}), an equity ratio of
{d.s('59.6%', 'NEE 10-K 2025')} and a rate stabilization mechanism of up to about {d.s('$1.5', 'NEE 10-K 2025')} billion after tax, which lets FPL
manage its earned ROE inside the range. New large load tariffs apply to customers of {d.s('50', 'NEE 10-K 2025')} MW or more. Rate risk is therefore
low until 2029; the model's base earned ROE of {n(I['fpl_roe'], 'pct')} sits above the midpoint, which the mechanism has supported in the past.</p>
<h3>Credit</h3><p>NEE is rated {d.s('Baa1', 'NEE 10-K 2025')} by Moody's and {d.s('A-', 'NEE 10-K 2025')} by S&amp;P and Fitch (February 2026).
FPL raised first mortgage bonds in December 2026 at {d.s('5.75%', 'FPL 8-K 4 Dec 2026')} for ten years and {d.s('6.30%', 'FPL 8-K 4 Dec 2026')}
for thirty, a useful check on the {n(I['new_debt_rate'], 'pct')} average rate the model uses for new group debt.</p>""")

    # ------------------------------------------------------------ 3 history
    d.add(f"""<h2>3. Financial history</h2>
<p>Reported figures, fiscal 2021 to 2025 and the first nine months of 2026. GAAP earnings swing with hedge marks at NEER, so the company's adjusted EPS
is the earnings line used for growth and valuation. Adjusted EPS grew {n(CC['hist']['NEE']['adj_eps_cagr_21_25'], 'pct')} a year from 2021 to 2025 and
dividends {n(CC['hist']['NEE']['dps_cagr_21_25'], 'pct')} a year, while capital spending ran at {n(CC['hist']['NEE']['capex_to_cfo_21_25'], 'xx')}
operating cash flow and debt grew {n(CC['hist']['NEE']['debt_cagr_21_25'], 'pct')} a year.</p>
{history(d, 'NEE')}
<p class='small'>Capital expenditure is NEE's total of capital expenditures, independent power and other investments and nuclear fuel purchases.
Total debt includes short term borrowings and current maturities. 9M 2026 adjusted EPS is the sum of the three quarterly releases.</p>""")

    # ------------------------------------------------------------ 4 forecast
    d.add(f"""<div class='sec'></div><h2>4. Forecast, 2026 to 2030</h2>
<p>FPL earnings are rebuilt from the rate base: net plant rolls forward with the FPL capital plan in the merger proxy, scaled up by
{n(o['fpl_uplift'], 'x')} to match the larger plan in the Q3 2026 10-Q, less depreciation at {n(I['fpl_dep_rate'], 'pct')} of opening plant;
equity is {n(I['fpl_eq_share'], 'pct0')} of net plant and earns the base ROE. NEER is management's forecast from the merger proxy times a delivery factor
({n(I['neer_real'], 'pct0')} in the base case). Corporate costs follow management's forecast plus the effect of any change in debt costs.
Fiscal 2026 EPS is guidance ({n(I['eps_2026'], 'usd')}, top of the range), never treated as reported.</p>
{forecast_table(d, o, 'NEE', [('FPL net income ($m)', 'fpl_ni', 'm', I['fpl_ni_2025']), ('NEER net income ($m)', 'neer_ni', 'm', None),
    ('Corporate ($m)', 'corp', 'm', None), ('Net income ($m)', 'ni', 'm', o['ni_2025']), ('Average diluted shares (m)', 'avg_dil', 'd1', I['dil_2025']),
    ('EPS ($)', 'eps', 'x', I['eps_2025']), ('Dividend per share ($)', 'dps', 'x', None), ('Payout ratio', 'payout', 'pct0', None),
    ('Operating cash flow ($m)', 'cfo', 'm', None), ('Capital expenditure ($m)', 'capex', 'm', I['nee_capex_2025']),
    ('Net new debt ($m)', 'net_new_debt', 'm', None), ('Debt ($m)', 'debt', 'm', o['debt'][2025]), ('Debt / EBITDA', 'debt_to_ebitda', 'x', None),
    ('Cash flow / debt', 'cfo_to_debt', 'pct', None)])}
<p class='small'>2025A net income is adjusted EPS times diluted shares. Management forecast for comparison: net income of
{n(C.NEE.load_series()['mgmt_ni'][2030], 'm', 'DEFM14A')} million in 2030; the base case is {n(abs(o['ni_vs_mgmt'][2030]), 'pct')} {'below' if o['ni_vs_mgmt'][2030] < 0 else 'above'} it.</p>
{d.fig('nee_eps', 'Figure 3. EPS by scenario. 2025 reported (non-GAAP); 2026 guidance; 2027 to 2030 estimates.')}""")

    # ------------------------------------------------------------ 5 funding
    d.add(f"""<h2>5. Funding and the balance sheet</h2>
<p>The plan is funded in a fixed order: operating cash flow (net income plus depreciation, times a conversion factor of {n(I['cfo_conv'], 'pct0')}),
asset recycling of {n(I['recycling'], 'm')} million a year, new equity, and debt as the balancing item. New equity is mostly already contracted through three
series of equity units that settle in 2027 and 2029, adding {n(o['u1'] + o['u2'] + o['u3'], 'd1')} million shares at today's price, plus
{n(I['other_equity'], 'm')} million a year of other issuance from 2027.</p>
{d.table(['2026 to 2030, base case', 'Amount ($m)', 'Share of uses'], [
    ['Capital expenditure', n(m['capex_26_30'], 'm'), n(m['capex_26_30'] / (m['capex_26_30'] + sum(o['div_paid'][y] for y in YEARS)), 'pct0')],
    ['Dividends', n(sum(o['div_paid'][y] for y in YEARS), 'm'), n(sum(o['div_paid'][y] for y in YEARS) / (m['capex_26_30'] + sum(o['div_paid'][y] for y in YEARS)), 'pct0')],
    ['Operating cash flow', n(sum(o['cfo'][y] for y in YEARS), 'm'), ''],
    ['Asset recycling', n(5 * I['recycling'], 'm'), ''],
    ['New equity (units and other)', n(m['equity_26_30'], 'm'), ''],
    ['Net new debt', n(m['net_new_debt_26_30'], 'm'), '']])}
<p>Debt reaches {n(o['debt'][2030], 'bn0')} by 2030 and debt to EBITDA rises from {n(o['debt_to_ebitda'][2026], 'xx')} to {n(o['debt_to_ebitda'][2030], 'xx')}.
Cash flow to debt, a proxy for the rating agencies' FFO to debt, eases from {n(o['cfo_to_debt'][2026], 'pct')} to {n(o['cfo_to_debt'][2030], 'pct')}.
The average cost of debt rises from {n(o['cost'][2025], 'pct')} to {n(o['cost'][2030], 'pct')} as maturities are refinanced at higher rates.</p>
{d.fig('nee_leverage', 'Figure 4. Debt and debt / EBITDA, base case. EBITDA is FPL (operating income plus D&amp;A, scaled to net income) plus NEER adjusted EBITDA.')}""")

    # ------------------------------------------------------------ 6 valuation
    d.add(f"""<div class='sec'></div><h2>6. Valuation</h2>
<p>Three primary methods are weighted into one fair value; two more serve as cross checks. All values are at 31 December 2026 against the
18 December 2026 close of {n(P, 'usd')}.</p>
{valuation_table(d, o, I)}
<h3>Cost of equity</h3>{coe_table(d, I, o)}
<p>The company premium of {n(I['coe_premium'], 'pct2')} reflects NEER's development and power price exposure and the larger funding need; Duke, a fully
regulated peer, carries none. Dividends grow {n(I['dps_g_2728'], 'pct0')} a year in 2027 and 2028 (policy) and {n(I['dps_g_2930'], 'pct0')} after;
the dividend model then grows them at {n(I['g2'], 'pct0')} for 2031 to 2035 and {n(I['g_term'], 'pct')} thereafter.</p>
<h3>Sum of the parts on 2027E earnings</h3>
{d.table(['Segment', '2027E net income ($m)', 'P/E', 'Per share'], [
    ['FPL', n(fpl27, 'm'), n(I['fpl_pe'], 'x1'), n(o['sotp_fpl'], 'usd')],
    ['NEER', n(neer27, 'm'), n(I['neer_pe'], 'x1'), n(o['sotp_neer'], 'usd')],
    ['Corporate', n(o['corp'][2027], 'm'), n(I['pe_mult'], 'x1'), n(o['sotp_corp'], 'usd')],
    ['Total', '', '', n(o['sotp'], 'usd')]], tot=[3])}
<h3>Sensitivity: dividend model value per share</h3>{ddm_grid(d, C.NEE, o, I)}
<h3>Sensitivity: P/E value per share</h3>{pe_grid(d, R, I)}
<p>Market multiples at today's price: {n(m['pe_2027'], 'x1')} 2027E EPS, {n(m['ev_ebitda_2027'], 'x1')} 2027E EV/EBITDA,
{n(m['p_book'], 'x1')} 2026E book value and a {n(m['div_yield'], 'pct')} dividend yield.</p>""")

    # ------------------------------------------------------------ 7 scenarios
    d.add(f"""<div class='sec'></div><h2>7. Bull, base and bear</h2>
<p>The scenarios move the assumptions that matter most: NEER delivery, FPL's earned ROE and capital plan, cash conversion, funding costs, the cost of
equity and the exit multiples. The deal is handled separately (section 8).</p>
{scenario_table(d, R, Iall, [('NEER delivery vs management forecast', 'neer_real', 'pct0'), ('FPL earned ROE', 'fpl_roe', 'pct'),
    ('FPL capex vs plan', 'fpl_capex_real', 'pct0'), ('Cash conversion', 'cfo_conv', 'pct0'), ('Change in cost of new debt', 'rate_shock', 'pct2'),
    ('Company premium in cost of equity', 'coe_premium', 'pct2'), ('Group P/E on 2027E', 'pe_mult', 'x1'), ('NEER P/E', 'neer_pe', 'x1'),
    ('Terminal growth', 'g_term', 'pct')])}
{d.table(['Outcome', 'Bear', 'Base', 'Bull'], [
    ['EPS 2027E'] + [n(R[s]['eps'][2027], 'usd') for s in SCEN], ['EPS 2030E'] + [n(R[s]['eps'][2030], 'usd') for s in SCEN],
    ['EPS growth 2025 to 2030'] + [n(M['NEE'][s]['eps_cagr_25_30'], 'pct') for s in SCEN],
    ['Debt / EBITDA 2030E'] + [n(R[s]['debt_to_ebitda'][2030], 'xx') for s in SCEN],
    ['Dividend model'] + [n(R[s]['ddm'], 'usd') for s in SCEN], ['P/E value'] + [n(R[s]['pe_value'], 'usd') for s in SCEN],
    ['Sum of the parts'] + [n(R[s]['sotp'], 'usd') for s in SCEN], ['Fair value'] + [n(R[s]['fair_value'], 'usd') for s in SCEN],
    ['vs price'] + [n(R[s]['upside'], 'spct') for s in SCEN]], tot=[7])}
<p><b>Bear.</b> NEER delivers {n(Iall['neer_real']['bear'], 'pct0')} of its plan, debt costs {n(Iall['rate_shock']['bear'], 'pct2')} more and the market pays
{n(Iall['pe_mult']['bear'], 'x1')}. EPS grows only {n(M['NEE']['bear']['eps_cagr_25_30'], 'pct')} a year and leverage reaches
{n(R['bear']['debt_to_ebitda'][2030], 'xx')}. <b>Bull.</b> NEER delivers its plan, FPL earns {n(Iall['fpl_roe']['bull'], 'pct')} and the multiple holds at
{n(Iall['pe_mult']['bull'], 'x1')}: fair value {n(M['NEE']['bull']['fair_value'], 'usd')}, still only {n(M['NEE']['bull']['upside'], 'pct')} above today's price.
The range is lopsided: {n(M['NEE']['base']['up_down_ratio'], 'x')} of upside to the bull case for every dollar of downside to the bear case.</p>""")

    # ------------------------------------------------------------ 8 dominion
    regs = {(r['company'], r['item']): r['value'] for r in CC['reg']}
    d.add(f"""<div class='sec'></div><h2>8. The Dominion combination (pending)</h2>
<p>NEE agreed on {d.s('18 May 2026', 'merger announcement')} to combine with Dominion Energy. Each Dominion share would receive
{n(I['exch_ratio'], 'x')} NEE shares, plus {n(I['cash_consid'], 'm')} million of cash in total; NEE holders would own
{n(dv['nee_ownership'], 'pct')} of the combined company. The deal includes {n(I['bill_credits'], 'm')} million of customer bill credits. It has not closed,
and every figure in this section is pro forma: the standalone fair value in sections 1 to 7 excludes it.</p>
{d.table(['Approval', 'Status at 19 Dec 2026'], [[k[1], d.st(v, 'regulatory.csv')] for k, v in regs.items() if k[0] == 'NEE' and 'Dominion' not in k[1] and k[1] in (
    'Virginia SCC decision due', 'South Carolina decision expected', 'North Carolina hearings', 'HSR waiting period', 'Expected close',
    'South Carolina proposed settlement', 'Still pending')], num_from=9)}
{d.fig('nee_dominion', 'Figure 5. NEE EPS standalone and pro forma if the combination closes at the end of 2027 (base case).')}
{d.table(['If the deal closes (base case)', '2028E', '2029E', '2030E'], [
    ['Standalone EPS'] + [n(dv['sa_eps'][y], 'usd') for y in (2028, 2029, 2030)],
    ['Pro forma EPS'] + [n(dv['pf_eps'][y], 'usd') for y in (2028, 2029, 2030)],
    ['Accretion'] + [n(dv['accretion'][y], 'spct') for y in (2028, 2029, 2030)],
    ['Standalone debt / EBITDA'] + [n(dv['sa_debt_to_ebitda'][y], 'xx') for y in (2028, 2029, 2030)],
    ['Pro forma debt / EBITDA'] + [n(dv['pf_debt_to_ebitda'][y], 'xx') for y in (2028, 2029, 2030)]])}
<p>The deal is accretive because Dominion's shares are issued at a lower P/E than NEE's. That does not by itself create value: valuing both sides on
2028E run rate earnings (NEE at {n(I['pe_mult'], 'x1')}, Dominion at {n(I['d_pe'], 'x1')}) after {n(I['txn_costs'], 'm')} million of
deal costs and the bill credits, the deal is worth {n(dv['deal_value_effect'], 'susd')} a NEE share if it closes. If it fails NEE could owe a termination fee
(base expectation {n(I['fee_nee'] * I['fee_q'], 'm')} million). Weighted by an {n(I['p_close'], 'pct0')} chance of closing, the effect is
{n(dv['prob_weighted_effect'], 'susd')} a share. The combination matters more for risk than for value: it lifts the regulated share of earnings to
{n(dv['reg_share_pf'], 'pct0')}, and all three rating agencies have said it would improve NEE's downgrade thresholds, while pro forma debt to EBITDA is higher
in the model ({n(dv['pf_debt_to_ebitda'][2030], 'xx')} in 2030).</p>""")

    # ------------------------------------------------------------ 9 peers & risks
    d.add(f"""<h2>9. Peers</h2>
<p>No paid consensus is used. Peers are valued on their own guidance (2026 and, where published, 2027), so the multiples show what the market pays per
dollar of guided earnings. Four to six companies per median: a guide, not a precise anchor.</p>
{peers_table(d)}
<h2>10. Risks</h2><ul>
<li><b>NEER execution and policy.</b> Tax credit rules, tariffs, interconnection queues and supply chains decide how much of the backlog earns its return.
Each {n(0.05, 'pct0')} shortfall in NEER delivery lowers 2030 EPS by about
{n(1 - C.run_with(C.NEE, 'base', neer_real=I['neer_real'] - 0.05)['eps'][2030] / o['eps'][2030], 'pct')}.</li>
<li><b>Funding costs.</b> A one point rise in the cost of new and refinanced debt lowers 2030 EPS by {n(abs([s for s in CC['shocks'] if s['key'] == 'rate_100'][0]['nee']), 'pct')}.</li>
<li><b>Florida regulation after 2029</b> and storm costs, recoverable but a drag on cash flow when they occur.</li>
<li><b>The deal.</b> Conditions from Virginia, South Carolina and North Carolina could add costs; a failed deal costs a termination fee.</li>
<li><b>Valuation.</b> One turn lower on the exit multiples lowers fair value by {n(abs([s for s in CC['shocks'] if s['key'] == 'pe_minus1'][0]['nee']), 'pct')}.</li></ul>""")

    # ------------------------------------------------------------ appendix
    d.add(f"""<div class='sec'></div><h2>Appendix A. Every input, with its label</h2>
<p class='small'>From nextera/data/inputs.csv; the Excel model (nextera_model.xlsx) holds the same values on its Inputs sheet with a source for each row.</p>
{assumptions_table(d, C.NEE)}
<div class='sec'></div><h2>Appendix B. Method notes</h2><ul>
<li>FPL rate base proxy: net utility plant; equity share of plant and earned ROE calibrated to FPL's 2025 reported figures.</li>
<li>EBITDA for leverage: FPL operating income plus D&amp;A, scaled to net income, plus NEER adjusted EBITDA from the merger proxy. Not a rating agency figure.</li>
<li>Dividend model: explicit dividends 2027 to 2030, a second stage for 2031 to 2035, then terminal growth; valued at 31 Dec 2026.</li>
<li>Equity units convert at a share count set by the price at settlement; the model uses today's price.</li>
<li>Every number in this report is generated from the model and checked: the workbook equals the Python engine in all three scenarios, and checks.py fails if any figure in the text is not traced to the model or to a listed source.</li></ul>
<h2>Sources</h2>{refs(d, REFS)}""")
    return d.write("NextEra-Energy-research-report")


if __name__ == "__main__":
    print(build())
