// Tests for the financial statement explainer. Run: npm test  (or node --test projects/explainer/)
//
// The expected figures below were read from each company's financial statements as the
// SEC renders them from the 10-K (the R pages of the filing, e.g.
// https://www.sec.gov/Archives/edgar/data/63908/000006390826000035/R7.htm), in $ millions,
// not from the XBRL company facts the engine reads. So these tests check the engine,
// its tag choices and the SEC's tagging against the statements a reader would see.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { load } = require('./fixtures');
const { buildReport, debtAt, makeReader } = require('../../api/_lib/metrics');
const { rulesNarrative, validate, tokensOf, cleanText, shortName } = require('../../api/_lib/narrative');
const { normaliseTicker, trimFacts } = require('../../api/_lib/edgar');
const limits = require('../../api/_lib/limits');

const FX = load();
const TODAY = '2026-12-10';
const reports = Object.fromEntries(Object.entries(FX).map(([t, f]) => [t, buildReport(f.companyfacts, f.submissions, { today: TODAY })]));
const M = t => Object.fromEntries(reports[t].sections.flatMap(s => s.metrics).map(m => [m.key, m]));
const mn = v => Math.round(v / 1e5) / 10; // dollars to $ millions, one decimal

// value from the statement ($M), what the engine must return ($M or ratio)
const STATEMENTS = {
  AAPL: { periodEnd: '2026-09-26', revenue: 478834, netIncome: 132175, cfo: 145097, capex: 9041, debt: 1997 + 9906 + 68208, liquid: 36305 + 20417, equity: 112093,
    grossMargin: 233602 / 478834, operatingMargin: 158063 / 478834 },
  MSFT: { periodEnd: '2026-06-30', revenue: 331839, netIncome: 133749, cfo: 182935, capex: 115948, debt: 9227 + 31067, liquid: 20935 + 55908, equity: 442387,
    grossMargin: 225465 / 331839, operatingMargin: 155237 / 331839 },
  NVDA: { periodEnd: '2026-01-25', revenue: 215938, netIncome: 120067, cfo: 102718, capex: 6042, debt: 999 + 7469, equity: 157293,
    grossMargin: 153463 / 215938, operatingMargin: 130387 / 215938, interestCoverage: 130387 / 259 },
  JPM: { periodEnd: '2025-12-31', revenue: 182447, netIncome: 57048, nii: 95443, efficiency: 95640 / 182447, provisionShare: 14212 / 182447,
    assets: 4424900, deposits: 2559320, loansToDeposits: 1467664 / 2559320, equityToAssets: 362438 / 4424900 },
  ES: { periodEnd: '2025-12-31', revenue: 13547.244, netIncome: 1692.372, cfo: 4113.572, capex: 4158.669, equity: 16197.271,
    debt: 1525.445 + 1392.948 + 26872.433, operatingMargin: 2988.589 / 13547.244, interestCoverage: 2988.589 / 1243.266 },
  O: { periodEnd: '2025-12-31', revenue: 5749.377, netIncome: 1058.590, cfo: 3994.754, equity: 39438.695 },
  MCD: { periodEnd: '2025-12-31', revenue: 26885, netIncome: 8563, cfo: 10551, capex: 3365, debt: 39973, liquid: 774, equity: -1791,
    operatingMargin: 12393 / 26885, interestCoverage: 12393 / 1582, ebitda: 12393 + 2199 },
  HUBS: { periodEnd: '2025-12-31', revenue: 3131.266, netIncome: 45.911, cfo: 760.717, capex: 53.165, liquid: 882.242 + 821.552, debt: 0, equity: 2066.244 },
  BA: { periodEnd: '2025-12-31', revenue: 89463, netIncome: 2235, equity: 5454, grossMargin: 4289 / 89463, liquid: 10921 + 18479 },
  WMT: { periodEnd: '2026-01-31', revenue: 713163, cfo: 41565, capex: 26642, debt: 6596 + 3542 + 34624, liquid: 10727, operatingMargin: 29825 / 713163 }
};

