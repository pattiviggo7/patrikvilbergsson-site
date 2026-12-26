"""Duke Energy report (PDF), every figure from the approved engine.

    python3 reports/build_duke.py
"""
from lib import Doc
from common import (C, SCEN, YEARS, DISCLAIMER, assumptions_table, coe_table, ddm_grid, forecast_table, history,
                    pe_grid, peers_table, refs, scenario_table, valuation_table)

REFS = [
    "Damodaran, A. (2026a). Betas by sector (US) [Data set]. NYU Stern School of Business. https://pages.stern.nyu.edu/~adamodar/New_Home_Page/datafile/Betas.html",
    "Damodaran, A. (2026b). Implied equity risk premium, December 1, 2026 [Data set]. NYU Stern School of Business. https://pages.stern.nyu.edu/~adamodar/New_Home_Page/home.htm",
    "Duke Energy Corporation. (2026a). Annual report on Form 10-K for the fiscal year ended December 31, 2025 (accession 0001326160-26-000014). U.S. Securities and Exchange Commission. https://www.sec.gov/",
    "Duke Energy Corporation. (2026b). Quarterly report on Form 10-Q for the quarter ended September 30, 2026 (accession 0001326160-26-000051). U.S. Securities and Exchange Commission. https://www.sec.gov/",
    "Duke Energy Corporation. (2026c). Duke Energy reports third quarter 2026 financial results (Form 8-K, Exhibit 99.1, accession 0001326160-26-000048). U.S. Securities and Exchange Commission. https://www.sec.gov/",
    "Duke Energy Corporation. (2026d). Fourth quarter 2025 financial results (Form 8-K, Exhibit 99.1, accession 0001326160-26-000007). U.S. Securities and Exchange Commission. https://www.sec.gov/",
    "Duke Energy Corporation. (2026e). Current report on Form 8-K: North Carolina Utilities Commission orders (accession 0001104659-26-128747). U.S. Securities and Exchange Commission. https://www.sec.gov/Archives/edgar/data/1326160/000110465926128747/tm2629986d1_8k.htm",
    "Duke Energy Corporation. (2026f). Current report on Form 8-K: Senior notes offering (accession 0001104659-26-130154). U.S. Securities and Exchange Commission. https://www.sec.gov/",
    "Duke Energy Corporation. (2026g). Current report on Form 8-K: Duke Energy Indiana rate filing (accession 0001104659-26-132820). U.S. Securities and Exchange Commission. https://www.sec.gov/",
    "Peer earnings releases (Form 8-K, Exhibit 99.1), Q3 2026: American Electric Power (0000004904-26-000069), Constellation Energy (0001868275-26-000116), Dominion Energy (0001193125-26-439883), Entergy (0000065984-26-000322), Eversource Energy (0001104659-26-122703), NextEra Energy (0000753308-26-000077), Southern Company (0000092122-26-000071), Xcel Energy (0000072903-26-000178).",
    "StockAnalysis. (2026). Historical stock prices, close of December 18, 2026. https://stockanalysis.com/",
    "U.S. Department of the Treasury. (2026). Daily Treasury par yield curve rates, December 18, 2026 [Data set]. https://home.treasury.gov/",
]