for (const [t, exp] of Object.entries(STATEMENTS)) {
  test(`${t}: figures match the 10-K statements`, () => {
    const r = reports[t], m = M(t);
    assert.equal(r.filing.periodEnd, exp.periodEnd);
    for (const k of ['revenue', 'netIncome', 'cfo', 'capex', 'debt', 'liquid', 'equity', 'nii', 'assets', 'deposits', 'ebitda']) {
      if (exp[k] === undefined) continue;
      assert.ok(m[k], `${k} missing`);
      assert.equal(mn(m[k].value), Math.round(exp[k] * 10) / 10, `${k}`);
    }
    for (const k of ['grossMargin', 'operatingMargin', 'interestCoverage', 'efficiency', 'provisionShare', 'loansToDeposits', 'equityToAssets']) {
      if (exp[k] === undefined) continue;
      assert.ok(Math.abs(m[k].value - exp[k]) < 1e-9, `${k}: ${m[k].value} vs ${exp[k]}`);
    }
  });
}

// Known, documented differences from the balance sheet, kept as tests so a change in
// either direction is noticed.
test('known gaps: custom-tagged debt lines are not counted', () => {
  // Eversource: rate reduction bonds (43.2 current + 280.9 long-term) use a custom tag.
  assert.equal(mn(M('ES').debt.value), 29790.8);
  // Realty Income: "Revolving credit facilities and commercial paper" is 2,023.4 on the
  // balance sheet; only the commercial paper (516.8) has a standard tag.
  assert.equal(mn(M('O').debt.value), 25031.9 + 1701.6 + 37.8 + 516.8);
  // Boeing: debt excludes finance leases (250), so it is 250 below the two balance sheet lines (54,098).
  assert.equal(mn(M('BA').debt.value), 53848);
});

test('dates and fiscal years: 52/53 week and January year ends', () => {
  assert.equal(reports.AAPL.filing.periodLabel, 'fiscal year ended 26 September 2026');
  assert.equal(reports.AAPL.filing.priorEnd, '2025-09-27');
  assert.equal(reports.NVDA.filing.periodLabel, 'fiscal year ended 25 January 2026');
  assert.equal(reports.WMT.filing.priorEnd, '2025-01-31');
  assert.match(reports.MCD.filing.url, /^https:\/\/www\.sec\.gov\/Archives\/edgar\/data\/63908\/000006390826000035\/mcd-20251231\.htm$/);
});

test('sector detection', () => {
  assert.deepEqual(Object.fromEntries(Object.entries(reports).map(([t, r]) => [t, r.company.sector])),
    { AAPL: 'general', MSFT: 'general', NVDA: 'general', JPM: 'bank', ES: 'utility', O: 'reit', MCD: 'general', HUBS: 'general', BA: 'general', WMT: 'general' });
});

test('banks: no cash flow or industrial debt ratios', () => {
  const keys = reports.JPM.sections.flatMap(s => s.metrics.map(m => m.key));
  for (const k of ['fcf', 'netDebtToEbitda', 'debtToEquity', 'grossMargin']) assert.ok(!keys.includes(k), k);
  assert.ok(reports.JPM.notes.some(n => /not meaningful/.test(n)));
});

test('negative equity: ROE and debt/equity are n/m with a reason (McDonald\'s)', () => {
  const m = M('MCD');
  assert.equal(m.roe.status, 'nm');
  assert.equal(m.debtToEquity.status, 'nm');
  assert.match(m.debtToEquity.why, /negative/);
  assert.equal(m.equity.display, '-$1.79 billion');
});

test('equity turning positive: prior ratios left blank (Boeing)', () => {
  const m = M('BA');
  assert.equal(m.roe.status, 'nm');
  assert.equal(m.debtToEquity.prior, null);
  assert.equal(m.fcfConversion.status, 'nm'); // free cash flow is negative
});

test('commercial paper inside long-term debt is not counted twice (McDonald\'s)', () => {
  const d = M('MCD').debt;
  assert.deepEqual(d.parts.map(p => p.tag), ['LongTermDebt']);
  assert.equal(mn(d.prior), 38424);
  assert.ok(reports.MCD.notes.some(n => /classifies its commercial paper/.test(n)));
});

test('separate commercial paper is added (Apple) and notes payable is short-term debt (Eversource)', () => {
  assert.deepEqual(M('AAPL').debt.parts.map(p => p.tag), ['LongTermDebt', 'CommercialPaper']);
  assert.deepEqual(M('ES').debt.parts.map(p => p.tag), ['LongTermDebtNoncurrent', 'LongTermDebtCurrent', 'NotesPayable']);
  assert.deepEqual(M('O').debt.parts.map(p => p.tag), ['NotesPayable', 'LoansPayable', 'SecuredDebt', 'CommercialPaper']);
});

test('continuity check: Nvidia\'s securities moved to a custom tag', () => {
  assert.equal(reports.NVDA.warnings.length, 1);
  assert.match(reports.NVDA.warnings[0], /Short-term investments/);
  assert.equal(reports.AAPL.warnings.length, 0);
});

test('net cash is shown as net cash, and its ratio is n/m with a reason', () => {
  const m = M('MSFT');
  assert.equal(m.netDebt.label, 'Net cash');
  assert.equal(m.netDebt.netCash, true);
  assert.equal(m.netDebtToEbitda.status, 'nm');
  assert.equal(M('HUBS').debt.value, 0);
});

test('ratios that explode are suppressed (HubSpot profit near zero)', () => {
  assert.equal(M('HUBS').fcfConversion.status, 'nm');
  assert.match(M('HUBS').fcfConversion.why, /close to zero/);
});

test('REIT capex is property improvements, with a note', () => {
  assert.equal(mn(M('O').capex.value), 131.8);
  assert.ok(reports.O.notes.some(n => /REIT/.test(n)));
});

test('stale filings are flagged', () => {
  const r = buildReport(FX.MCD.companyfacts, FX.MCD.submissions, { today: '2027-09-01' });
  assert.equal(r.warnings.length, 1);
  assert.match(r.warnings[0], /more than 18 months ago/);
});

test('foreign filers and companies without a 10-K get a clear message', () => {
  const sub = JSON.parse(JSON.stringify(FX.AAPL.submissions));
  sub.filings.recent.form = ['20-F'];
  assert.throws(() => buildReport(FX.AAPL.companyfacts, sub), e => e.code === 'foreign_filer');
  sub.filings.recent.form = ['8-K'];
  assert.throws(() => buildReport(FX.AAPL.companyfacts, sub), e => e.code === 'no_10k');
  const cf = { cik: 1, entityName: 'X', facts: { dei: {}, 'ifrs-full': {} } };
  assert.throws(() => buildReport(cf, FX.AAPL.submissions), e => e.code === 'no_usgaap');
});

test('a missing tag gives n/a, never a guess', () => {
  const cf = JSON.parse(JSON.stringify(FX.WMT.companyfacts));
  delete cf.facts['us-gaap'].NetCashProvidedByUsedInOperatingActivities;
  const r = buildReport(cf, FX.WMT.submissions, { today: TODAY });
  const m = Object.fromEntries(r.sections.flatMap(s => s.metrics).map(x => [x.key, x]));
  assert.equal(m.cfo.display, 'n/a');
  assert.equal(m.fcf.display, 'n/a');
  assert.equal(m.fcfMargin.value, null);
});

test('the latest filing wins over restated older ones', () => {
  // Add an older 10-K with a different revenue for the same period: it must be ignored.
  const cf = JSON.parse(JSON.stringify(FX.WMT.companyfacts));
  cf.facts['us-gaap'].Revenues.units.USD.push({ val: 1, start: '2025-02-01', end: '2026-01-31', accn: 'OLD', form: '10-K', filed: '2025-01-01' });
  const r = buildReport(cf, FX.WMT.submissions, { today: TODAY });
  assert.equal(r.sections[0].metrics[0].value, 713163000000);
});

test('debt families do not double count (synthetic)', () => {
  const facts = {
    LongTermDebtNoncurrent: [{ val: 100, start: null, end: '2025-12-31' }],
    DebtCurrent: [{ val: 20, start: null, end: '2025-12-31' }],
    CommercialPaper: [{ val: 5, start: null, end: '2025-12-31' }],
    UnsecuredDebt: [{ val: 120, start: null, end: '2025-12-31' }]
  };
  const d = debtAt(makeReader(facts, '2025-12-31'), 'cur');
  assert.equal(d.val, 120); // DebtCurrent already includes short-term borrowings; UnsecuredDebt overlaps
});

// ----- the narrative check -----
test('number check: the rule-based read passes for every company', () => {
  for (const [t, r] of Object.entries(reports)) {
    const n = rulesNarrative(r);
    const v = validate(n, r);
    assert.ok(v.ok, `${t}: ${v.problems.join('; ')}`);
  }
});