def build():
    CC = C.build()
    R, M = CC["R_d"], CC["M"]
    o, m = R["base"], M["DUK"]["base"]
    I = C.inputs(C.DUK)
    Iall = C.DUK.load_inputs()
    S = C.DUK.load_series()
    d = Doc("Duke Energy (DUK): equity research report")
    n = d.n
    P = I["price"]
    sh = {s["key"]: s for s in CC["shocks"]}

    d.add(f"""<div class='cover'><div class='eye'>Equity research · Utilities · NYSE: DUK · data to 19 Dec 2026</div>
<h1>Duke Energy: steady rate base growth, priced close to what it is worth</h1>
<p class='lede'>Duke is a fully regulated utility with a large capital plan and settled rates in its biggest state. At {n(P, 'usd', 'close 18 Dec 2026')}
the shares trade near the base case fair value of {n(m['fair_value'], 'usd')}, inside a range of {n(m['fv_low'], 'usd0')} to {n(m['fv_high'], 'usd0')}.
The return comes mainly from the dividend and mid single digit growth; the main risk is the allowed return, not funding.</p>
<div class='stats'>
<div class='stat'><b>{n(m['fv_low'], 'usd0')} to {n(m['fv_high'], 'usd0')}</b><span>Estimated fair value range (base {n(m['fair_value'], 'usd')})</span></div>
<div class='stat'><b>{n(m['upside'], 'spct')}</b><span>Base fair value vs {n(P, 'usd')} price</span></div>
<div class='stat'><b>{n(m['eps_cagr_25_30'], 'pct')}</b><span>EPS growth a year, 2025 to 2030 (base)</span></div></div>
{d.table(['Scenario', 'Fair value', 'vs price', 'EPS 2027E', 'EPS growth 2025 to 2030'],
         [[s.title(), n(M['DUK'][s]['fair_value'], 'usd'), n(M['DUK'][s]['upside'], 'spct'), n(R[s]['eps'][2027], 'usd'),
           n(M['DUK'][s]['eps_cagr_25_30'], 'pct')] for s in SCEN])}
<p class='small'>Neutral format: an estimated fair value range, no rating and no price target. Labels used throughout: Reported,
Reported (non-GAAP), Guidance, Market, Management forecast, Assumption. {DISCLAIMER}</p></div>""")

    d.add(f"""<h2>1. Investment summary</h2>
<div class='find'><div class='k'>1</div><div><b>Fairly priced on every primary method.</b> The dividend model gives {n(o['ddm'], 'usd')}, the P/E method
{n(o['pe_value'], 'usd')} at {n(I['pe_mult'], 'x1')} 2027E EPS and the sum of the parts {n(o['sotp'], 'usd')}; the weighted fair value is
{n(abs(m['upside']), 'pct')} below the price. The return implied by today's price in the dividend model is {n(o['implied_coe'], 'pct')} against a
{n(o['coe'], 'pct')} cost of equity.</div></div>
<div class='find'><div class='k'>2</div><div><b>Growth comes from the rate base.</b> The {d.s('$103', 'Q4 2025 release')} billion capital plan grows utility net plant
{n(m['ratebase_cagr_25_30'], 'pct')} a year. EPS grows {n(m['eps_cagr_25_30'], 'pct')} a year to {n(o['eps'][2030], 'usd')}, inside management's
{d.s('5% to 7%', 'Q4 2025 release')} range, held back by Brookfield's growing share of Duke Energy Florida and higher parent interest.</div></div>
<div class='find'><div class='k'>3</div><div><b>Funding is manageable.</b> Capex is {n(m['capex_to_cfo'], 'xx')} operating cash flow over 2026 to 2030. Brookfield's
{n(I['brookfield_total'], 'm')} million for {n(I['nci_final'], 'pct')} of Florida Progress, equity forwards and equity units cover most of the equity need, and debt to EBITDA
eases from {n(o['debt_to_ebitda'][2026], 'xx')} to {n(o['debt_to_ebitda'][2030], 'xx')}.</div></div>
<div class='find'><div class='k'>4</div><div><b>The swing factor is the allowed return.</b> Half a point less ROE across the utilities lowers 2030 EPS by
{n(abs(sh['roe_50']['duk']), 'pct')}; a one point rise in debt costs lowers it by only {n(abs(sh['rate_100_common']['duk']), 'pct')}. North Carolina, the largest
state, approved {d.s('9.8%', 'DUK 8-K 17 Nov 2026')} on {d.s('53%', 'DUK 8-K 17 Nov 2026')} equity on {d.s('16 Nov 2026', 'DUK 8-K 17 Nov 2026')}.</div></div>
<div class='box'><h3>What would change the view</h3><ul>
<li>Earned ROE of {n(Iall['util_roe']['bull'], 'pct')} and a {n(Iall['pe_mult']['bull'], 'x1')} multiple: the bull case gives {n(M['DUK']['bull']['fair_value'], 'usd')}.</li>
<li>Earned ROE of {n(Iall['util_roe']['bear'], 'pct')}, costlier debt and a {n(Iall['pe_mult']['bear'], 'x1')} multiple: the bear case gives {n(M['DUK']['bear']['fair_value'], 'usd')}.</li>
<li>Upside to the bull case is {n(m['up_down_ratio'], 'x')} times the downside to the bear case.</li></ul></div>
{d.fig('duk_football', 'Figure 1. Value per share by method, base case. Primary methods weighted 30% DDM, 40% P/E, 30% sum of the parts.')}""")

    regs = [r for r in CC["reg"] if r["company"] == "DUK"]
    d.add(f"""<div class='sec'></div><h2>2. The business</h2>
<p>Duke owns six regulated utilities: Duke Energy Carolinas, Duke Energy Progress, Duke Energy Florida, Duke Energy Indiana, Duke Energy Ohio (with
Kentucky) and Piedmont Natural Gas. Electric Utilities and Infrastructure earned {n(I['eui_ni_2025'], 'm', 'DUK 10-K 2025')} million of segment income in 2025
and Gas Utilities and Infrastructure {n(I['gas_ni_2025'], 'm', 'DUK 10-K 2025')} million; the parent and other costs were {n(I['other_2025'], 'm', 'DUK 10-K 2025')} million.
Piedmont sold its Tennessee business on {d.s('31 March 2026', 'DUK 10-Q Q3 2026')} for about {d.s('$2.5', 'DUK 10-Q Q3 2026')} billion.</p>
<p>The utilities had net plant of {n(I['util_ppe_2025'], 'bn')} at the end of 2025 and earned {n(o['roe_2025'], 'pct')} on average common equity. Earnings
follow rate base, the equity share the regulators allow and the return they allow. Brookfield is investing {n(I['brookfield_total'], 'm')} million for
{n(I['nci_final'], 'pct')} of Florida Progress (the parent of Duke Energy Florida) in stages through 2028, so a growing slice of Florida earnings
goes to a minority holder.</p>
{d.fig('duk_mix', 'Figure 2. Net income by segment, base case. Electric shown after Brookfield&#39;s share of Florida.')}
<h3>Regulation: many states, mostly settled</h3>
{d.table(['Jurisdiction', 'Item', 'Value', 'Date'], [[r['jurisdiction'], r['item'], d.st(r['value'], 'regulatory.csv'), r['date']] for r in regs if r['jurisdiction'] not in ('Model', 'Credit')], num_from=9)}
<p>The North Carolina orders set rates for Carolinas and Progress from {d.s('1 January 2027', 'DUK 8-K 17 Nov 2026')} with two year multi year rate plans and an
agreement to evaluate staying out of a new base rate case until at least {d.s('1 November 2028', 'DUK 8-K 17 Nov 2026')}. Indiana filed a new plan on
{d.s('30 November 2026', 'DUK 8-K 30 Nov 2026')}. The model's base earned ROE of {n(I['util_roe'], 'pct')} is close to the 2025 earned
{n(o['roe_2025'], 'pct')} and a little above the North Carolina allowed return; riders, Florida's higher {d.s('10.3%', 'DUK 10-K 2025')} and growth in
equity between cases explain the gap. Duke is rated {d.s('Baa2', 'DUK 10-K 2025')} by Moody's and {d.s('BBB+', 'DUK 10-K 2025')} by S&amp;P.</p>""")

    d.add(f"""<h2>3. Financial history</h2>
<p>Adjusted EPS grew {n(CC['hist']['DUK']['adj_eps_cagr_21_25'], 'pct')} a year from 2021 to 2025 and dividends {n(CC['hist']['DUK']['dps_cagr_21_25'], 'pct')}
a year. Capex ran at {n(CC['hist']['DUK']['capex_to_cfo_21_25'], 'xx')} operating cash flow and debt grew {n(CC['hist']['DUK']['debt_cagr_21_25'], 'pct')} a year.
GAAP EPS in 2021 and 2022 includes the commercial renewables business later sold.</p>
{history(d, 'DUK')}""")

    d.add(f"""<div class='sec'></div><h2>4. Forecast, 2026 to 2030</h2>
<p>Duke does not publish a year by year forecast, so the path is rebuilt from the rate base. The {d.s('$103', 'Q4 2025 release')} billion 2026 to 2030
capital plan is guidance; its yearly profile is an assumption. Utility net plant rolls forward with {n(I['util_capex_share'], 'pct0')} of capex less depreciation at
{n(I['util_dep_rate'], 'pct')} of opening plant; equity is {n(I['util_eq_share'], 'pct')} of plant and earns the base ROE from 2027 (2026 is guidance,
{n(I['eps_2026'], 'usd')} EPS). Parent costs grow with the interest on new parent debt.</p>
{forecast_table(d, o, 'DUK', [('Utility net income ($m)', 'util_ni', 'm', I['util_ni_2025']), ('Brookfield share of Florida ($m)', 'nci', 'm', None),
    ('Parent and other ($m)', 'other', 'm', I['other_2025']), ('Net income ($m)', 'ni', 'm', o['ni_2025']), ('Average diluted shares (m)', 'avg_dil', 'd1', I['dil_2025']),
    ('EPS ($)', 'eps', 'x', I['eps_2025']), ('Dividend per share ($)', 'dps', 'x', None), ('Payout ratio', 'payout', 'pct0', None),
    ('Operating cash flow ($m)', 'cfo', 'm', None), ('Capital expenditure ($m)', 'capex', 'm', I['nee_capex_2025']),
    ('Net new debt ($m)', 'net_new_debt', 'm', None), ('Debt ($m)', 'debt', 'm', o['debt'][2025]), ('Debt / EBITDA', 'debt_to_ebitda', 'x', None),
    ('Cash flow / debt', 'cfo_to_debt', 'pct', None)])}
{d.fig('duk_eps', 'Figure 3. EPS by scenario. 2025 reported (non-GAAP); 2026 guidance; 2027 to 2030 estimates.')}""")

    div5 = sum(o['div_paid'][y] for y in YEARS)
    d.add(f"""<h2>5. Funding and the balance sheet</h2>
<p>Operating cash flow covers about {n(sum(o['cfo'][y] for y in YEARS) / m['capex_26_30'], 'pct0')} of capex. The rest comes from Brookfield's investment
(scheduled payments of {n(sum(S['brookfield_cash'][y] for y in YEARS), 'm')} million from 2026), the Tennessee sale, {n(I['fwd_shares'], 'd1')} million
shares under equity forwards, {n(I['u_notional'], 'm')} million of equity units settling in 2029, {n(I['other_eq'], 'm')} million a year of other equity, and debt.</p>
{d.table(['2026 to 2030, base case', 'Amount ($m)'], [['Capital expenditure', n(m['capex_26_30'], 'm')], ['Dividends', n(div5, 'm')],
    ['Operating cash flow', n(sum(o['cfo'][y] for y in YEARS), 'm')], ['Brookfield and asset sales', n(sum(o['recycling'][y] for y in YEARS), 'm')],
    ['New equity (forwards, units, other)', n(m['equity_26_30'], 'm')], ['Net new debt', n(m['net_new_debt_26_30'], 'm')]])}
<p>Debt rises to {n(o['debt'][2030], 'bn0')} by 2030, but EBITDA grows faster, so debt to EBITDA eases to {n(o['debt_to_ebitda'][2030], 'xx')} and cash flow to debt
improves to {n(o['cfo_to_debt'][2030], 'pct')}. The parent issued ten year notes at {d.s('6.05%', 'DUK 8-K 19 Nov 2026')} in November 2026, above the
{n(I['new_debt_rate'], 'pct')} blended rate the model uses for new group debt (most debt is issued at the utilities at lower rates); the bear case rate shock
(section 8) covers that gap.</p>
{d.fig('duk_leverage', 'Figure 4. Debt and debt / EBITDA, base case. EBITDA scaled from utility net income on the 2025 ratio.')}""")

    roes = [0.090, 0.095, 0.100, 0.105, 0.110]
    reals = [0.90, 0.95, 1.00, 1.05]
    grid = [[n(r, 'pct')] + [n(C.run_with(C.DUK, 'base', util_roe=r, capex_real=c)['eps'][2030], 'usd') for c in reals] for r in roes]
    pay = [[str(y)] + [n(o['dps'][y], 'usd'), n(o['eps'][y], 'usd'), n(o['payout'][y], 'pct0')] for y in YEARS]
    d.add(f"""<div class='sec'></div><h2>6. What drives 2030 earnings</h2>
<p>Two levers explain most of Duke's earnings path: the return the utilities earn and how much of the capital plan is built. The grid shows 2030E EPS for each
pair, with everything else at the base case. Each half point of ROE moves 2030 EPS by about {n(abs(sh['roe_50']['duk']), 'pct')}; each {n(0.05, 'pct0')} of the plan
moves it by about {n(abs(sh['capex_90']['duk']) / 2, 'pct')}. For reference, the North Carolina allowed ROE is {d.s('9.8%', 'DUK 8-K 17 Nov 2026')} and the
2025 earned ROE on the same basis was {n(o['roe_2025'], 'pct')}.</p>
{d.table(['Earned ROE \\ capex vs plan'] + [n(c, 'pct0') for c in reals], grid)}
<h3>Dividend and payout</h3>
<p>The base case keeps dividend growth at {n(I['dps_g'], 'pct0')} a year, below EPS growth, so the payout ratio falls from {n(o['payout'][2026], 'pct0')} toward
{n(o['payout'][2030], 'pct0')} by 2030. That leaves more earnings in the business to fund the plan and gives room for faster dividend growth after 2030, which the
second stage of the dividend model assumes ({n(I['g2'], 'pct0')} a year for 2031 to 2035).</p>
{d.table(['Year', 'Dividend per share', 'EPS', 'Payout'], pay)}
<h3>Equity units and forwards</h3>
<p>The August 2026 equity units ({n(I['u_notional'], 'm')} million) settle on 1 August 2029 into between {n(I['u_min'], 'x')} and {n(I['u_max'], 'x')} shares per
{d.s('$50', 'DUK 10-Q Q3 2026')} unit, depending on the price then (reference price {n(I['u_ref'], 'usd')}, threshold {n(I['u_cap'], 'usd')}). At today's price that is
{n(o['u_sh'], 'd1')} million shares. The forwards add {n(I['fwd_shares'], 'd1')} million shares for about {n(I['fwd_cash'], 'm')} million by the end of 2027.
Together with other issuance, the share count grows {n(m['share_growth_25_30'], 'pct')} from 2025 to 2030.</p>""")

    d.add(f"""<div class='sec'></div><h2>7. Valuation</h2>
<p>Same framework as the NextEra report: three primary methods weighted into one fair value, two cross checks, values at 31 December 2026 against the
18 December 2026 close of {n(P, 'usd')}.</p>
{valuation_table(d, o, I)}
<h3>Cost of equity</h3>{coe_table(d, I, o)}
<p>No company premium: Duke's earnings are all rate regulated. Dividends grow {n(I['dps_g'], 'pct0')} a year to 2030 (Duke's recent pace), then
{n(I['g2'], 'pct0')} for 2031 to 2035 as the payout ratio falls, and {n(I['g_term'], 'pct')} thereafter.</p>
<h3>Sum of the parts on 2027E earnings</h3>
{d.table(['Segment', '2027E net income ($m)', 'P/E', 'Per share'], [
    ['Electric utilities (after Brookfield)', n(o['eui_ni'][2027], 'm'), n(I['eui_pe'], 'x1'), n(o['sotp_eui'], 'usd')],
    ['Gas utilities', n(o['gas_ni'][2027], 'm'), n(I['gas_pe'], 'x1'), n(o['sotp_gas'], 'usd')],
    ['Parent and other', n(o['other'][2027], 'm'), n(I['pe_mult'], 'x1'), n(o['sotp_other'], 'usd')],
    ['Total', '', '', n(o['sotp'], 'usd')]], tot=[3])}
<p>A market check on the electric multiple: Brookfield's price for its Florida stake values Duke Energy Florida at {n(o['brookfield_def_value'], 'm')} million,
{n(o['brookfield_def_pe_2025'], 'x1')} its 2025 net income.</p>
<h3>Sensitivity: dividend model value per share</h3>{ddm_grid(d, C.DUK, o, I)}
<h3>Sensitivity: P/E value per share</h3>{pe_grid(d, R, I)}
<p>Market multiples at today's price: {n(m['pe_2027'], 'x1')} 2027E EPS, {n(m['ev_ebitda_2027'], 'x1')} 2027E EV/EBITDA, {n(m['p_book'], 'x1')} 2026E book value
and a {n(m['div_yield'], 'pct')} dividend yield.</p>""")

    d.add(f"""<div class='sec'></div><h2>8. Bull, base and bear</h2>
{scenario_table(d, R, Iall, [('Earned utility ROE 2027 to 2030', 'util_roe', 'pct'), ('Capex delivered vs plan', 'capex_real', 'pct0'),
    ('Cash conversion', 'cfo_conv', 'pct0'), ('Change in cost of new debt', 'rate_shock', 'pct2'), ('Dividend growth', 'dps_g', 'pct'),
    ('Company premium in cost of equity', 'coe_premium', 'pct2'), ('P/E on 2027E', 'pe_mult', 'x1'), ('Terminal growth', 'g_term', 'pct')])}
{d.table(['Outcome', 'Bear', 'Base', 'Bull'], [
    ['EPS 2027E'] + [n(R[s]['eps'][2027], 'usd') for s in SCEN], ['EPS 2030E'] + [n(R[s]['eps'][2030], 'usd') for s in SCEN],
    ['EPS growth 2025 to 2030'] + [n(M['DUK'][s]['eps_cagr_25_30'], 'pct') for s in SCEN],
    ['Debt / EBITDA 2030E'] + [n(R[s]['debt_to_ebitda'][2030], 'xx') for s in SCEN],
    ['Dividend model'] + [n(R[s]['ddm'], 'usd') for s in SCEN], ['P/E value'] + [n(R[s]['pe_value'], 'usd') for s in SCEN],
    ['Sum of the parts'] + [n(R[s]['sotp'], 'usd') for s in SCEN], ['Fair value'] + [n(R[s]['fair_value'], 'usd') for s in SCEN],
    ['vs price'] + [n(R[s]['upside'], 'spct') for s in SCEN]], tot=[7])}
<p><b>Bear.</b> Regulators squeeze returns to {n(Iall['util_roe']['bear'], 'pct')}, debt costs {n(Iall['rate_shock']['bear'], 'pct2')} more and the market pays
{n(Iall['pe_mult']['bear'], 'x1')}: EPS grows {n(M['DUK']['bear']['eps_cagr_25_30'], 'pct')} a year and fair value is {n(M['DUK']['bear']['fair_value'], 'usd')}.
<b>Bull.</b> Data centre load lets Duke earn {n(Iall['util_roe']['bull'], 'pct')} on a full capital plan and the market pays {n(Iall['pe_mult']['bull'], 'x1')}:
fair value {n(M['DUK']['bull']['fair_value'], 'usd')}. The range is roughly symmetric around today's price.</p>
<h2>9. Peers</h2>
<p>Peers valued on their own guidance; no paid consensus is used. Four to six companies per median: a guide, not a precise anchor.</p>
{peers_table(d)}""")

    d.add(f"""<div class='sec'></div><h2>10. What to watch, 2027 to 2029</h2>
<p>Dated events from filings that will confirm or challenge the base case.</p>
{d.table(['When', 'Event', 'Why it matters', 'Source'], [
    [d.s('1 Jan 2027', 'DUK 8-K 17 Nov 2026'), 'New North Carolina rates for Carolinas and Progress', 'Locks in the largest state at the approved ROE', 'NCUC orders, 8-K 17 Nov 2026'],
    [d.s('1 Jan 2027', 'DUK 10-Q Q3 2026'), 'Targeted combination of Carolinas and Progress', 'Cost savings; one utility for planning', '10-Q Q3 2026'],
    ['2027', 'Equity forwards settle', f"{n(I['fwd_shares'], 'd1')} million shares, about {n(I['fwd_cash'], 'm')} million", '10-Q Q3 2026'],
    ['2027 to 2028', 'Remaining Brookfield payments for Florida Progress', 'Equity like funding without new Duke shares', '10-Q Q3 2026'],
    [d.s('Oct 2027', 'DUK 8-K 30 Nov 2026'), 'Indiana step 1 rates (requested)', f"Request: {d.s('10.2%', 'DUK 8-K 30 Nov 2026')} ROE on {d.s('54%', 'DUK 8-K 30 Nov 2026')} equity", '8-K 30 Nov 2026'],
    [d.s('1 Nov 2028', 'DUK 8-K 17 Nov 2026'), 'Earliest new North Carolina base rate case under the stay out being evaluated', 'Next reset of the largest state', 'NCUC orders'],
    [d.s('1 Aug 2029', 'DUK 10-Q Q3 2026'), 'Equity units settle', f"{n(o['u_sh'], 'd1')} million shares at today's price", '10-Q Q3 2026'],
    ['Each quarter', 'Earned ROE and capex against plan', 'The two levers in section 6', 'Earnings releases']], num_from=9)}
<h3>Signals that the bear case is arriving</h3><ul>
<li>Earned ROE in the utilities falling below {n(Iall['util_roe']['bear'], 'pct')} for a full year.</li>
<li>Capex running more than {n(0.05, 'pct0')} below plan, or a smaller plan at the next update.</li>
<li>New parent debt costing well above the {d.s('6.05%', 'DUK 8-K 19 Nov 2026')} paid in November 2026.</li></ul>
<h3>Signals that the bull case is arriving</h3><ul>
<li>Large load contracts under the new data centre tariffs lifting sales growth and the capital plan.</li>
<li>Earned ROE near {n(Iall['util_roe']['bull'], 'pct')} as multi year rate plans cut regulatory lag.</li></ul>""")

    d.add(f"""<h2>11. Risks</h2><ul>
<li><b>Allowed returns.</b> Six state commissions set Duke's returns; half a point less ROE lowers 2030 EPS by {n(abs(sh['roe_50']['duk']), 'pct')}.</li>
<li><b>Affordability.</b> Bills rise with a capital plan this size; fuel under recoveries after the winter of 2026 show how quickly that becomes political.</li>
<li><b>Capex delivery.</b> Growth needs the plan built: spending {n(0.10, 'pct0')} below plan lowers 2030 EPS by {n(abs(sh['capex_90']['duk']), 'pct')}.</li>
<li><b>Storms</b> in the Carolinas and Florida: recoverable, but they add debt before recovery.</li>
<li><b>Valuation.</b> One turn lower on the exit multiples lowers fair value by {n(abs(sh['pe_minus1']['duk']), 'pct')}.</li></ul>
<div class='sec'></div><h2>Appendix A. Every input, with its label</h2>
<p class='small'>From duke/data/inputs.csv; duke_model.xlsx holds the same values with a source for each row.</p>
{assumptions_table(d, C.DUK)}
<div class='sec'></div><h2>Appendix B. Method notes</h2><ul>
<li>Utility rate base proxy: combined net plant of the six utilities; equity share and earned ROE calibrated to their 2025 reported figures.</li>
<li>Brookfield's share of Duke Energy Florida earnings rises with its scheduled investments to {n(I['nci_final'], 'pct')}.</li>
<li>EBITDA for leverage: utility net income times the 2025 ratio of consolidated EBITDA to utility net income. Not a rating agency figure.</li>
<li>Every number in this report is generated from the model and checked against it; checks.py fails if any figure in the text is not traced.</li></ul>
<h2>Sources</h2>{refs(d, REFS)}""")
    return d.write("Duke-Energy-research-report")


if __name__ == "__main__":
    print(build())