test('number check: invented or altered numbers are rejected', () => {
  const r = reports.AAPL;
  const good = rulesNarrative(r);
  const bad = (field, text) => validate({ ...good, [field]: text }, r);
  assert.ok(!bad('headline', 'Apple grew revenue 15% to $478.8 billion.').ok, 'rounded growth');
  assert.ok(!bad('headline', 'Apple grew revenue 15.1% to $479 billion.').ok, 'rounded revenue');
  assert.ok(!bad('profitability', 'Apple trades at 35 times earnings and its gross margin is 48.8%.').ok, 'outside number');
  assert.ok(!bad('balance_sheet', 'Apple has a market value of $4 trillion and debt of $80.1 billion.').ok, 'market value');
  assert.ok(bad('headline', 'Apple grew revenue 15.1% to $478.8 billion in the fiscal year ended 26 September 2026.').ok, 'exact figures and dates pass');
  assert.ok(!bad('headline', 'Apple is undervalued after growing revenue 15.1%.').ok, 'advice');
  assert.ok(!bad('headline', 'You should buy the stock: revenue grew 15.1%.').ok, 'advice');
});

test('number check: false alarms from the first live test pass', () => {
  const r = reports.AAPL;
  const good = rulesNarrative(r);
  const ok = (field, text) => validate({ ...good, [field]: text }, r).ok;
  assert.ok(ok('balance_sheet', 'Regulatory capital ratios such as CET1 and Tier 1 capital are not in these figures, and debt was $80.1 billion.'), 'CET1 and Tier 1 are names, not figures');
  assert.ok(ok('balance_sheet', 'Retailers often sell stock before paying suppliers, and debt was $80.1 billion.'), 'selling inventory is not advice');
  assert.ok(!ok('headline', 'Investors may want to sell the stock: revenue grew 15.1%.'), 'selling the stock still is');
  assert.ok(!ok('headline', 'Apple kept 33 cents of every dollar: revenue grew 15.1%.'), 'restated percentage still rejected');
});

test('tokeniser reads units', () => {
  assert.deepEqual(tokensOf('$478.8 billion, 48.8%, +1.9 pts, 2.7x, 7.8 times, 1,234').map(t => t.key),
    ['478.8|billion', '48.8|%', '1.9|pts', '2.7|x', '7.8|x', '1234|bare']);
});

test('dashes are rewritten to the site style', () => {
  assert.equal(cleanText('Margins rose — sharply – again - see note'), 'Margins rose, sharply, again, see note');
});

test('company names are shortened for prose', () => {
  assert.equal(shortName('Apple Inc.'), 'Apple');
  assert.equal(shortName('MCDONALDS CORP'), "McDonald's");
  assert.equal(shortName('JPMORGAN CHASE & CO'), 'JPMorgan Chase');
  assert.equal(shortName('Walmart Inc.'), 'Walmart');
});

test('tickers are normalised for the SEC list', () => {
  assert.equal(normaliseTicker(' brk.b '), 'BRK-B');
  assert.equal(normaliseTicker('aapl'), 'AAPL');
  assert.equal(normaliseTicker('<script>'), null);
  assert.equal(normaliseTicker('1ABC'), null);
});

test('trimFacts keeps only the tags the engine reads', () => {
  const t = trimFacts({ cik: 1, entityName: 'X', facts: { dei: { A: 1 }, 'us-gaap': { Revenues: { units: { USD: [1] } }, Goodwill: { units: { USD: [2] } } } } });
  assert.deepEqual(Object.keys(t.facts['us-gaap']), ['Revenues']);
  assert.deepEqual(Object.keys(t.facts), ['dei', 'us-gaap']);
});

test('rate limit: six explanations per visitor per ten minutes, then the rule-based read', () => {
  limits._reset();
  for (let i = 0; i < 6; i++) assert.ok(limits.allow('1.2.3.4').ok);
  assert.equal(limits.allow('1.2.3.4').reason, 'rate_limited');
  assert.ok(limits.allow('5.6.7.8').ok);
  limits._reset();
  process.env.EXPLAINER_DAILY_CAP = '2';
  assert.ok(limits.allow('a').ok); assert.ok(limits.allow('b').ok);
  assert.equal(limits.allow('c').reason, 'daily_cap');
  delete process.env.EXPLAINER_DAILY_CAP;
  limits._reset();
});

test('company names in capitals are shown in title case', () => {
  const { displayName } = require('../../api/_lib/narrative');
  assert.equal(displayName('EVERSOURCE ENERGY'), 'Eversource Energy');
  assert.equal(displayName('JPMORGAN CHASE & CO'), 'JPMorgan Chase & Co.');
  assert.equal(displayName('Apple Inc.'), 'Apple Inc.');
});

// ----- five year history -----
test('history: the latest year matches the main report for all ten companies', () => {
  for (const [t, r] of Object.entries(reports)) {
    const m = M(t), last = r.history.years[r.history.years.length - 1];
    assert.equal(last.end, r.filing.periodEnd, t);
    if (m.revenue && m.revenue.value !== null) assert.equal(last.revenue, m.revenue.value, `${t} revenue`);
    if (m.fcf && m.fcf.value !== null) assert.equal(last.fcf, m.fcf.value, `${t} fcf`);
    if (m.operatingMargin && m.operatingMargin.value !== null) assert.ok(Math.abs(last.operatingMargin - m.operatingMargin.value) < 1e-12, `${t} margin`);
  }
});

test('history: Apple revenue by year ties to the 10-K and growth a year is compounded', () => {
  const h = reports.AAPL.history;
  assert.deepEqual(h.years.map(y => y.label), ['FY2024', 'FY2025', 'FY2026']);
  assert.deepEqual(h.years.map(y => y.revenue / 1e6), [391035, 416161, 478834]);
  const span = (Date.parse('2026-09-26') - Date.parse('2024-09-28')) / 864e5 / 365.25;
  assert.ok(Math.abs(h.cagr - (Math.pow(478834 / 391035, 1 / span) - 1)) < 1e-12);
  assert.equal(h.figures[0].value, '+10.7%');
});

test('history: a restated figure from a later 10-K replaces the original', () => {
  const { buildHistory } = require('../../api/_lib/metrics');
  const row = (val, start, end, filed, accn) => ({ val, start, end, filed, accn, form: '10-K' });
  const cf = { facts: { 'us-gaap': { Revenues: { units: { USD: [
    row(100, '2023-01-01', '2023-12-31', '2024-02-01', 'a'),
    row(90, '2023-01-01', '2023-12-31', '2025-02-01', 'b'),   // restated in the next 10-K
    row(120, '2024-01-01', '2024-12-31', '2025-02-01', 'b'),
    row(150, '2025-01-01', '2025-12-31', '2026-02-01', 'c'),
    row(40, '2025-10-01', '2025-12-31', '2026-02-01', 'c')    // a quarter, ignored
  ] } } } } };
  const h = buildHistory(cf, '2025-12-31', 'general', ['Revenues']);
  assert.deepEqual(h.years.map(y => [y.label, y.revenue]), [['FY2023', 90], ['FY2024', 120], ['FY2025', 150]]);
});

test('history: quarterly filings and gaps do not create fake years', () => {
  const { buildHistory } = require('../../api/_lib/metrics');
  const cf = { facts: { 'us-gaap': { Revenues: { units: { USD: [
    { val: 10, start: '2021-01-01', end: '2021-12-31', filed: '2022-02-01', form: '10-K' },
    { val: 30, start: '2024-01-01', end: '2024-12-31', filed: '2025-02-01', form: '10-K' },
    { val: 35, start: '2025-01-01', end: '2025-12-31', filed: '2026-02-01', form: '10-K' },
    { val: 99, start: '2024-07-01', end: '2025-06-30', filed: '2025-08-01', form: '10-Q' }
  ] } } } } };
  const h = buildHistory(cf, '2025-12-31', 'general', ['Revenues']);
  assert.deepEqual(h.years.map(y => y.label), ['FY2024', 'FY2025']); // stops at the gap
  assert.equal(h.cagr, undefined); // fewer than three years: no growth rate claimed
});

test('no operating income line: pre-tax margin shown instead, with the reason (Realty Income)', () => {
  const m = M('O');
  assert.equal(m.operatingMargin.status, 'na');
  assert.match(m.operatingMargin.why, /pre-tax margin/);
  assert.equal(m.pretaxMargin.value, 1155129000 / 5749377000);
  const n = rulesNarrative(reports.O);
  assert.match(n.profitability, /pre-tax margin/);
  assert.ok(validate(n, reports.O).ok);
  assert.ok(!M('AAPL').pretaxMargin, 'only when operating income is missing');
});

test('banks: a 10-K far down a long filing list is still found', () => {
  const { trimSubmissions } = require('../../api/_lib/edgar');
  const n = 2000, form = Array(n).fill('424B2');
  form[1500] = '10-K';
  const col = v => Array.from({ length: n }, (_, i) => v + i);
  const sub = { cik: '1', name: 'BANK', filings: { recent: { form, accessionNumber: col('a'), filingDate: Array(n).fill('2026-02-01'), reportDate: Array(n).fill('2025-12-31'), primaryDocument: col('d') } } };
  const t = trimSubmissions(sub);
  assert.equal(t.filings.recent.form.length, 401);
  assert.equal(t.filings.recent.form[400], '10-K');
  assert.equal(t.filings.recent.accessionNumber[400], 'a1500');
});

test('capex: alternative tags are used when the standard one is missing', () => {
  const { TAGS } = require('../../api/_lib/metrics');
  for (const t of ['PaymentsToAcquireOtherPropertyPlantAndEquipment', 'PaymentsToAcquireOtherProductiveAssets', 'PaymentsForProceedsFromProductiveAssets']) assert.ok(TAGS.capex.includes(t), t);
  assert.equal(TAGS.capex[0], 'PaymentsToAcquirePropertyPlantAndEquipment');
});

test('debt: senior notes and loans tagged by current and non-current part (Equinix pattern)', () => {
  const at = val => [{ val, start: null, end: '2025-12-31' }];
  const facts = { SeniorLongTermNotes: at(16910e6), SeniorNotesCurrent: at(1299e6), LongTermLoansPayable: at(686e6), LoansPayableCurrent: at(17e6) };
  const d = debtAt(makeReader(facts, '2025-12-31'), 'cur');
  assert.equal(d.val, 18912e6);
  assert.equal(d.family, 'instruments');
});

test('company search: names, tickers, share classes and order', () => {
  const { searchCompanies } = require('../../api/_lib/search');
  const L = [
    { t: 'NVDA', n: 'NVIDIA CORP', cik: 1 }, { t: 'AAPL', n: 'Apple Inc.', cik: 2 }, { t: 'GOOGL', n: 'Alphabet Inc.', cik: 4 },
    { t: 'GOOG', n: 'Alphabet Inc.', cik: 4 }, { t: 'APP', n: 'AppLovin Corp', cik: 5 }, { t: 'APH', n: 'AMPHENOL CORP', cik: 6 },
    { t: 'JPM', n: 'JPMORGAN CHASE & CO', cik: 7 }, { t: 'T', n: 'AT&T INC.', cik: 9 }, { t: 'BRK-B', n: 'BERKSHIRE HATHAWAY INC', cik: 10 },
    { t: 'HD', n: 'HOME DEPOT, INC.', cik: 12 }, { t: 'TGT', n: 'TARGET CORP', cik: 13 }
  ];
  const s = q => searchCompanies(L, q, 5).map(r => r.t);
  assert.deepEqual(s('ap'), ['AAPL', 'APP', 'APH']);        // name prefix beats ticker prefix
  assert.deepEqual(s('apple'), ['AAPL']);
  assert.deepEqual(s('alphabet'), ['GOOGL']);               // one row per company
  assert.deepEqual(s('chase'), ['JPM']);                    // any word of the name
  assert.deepEqual(s('at&t'), ['T']);
  assert.equal(s('t')[0], 'T');                             // exact ticker first
  assert.deepEqual(s('brk.b'), ['BRK-B']);
  assert.deepEqual(s('home depot'), ['HD']);
  assert.deepEqual(s('zzz'), []);
  assert.deepEqual(s(''), []);
});

test('popular company list: every ticker is unique and was in the wide test', () => {
  const fs = require('fs'), vm = require('vm'), path = require('path');
  const ctx = { window: {} };
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, 'companies.js'), 'utf8'), ctx);
  const sweep = fs.readFileSync(path.join(__dirname, 'sweep.js'), 'utf8');
  const tested = new Set(sweep.slice(sweep.indexOf('const TICKERS'), sweep.indexOf(".split(' ')")).match(/[A-Z][A-Z-]*/g));
  const all = ctx.window.FX_SECTORS.flatMap(s => s.companies.map(c => c[0]));
  assert.equal(new Set(all).size, all.length);
  for (const t of all) assert.ok(tested.has(t), t + ' was not in the wide test');
  for (const t of ctx.window.FX_POPULAR) assert.ok(all.includes(t), t);
  assert.ok(!all.includes('XOM') && !all.includes('TSM'), 'companies the explainer cannot read are left out');
});

test('logos: every popular company has a website for its logo', () => {
  const fs = require('fs'), vm = require('vm'), path = require('path');
  const { DOMAINS } = require('../../api/_lib/domains');
  const ctx = { window: {} };
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, 'companies.js'), 'utf8'), ctx);
  const all = ctx.window.FX_SECTORS.flatMap(s => s.companies.map(c => c[0]));
  for (const t of all) assert.match(DOMAINS[t] || '', /^[a-z0-9-]+(\.[a-z0-9-]+)+$/, t);
  assert.deepEqual(Object.keys(DOMAINS).filter(t => !all.includes(t)), []);
});

test('clean text: no double negatives after a falling verb', () => {
  assert.equal(cleanText('Revenue slipped -1.7% and net income fell -9.4%, which cut free cash flow by -36.7%.'), 'Revenue slipped 1.7% and net income fell 9.4%, which cut free cash flow by 36.7%.');
  assert.equal(cleanText('Free cash flow was -$45.1 million.'), 'Free cash flow was -$45.1 million.');
});

test('recent announcements: 8-Ks in the last year, labelled, newest first', () => {
  const { recentEvents } = require('../../api/_lib/events');
  const sub = { cik: 320193, filings: { recent: {
    form: ['8-K', '10-Q', '8-K', '8-K/A', '8-K', '8-K'],
    filingDate: ['2026-10-30', '2026-08-01', '2026-03-02', '2026-05-10', '2025-01-05', '2026-06-01'],
    accessionNumber: ['0000320193-26-000100', 'x', '0000320193-26-000050', '0000320193-26-000060', 'y', 'z'],
    primaryDocument: ['a.htm', 'b.htm', 'c.htm', 'd.htm', 'e.htm', 'f.htm'],
    items: ['2.02,9.01', '', '5.02', '4.02', '2.02', '9.01']
  } } };
  const ev = recentEvents(sub, { today: '2026-12-12' });
  assert.deepEqual(ev.map(e => e.date), ['2026-10-30', '2026-05-10', '2026-03-02']); // old one and exhibit-only one dropped
  assert.deepEqual(ev[0].labels, ['Reported quarterly or annual results']);
  assert.equal(ev[0].url, 'https://www.sec.gov/Archives/edgar/data/320193/000032019326000100/a.htm');
  assert.equal(ev[1].serious, true);
  assert.equal(ev[1].amended, true);
  assert.equal(ev[2].labels[0], 'Director or executive change');
});

// ---------------------------------------------------------------------------------
// Press headlines (api/news.js): only searched links, dated, no stock tips.
// ---------------------------------------------------------------------------------
const news = require('../../api/_lib/news');

test('news: keeps only links the search returned, in the window, newest first', () => {
  const allowed = news.searchedUrls([{ type: 'web_search_tool_result', content: [
    { type: 'web_search_result', url: 'https://www.reuters.com/tech/nvidia-deal/', title: 'x' },
    { type: 'web_search_result', url: 'https://example.com/old', title: 'y' },
    { type: 'web_search_result', url: 'https://example.com/tip', title: 'z' }
  ] }, { type: 'text', text: 'a', citations: [{ type: 'web_search_result_location', url: 'https://apnews.com/a?utm_source=x' }] }]);
  const { items, problems } = news.filterHeadlines([
    { headline: 'Nvidia agrees to buy a chip startup', url: 'https://reuters.com/tech/nvidia-deal', source: 'Reuters', date: '2026-12-01' },
    { headline: 'Nvidia reports record quarter — data centre leads', url: 'https://apnews.com/a', source: 'AP', date: '2026-12-08' },
    { headline: 'Made up story', url: 'https://invented.com/x', source: 'Nobody', date: '2026-12-05' },
    { headline: 'Old story', url: 'https://example.com/old', source: 'Ex', date: '2026-09-01' },
    { headline: 'Analyst raises price target on Nvidia', url: 'https://example.com/tip', source: 'Ex', date: '2026-12-02' },
    { headline: 'Duplicate', url: 'https://www.reuters.com/tech/nvidia-deal/', source: 'Reuters', date: '2026-12-01' }
  ], allowed, '2026-12-10');
  assert.deepEqual(items.map(i => i.source), ['AP', 'Reuters']);
  assert.equal(items[0].headline, 'Nvidia reports record quarter: data centre leads');
  assert.deepEqual(problems.sort(), ['bad_date', 'not_searched', 'stock_tip']);
  const twice = news.filterHeadlines([
    { headline: 'Target reports third quarter 2026 earnings', url: 'https://cnbc.com/t', source: 'CNBC', date: '2026-11-18' },
    { headline: 'Target releases third quarter results for fiscal 2026', url: 'https://corporate.target.com/t', source: 'Target', date: '2026-11-18' },
    { headline: 'Target announces holiday store hours', url: 'https://yahoo.com/t', source: 'Yahoo', date: '2026-11-17' }
  ], news.searchedUrls([{ type: 'web_search_tool_result', content: ['https://cnbc.com/t', 'https://corporate.target.com/t', 'https://yahoo.com/t'].map(url => ({ type: 'web_search_result', url })) }]), '2026-12-10');
  assert.equal(twice.items.length, 2);
  assert.deepEqual(twice.problems, ['same_story']);
});

test('news: parses the JSON array out of the reply', () => {
  assert.deepEqual(news.parseItems('Here you go:\n[{"headline":"a"}]'), [{ headline: 'a' }]);
  assert.deepEqual(news.parseItems('[]'), []);
  assert.throws(() => news.parseItems('nothing found'));
});

test('news: calls web search, resumes a paused turn, and returns checked headlines', async () => {
  const sdk = require.resolve('@anthropic-ai/sdk');
  const saved = require.cache[sdk];
  const calls = [];
  const replies = [
    { stop_reason: 'pause_turn', model: 'claude-opus-5-5', container: { id: 'c1' }, content: [{ type: 'server_tool_use', id: 's1', name: 'web_search', input: { query: 'Nvidia news' } }] },
    { stop_reason: 'end_turn', model: 'claude-opus-5-5', usage: { server_tool_use: { web_search_requests: 2 } }, content: [
      { type: 'web_search_tool_result', tool_use_id: 's1', content: [{ type: 'web_search_result', url: 'https://www.reuters.com/n1', title: 'n1' }] },
      { type: 'text', text: '[{"headline":"Nvidia opens a new research centre","url":"https://www.reuters.com/n1","source":"Reuters","date":"2026-12-09"},{"headline":"Invented","url":"https://fake.example/n2","source":"X","date":"2026-12-09"}]' }
    ] }
  ];
  function Fake() { this.messages = { create: async p => { calls.push(p); return replies[calls.length - 1]; } }; }
  require.cache[sdk] = { id: sdk, filename: sdk, loaded: true, exports: Fake };
  try {
    const out = await news.claudeHeadlines({ name: 'NVIDIA', ticker: 'NVDA' }, 'k', '2026-12-10');
    assert.equal(calls.length, 2);
    assert.equal(calls[0].tools[0].type, 'web_search_20250305');
    assert.equal(calls[1].container, 'c1');
    assert.equal(calls[1].messages.at(-1).role, 'assistant');
    assert.deepEqual(out.items.map(i => i.url), ['https://www.reuters.com/n1']);
    assert.equal(out.searches, 2);
  } finally { if (saved) require.cache[sdk] = saved; else delete require.cache[sdk]; }
});

test('news: has its own daily cap, separate from the explanations', () => {
  limits._reset(); limits.news._reset();
  for (let i = 0; i < 6; i++) assert.ok(limits.news.allow('9.9.9.9').ok);
  assert.equal(limits.news.allow('9.9.9.9').reason, 'rate_limited');
  assert.ok(limits.allow('9.9.9.9').ok);
  limits.news._reset();
});

test('news endpoint: with no key it returns an empty list, never an error', async () => {
  const edgar = require('../../api/_lib/edgar');
  const orig = edgar.resolveTicker;
  edgar.resolveTicker = async t => ({ ticker: t, cik: 1, title: 'NVIDIA CORP' });
  const key = process.env.ANTHROPIC_API_KEY; delete process.env.ANTHROPIC_API_KEY;
  delete require.cache[require.resolve('../../api/news')];
  const handler = require('../../api/news');
  let status, body; const headers = {};
  const res = { setHeader: (k, v) => { headers[k] = v; }, status: c => { status = c; return res; }, json: o => { body = o; return res; }, redirect: () => {} };
  try {
    await handler({ query: { ticker: 'NVDA' }, headers: {} }, res);
    assert.equal(status, 200);
    assert.deepEqual(body.items, []);
    assert.equal(body.reason, 'ai_off');
  } finally { edgar.resolveTicker = orig; if (key !== undefined) process.env.ANTHROPIC_API_KEY = key; }
});
