// Financial statement explainer: the number engine.
//
// Pure functions, no network. Input is the SEC's own JSON for one company:
//   companyfacts  https://data.sec.gov/api/xbrl/companyfacts/CIK##########.json
//   submissions   https://data.sec.gov/submissions/CIK##########.json
// Output is every figure the page shows, each with the XBRL tag it came from, the
// formula and a display string. The language model never computes a number: it only
// sees these display strings (see narrative.js), and projects/explainer/checks.py
// recomputes the headline ratios in Python from the same facts.
'use strict';

const DAY = 864e5;
const daysBetween = (a, b) => (Date.parse(b) - Date.parse(a)) / DAY;

// ---------------------------------------------------------------------------------
// Tag lists, in order of preference. The first tag the filing reports wins, so the
// order matters: totals before components, the company's headline line before notes.
// ---------------------------------------------------------------------------------
const TAGS = {
  revenue: ['Revenues', 'RevenueFromContractWithCustomerExcludingAssessedTax', 'RevenueFromContractWithCustomerIncludingAssessedTax',
    'SalesRevenueNet', 'SalesRevenueGoodsNet', 'RegulatedAndUnregulatedOperatingRevenue', 'RealEstateRevenueNet', 'RevenuesNetOfInterestExpense'],
  bankRevenue: ['RevenuesNetOfInterestExpense'],
  costOfRevenue: ['CostOfRevenue', 'CostOfGoodsAndServicesSold', 'CostOfGoodsSold', 'CostOfServices'],
  grossProfit: ['GrossProfit'],
  operatingIncome: ['OperatingIncomeLoss'],
  netIncome: ['NetIncomeLoss', 'NetIncomeLossAvailableToCommonStockholdersBasic', 'ProfitLoss'],
  pretax: ['IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest',
    'IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments'],
  interestExpense: ['InterestExpense', 'InterestExpenseNonoperating', 'InterestExpenseDebt', 'InterestExpenseOperating', 'InterestExpenseNet', 'InterestAndDebtExpense'],
  // D&A: several tags overlap (some companies use one for the cash flow add back and
  // another for a narrower income statement line), so the largest one reported is used.
  da: ['DepreciationDepletionAndAmortization', 'DepreciationAndAmortization', 'DepreciationAmortizationAndAccretionNet'],
  // When none of those is tagged, depreciation and intangible amortization are added.
  daParts: ['Depreciation', 'AmortizationOfIntangibleAssets'],
  sbc: ['ShareBasedCompensation', 'AllocatedShareBasedCompensationExpense'],
  cfo: ['NetCashProvidedByUsedInOperatingActivities', 'NetCashProvidedByUsedInOperatingActivitiesContinuingOperations'],
  // In order of preference. The "Other" tags and the net productive assets tag are what
  // some companies (Verizon, Lilly, Dominion) use for the cash flow capex line.
  capex: ['PaymentsToAcquirePropertyPlantAndEquipment', 'PaymentsToAcquireProductiveAssets', 'PaymentsToAcquireOtherPropertyPlantAndEquipment',
    'PaymentsToAcquireOtherProductiveAssets', 'PaymentsForProceedsFromProductiveAssets'],
  reitCapex: ['PaymentsForCapitalImprovements', 'PaymentsToDevelopRealEstateAssets'],
  dividends: ['PaymentsOfDividends', 'PaymentsOfDividendsCommonStock'],
  buybacks: ['PaymentsForRepurchaseOfCommonStock'],
  assets: ['Assets'],
  assetsCurrent: ['AssetsCurrent'],
  liabilitiesCurrent: ['LiabilitiesCurrent'],
  equity: ['StockholdersEquity', 'StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest'],
  cash: ['CashAndCashEquivalentsAtCarryingValue', 'Cash', 'CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents'],
  shortInvest: ['MarketableSecuritiesCurrent', 'ShortTermInvestments', 'AvailableForSaleSecuritiesDebtSecuritiesCurrent'],
  deposits: ['Deposits'],
  loans: ['FinancingReceivableExcludingAccruedInterestAfterAllowanceForCreditLoss', 'LoansAndLeasesReceivableNetReportedAmount'],
  netInterestIncome: ['InterestIncomeExpenseNet'],
  noninterestIncome: ['NoninterestIncome'],
  noninterestExpense: ['NoninterestExpense'],
  provision: ['ProvisionForLoanLeaseAndOtherLosses', 'ProvisionForCreditLosses', 'ProvisionForLoanAndLeaseLosses']
};

// Every tag the engine can read (used to trim the SEC file before caching it).
const ALL_TAGS = new Set([].concat(...Object.values(TAGS), [
  'LongTermDebt', 'LongTermDebtNoncurrent', 'LongTermDebtCurrent', 'DebtCurrent',
  'LongTermDebtAndCapitalLeaseObligations', 'LongTermDebtAndCapitalLeaseObligationsCurrent',
  'LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities',
  'ShortTermBorrowings', 'CommercialPaper', 'OtherShortTermBorrowings',
  'NotesPayable', 'LoansPayable', 'SecuredDebt', 'LongTermLineOfCredit', 'LineOfCredit',
  'ConvertibleNotesPayable', 'SeniorNotes', 'UnsecuredDebt',
  'SeniorLongTermNotes', 'SeniorNotesCurrent', 'LongTermLoansPayable', 'LoansPayableCurrent'
]));

const LABELS = {
  Revenues: 'Revenues', RevenueFromContractWithCustomerExcludingAssessedTax: 'Revenue from contracts with customers',
  RevenueFromContractWithCustomerIncludingAssessedTax: 'Revenue from contracts with customers (incl. taxes)',
  RevenuesNetOfInterestExpense: 'Revenue net of interest expense', LongTermDebt: 'Long-term debt (incl. current portion)',
  LongTermDebtNoncurrent: 'Long-term debt, non-current', LongTermDebtCurrent: 'Current portion of long-term debt',
  DebtCurrent: 'Short-term debt and current portion', LongTermDebtAndCapitalLeaseObligations: 'Long-term debt and finance leases',
  LongTermDebtAndCapitalLeaseObligationsCurrent: 'Current debt and finance leases',
  LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities: 'Long-term debt and finance leases (incl. current)',
  ShortTermBorrowings: 'Short-term borrowings', CommercialPaper: 'Commercial paper', OtherShortTermBorrowings: 'Other short-term borrowings',
  NotesPayable: 'Notes payable', LoansPayable: 'Loans payable', SecuredDebt: 'Secured debt (mortgages)', LongTermLineOfCredit: 'Credit line (long-term)',
  LineOfCredit: 'Credit line', SeniorLongTermNotes: 'Senior notes, non-current', SeniorNotesCurrent: 'Senior notes, current',
  LongTermLoansPayable: 'Loans payable, non-current', LoansPayableCurrent: 'Loans payable, current', ConvertibleNotesPayable: 'Convertible notes', SeniorNotes: 'Senior notes', UnsecuredDebt: 'Unsecured debt'
};

// ---------------------------------------------------------------------------------
// Formatting. The display strings are the only numbers the narrative may use.
// ---------------------------------------------------------------------------------
const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
function fmtDate(iso) {
  const [y, m, d] = iso.split('-').map(Number);
  return `${d} ${MONTHS[m - 1]} ${y}`;
}
function round(v, dp) { const f = 10 ** dp; return Math.round(v * f) / f; }
function fixed(v, dp) { return round(v, dp).toFixed(dp); }

function usdParts(v) {
  const a = Math.abs(v);
  if (a >= 1e12) return { n: fixed(a / 1e12, 2), unit: 'trillion', short: 'T' };
  if (a >= 1e10) return { n: fixed(a / 1e9, 1), unit: 'billion', short: 'B' };
  if (a >= 1e9) return { n: fixed(a / 1e9, 2), unit: 'billion', short: 'B' };
  if (a >= 1e8) return { n: fixed(a / 1e6, 0), unit: 'million', short: 'M' };
  if (a >= 1e6) return { n: fixed(a / 1e6, 1), unit: 'million', short: 'M' };
  return { n: Math.round(a).toLocaleString('en-US'), unit: '', short: '' };
}
function fmtUsd(v) {
  const p = usdParts(v);
  return (v < 0 ? '-' : '') + '$' + p.n + (p.unit ? ' ' + p.unit : '');
}
function fmtUsdShort(v) {
  const p = usdParts(v);
  return (v < 0 ? '-' : '') + '$' + p.n + p.short;
}
const fmtPct = v => fixed(v * 100, 1) + '%';
const fmtX = v => fixed(v, 1) + 'x';
const fmtSigned = s => (s.startsWith('-') ? s : '+' + s);

// ---------------------------------------------------------------------------------
// Choosing the filing and the period
// ---------------------------------------------------------------------------------
function recentFilings(sub) {
  const r = (sub.filings && sub.filings.recent) || {};
  const out = [];
  for (let i = 0; i < (r.form || []).length; i++) {
    out.push({ form: r.form[i], accn: r.accessionNumber[i], filed: r.filingDate[i], reportDate: r.reportDate[i], primaryDocument: r.primaryDocument[i] });
  }
  return out;
}

class ExplainerError extends Error {
  constructor(code, message) { super(message); this.code = code; }
}

// Index the facts of one filing: tag -> [{val, start, end}] (USD only).
function factsForFiling(companyfacts, accn) {
  const g = (companyfacts.facts && companyfacts.facts['us-gaap']) || {};
  const out = {};
  let n = 0;
  for (const tag of Object.keys(g)) {
    if (!ALL_TAGS.has(tag)) continue;
    const usd = g[tag].units && g[tag].units.USD;
    if (!usd) continue;
    const rows = usd.filter(f => f.accn === accn).map(f => ({ val: f.val, start: f.start || null, end: f.end }));
    if (rows.length) { out[tag] = rows; n += rows.length; }
  }
  return { facts: out, count: n };
}

// The latest original 10-K whose facts the SEC has already processed. A 10-K/A is
// skipped because amendments often carry only the changed part.
function chooseFiling(sub, companyfacts) {
  const filings = recentFilings(sub);
  const tenKs = filings.filter(f => f.form === '10-K' || f.form === '10-KT');
  if (!tenKs.length) {
    if (filings.some(f => ['20-F', '40-F', '20-F/A'].includes(f.form))) {
      throw new ExplainerError('foreign_filer', 'This company files a 20-F or 40-F (usually under IFRS) rather than a 10-K, which this tool does not read yet.');
    }
    throw new ExplainerError('no_10k', 'No annual report (Form 10-K) has been filed under this company\'s current SEC registration yet. That happens with new listings, and after a company reorganizes under a new holding company.');
  }
  const taxonomies = Object.keys(companyfacts.facts || {});
  if (!taxonomies.includes('us-gaap')) {
    throw new ExplainerError('no_usgaap', 'This company does not report US GAAP figures in the SEC\'s structured data, so there is nothing to compute from.');
  }
  for (const f of tenKs.slice(0, 3)) {
    const idx = factsForFiling(companyfacts, f.accn);
    if (idx.count >= 10) return { filing: f, facts: idx.facts };
  }
  throw new ExplainerError('not_processed', 'The SEC has not published structured figures for this company\'s latest 10-K yet.');
}

// Period helpers. Durations of 300 to 400 days are annual; the current period ends on
// the 10-K's report date (within 10 days, for 52/53 week years), the prior one about a
// year earlier. Both come from the same filing, so restated comparatives are used.
function makeReader(facts, periodEnd) {
  const near = (end, target, tol) => Math.abs(daysBetween(target, end)) <= tol;
  function pick(tag, kind, which) {
    const rows = facts[tag];
    if (!rows) return null;
    let cands;
    if (which === 'cur') cands = rows.filter(r => near(r.end, periodEnd, 10));
    else cands = rows.filter(r => { const d = daysBetween(r.end, periodEnd); return d >= 330 && d <= 400; });
    cands = cands.filter(r => kind === 'inst' ? !r.start : (r.start && daysBetween(r.start, r.end) >= 300 && daysBetween(r.start, r.end) <= 400));
    if (!cands.length) return null;
    cands.sort((a, b) => Math.abs(daysBetween(a.end, periodEnd)) - Math.abs(daysBetween(b.end, periodEnd)));
    return cands[0];
  }
  function first(tags, kind, which) {
    for (const t of tags) { const r = pick(t, kind, which); if (r) return { tag: t, val: r.val, end: r.end, start: r.start }; }
    return null;
  }
  function largest(tags, kind, which) {
    let best = null;
    for (const t of tags) { const r = pick(t, kind, which); if (r && (!best || Math.abs(r.val) > Math.abs(best.val))) best = { tag: t, val: r.val, end: r.end, start: r.start }; }
    return best;
  }
  return { pick, first, largest };
}

// ---------------------------------------------------------------------------------
// Sector detection (SIC code first, statement shape second)
// ---------------------------------------------------------------------------------
function sectorOf(sic, facts) {
  const s = Number(sic);
  if ([6021, 6022, 6029, 6035, 6036].includes(s)) return 'bank';
  if (facts.Deposits && facts.InterestIncomeExpenseNet && !facts.CostOfRevenue && !facts.CostOfGoodsAndServicesSold) return 'bank';
  if (s === 6798) return 'reit';
  if (s >= 4900 && s <= 4991) return 'utility';
  if (s >= 6311 && s <= 6411) return 'insurance';
  return 'general';
}

// ---------------------------------------------------------------------------------
// Debt. Companies tag borrowings in different ways, so one family is chosen to avoid
// counting the same notes twice, then short-term borrowings are added. Leases are left
// out. Company-specific lines (extension tags) are not in the SEC's company facts at
// all, so they cannot be counted; the page says so.
// ---------------------------------------------------------------------------------
function debtAt(rd, which, classifiedInside) {
  const v = t => rd.pick(t, 'inst', which);
  const parts = [];
  const add = (tag, r) => { if (r && r.val) parts.push({ tag, label: LABELS[tag] || tag, val: r.val }); };
  let family = null;
  let usedDebtCurrent = false;
  let notesConsumed = false;
  if (v('LongTermDebt')) { add('LongTermDebt', v('LongTermDebt')); family = 'LongTermDebt'; }
  else if (v('LongTermDebtNoncurrent')) {
    add('LongTermDebtNoncurrent', v('LongTermDebtNoncurrent'));
    if (v('LongTermDebtCurrent')) add('LongTermDebtCurrent', v('LongTermDebtCurrent'));
    else if (v('DebtCurrent')) { add('DebtCurrent', v('DebtCurrent')); usedDebtCurrent = true; }
    family = 'LongTermDebtNoncurrent';
  } else if (v('LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities')) {
    add('LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities', v('LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities'));
    family = 'LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities';
  } else if (v('LongTermDebtAndCapitalLeaseObligations')) {
    add('LongTermDebtAndCapitalLeaseObligations', v('LongTermDebtAndCapitalLeaseObligations'));
    if (v('LongTermDebtAndCapitalLeaseObligationsCurrent')) add('LongTermDebtAndCapitalLeaseObligationsCurrent', v('LongTermDebtAndCapitalLeaseObligationsCurrent'));
    else if (v('DebtCurrent')) { add('DebtCurrent', v('DebtCurrent')); usedDebtCurrent = true; }
    family = 'LongTermDebtAndCapitalLeaseObligations';
  } else {
    // No long-term debt total: build it from the instruments (REITs often report this way).
    // Equinix tags its senior notes and loans by current and non-current part instead.
    for (const t of ['NotesPayable', 'LoansPayable', 'SecuredDebt', 'ConvertibleNotesPayable', 'LongTermLineOfCredit', 'LineOfCredit',
      'SeniorLongTermNotes', 'SeniorNotesCurrent', 'LongTermLoansPayable', 'LoansPayableCurrent']) add(t, v(t));
    if (parts.length) { family = 'instruments'; notesConsumed = true; }
    else {
      const alt = v('SeniorNotes') ? 'SeniorNotes' : (v('UnsecuredDebt') ? 'UnsecuredDebt' : null);
      if (alt) { add(alt, v(alt)); family = 'instruments'; }
    }
  }
  // Some companies classify commercial paper and current maturities inside long-term
  // debt because a long-term credit line backs them (McDonald's does). The sign in the
  // tags: long-term debt equals its non-current part although a current portion is
  // also tagged. Then short-term borrowings are already in the total.
  const ltd = v('LongTermDebt'), ltdNc = v('LongTermDebtNoncurrent'), ltdC = v('LongTermDebtCurrent');
  // The classification is a company policy, so the current year's answer is reused for
  // the prior year (where the current portion may not be tagged).
  const shortInsideLongTerm = classifiedInside !== undefined ? (classifiedInside && family === 'LongTermDebt')
    : (family === 'LongTermDebt' && ltdNc && ltd.val === ltdNc.val && ltdC && ltdC.val > 0);
  if (!usedDebtCurrent && !shortInsideLongTerm) {
    for (const t of ['ShortTermBorrowings', 'CommercialPaper', 'OtherShortTermBorrowings']) add(t, v(t));
    // With a long-term debt total present, notes payable is the short-term line (as at
    // Eversource); without one it was already counted above.
    if (!notesConsumed && family) add('NotesPayable', v('NotesPayable'));
  }
  if (!parts.length) return null;
  return { val: parts.reduce((s, p) => s + p.val, 0), parts, family, shortInsideLongTerm: !!shortInsideLongTerm };
}

// ---------------------------------------------------------------------------------
// The report
// ---------------------------------------------------------------------------------
function metric(key, label, unit, cur, prior, formula, sources, extra) {
  const m = { key, label, unit, value: cur, prior: prior === undefined ? null : prior, formula, sources: sources || [], status: 'ok' };
  Object.assign(m, extra || {});
  if (cur === null || cur === undefined || Number.isNaN(cur)) { m.value = null; if (m.status === 'ok') m.status = 'na'; }
  if (m.prior !== null && (Number.isNaN(m.prior) || !Number.isFinite(m.prior))) m.prior = null;
  const f = unit === 'usd' ? fmtUsd : unit === 'pct' ? fmtPct : unit === 'x' ? fmtX : (v => String(v));
  if (m.value !== null) { m.display = f(m.value); if (unit === 'usd') m.short = fmtUsdShort(m.value); }
  else m.display = m.status === 'nm' ? 'n/m' : 'n/a';
  if (m.prior !== null) { m.priorDisplay = f(m.prior); if (unit === 'usd') m.priorShort = fmtUsdShort(m.prior); }
  if (m.value !== null && m.prior !== null) {
    if (unit === 'usd' && m.prior > 0 && m.value !== 0) { m.change = (m.value - m.prior) / m.prior; m.changeDisplay = fmtSigned(fmtPct(m.change)); }
    if (unit === 'pct') { m.changePts = (m.value - m.prior) * 100; m.changeDisplay = fmtSigned(fixed(m.changePts, 1)) + ' pts'; }
    if (unit === 'x') { m.changeDisplay = fmtSigned(fixed(m.value - m.prior, 1)) + 'x'; }
  }
  return m;
}
const src = (r, role) => (r ? [{ tag: r.tag, val: r.val, end: r.end, start: r.start || null, role: role || null }] : []);
const ratio = (a, b) => (a !== null && b !== null && b !== 0 ? a / b : null);
const val = r => (r ? r.val : null);
const avg = (a, b) => (a !== null && b !== null ? (a + b) / 2 : null);

function buildReport(companyfacts, sub, opts) {
  opts = opts || {};
  const { filing, facts } = chooseFiling(sub, companyfacts);
  const rd0 = makeReader(facts, filing.reportDate);
  // The 10-K's report date is the fiscal year end; confirm it against the revenue or
  // net income period and use the period's own end date if the two differ by a few days.
  const anchor = rd0.first(TAGS.revenue.concat(TAGS.netIncome, TAGS.cfo), 'dur', 'cur');
  if (!anchor) throw new ExplainerError('no_annual', 'The latest 10-K has no full year income or cash flow figures in the SEC\'s structured data.');
  const periodEnd = anchor.end;
  const rd = makeReader(facts, periodEnd);
  const sector = sectorOf(sub.sic, facts);
  const warnings = [];
  const notes = [];

  const ageDays = daysBetween(periodEnd, opts.today || new Date().toISOString().slice(0, 10));
  if (ageDays > 550) warnings.push(`The latest annual report covers a year that ended on ${fmtDate(periodEnd)}, more than 18 months ago, so these figures may be out of date.`);

  // ----- income statement -----
  const revTags = sector === 'bank' ? TAGS.bankRevenue.concat(TAGS.revenue) : TAGS.revenue;
  let rev = rd.first(revTags, 'dur', 'cur');
  let revP = rev ? rd.pick(rev.tag, 'dur', 'prior') : null;
  const revenueSrc = rev ? src(rev, 'revenue') : [];
  if (!rev && sector === 'bank') {
    const nii = rd.first(TAGS.netInterestIncome, 'dur', 'cur'); const noni = rd.first(TAGS.noninterestIncome, 'dur', 'cur');
    if (nii && noni) {
      rev = { tag: 'derived', val: nii.val + noni.val };
      const a = rd.first(TAGS.netInterestIncome, 'dur', 'prior'); const b = rd.first(TAGS.noninterestIncome, 'dur', 'prior');
      revP = a && b ? { val: a.val + b.val } : null;
      revenueSrc.push(...src(nii, 'net interest income'), ...src(noni, 'noninterest income'));
    }
  }
  const R = val(rev), Rp = val(revP);

  const ni = rd.first(TAGS.netIncome, 'dur', 'cur');
  const niP = ni ? rd.pick(ni.tag, 'dur', 'prior') : null;
  const NI = val(ni), NIp = val(niP);
  if (ni && ni.tag !== 'NetIncomeLoss') notes.push(ni.tag === 'ProfitLoss'
    ? 'Net income includes the share that belongs to minority (noncontrolling) owners, because the filing does not tag the parent-only figure.'
    : 'Net income is the figure available to common shareholders (after any preferred dividends), because the filing does not tag plain net income.');

  const opi = rd.first(TAGS.operatingIncome, 'dur', 'cur');
  const opiP = opi ? rd.pick(opi.tag, 'dur', 'prior') : null;

  // Gross profit: reported, else revenue minus cost of revenue.
  let gp = rd.first(TAGS.grossProfit, 'dur', 'cur'), gpP = gp ? rd.pick('GrossProfit', 'dur', 'prior') : null, gpSrc = src(gp, 'gross profit'), gpFormula = 'Gross profit / revenue';
  if (!gp && sector !== 'bank') {
    const cor = rd.first(TAGS.costOfRevenue, 'dur', 'cur');
    if (cor && R !== null) {
      const corP = rd.pick(cor.tag, 'dur', 'prior');
      gp = { val: R - cor.val }; gpP = corP && Rp !== null ? { val: Rp - corP.val } : null;
      gpSrc = src(cor, 'cost of revenue'); gpFormula = '(Revenue - cost of revenue) / revenue';
    }
  }

  let da = rd.largest(TAGS.da, 'dur', 'cur');
  let daP = da ? rd.pick(da.tag, 'dur', 'prior') : null;
  let daSrc = src(da, 'depreciation and amortization');
  if (!da) {
    const parts = TAGS.daParts.map(t => { const r = rd.pick(t, 'dur', 'cur'); return r && { tag: t, ...r }; }).filter(Boolean);
    if (parts.length) {
      da = { tag: 'derived', val: parts.reduce((s, p) => s + p.val, 0) };
      const pp = TAGS.daParts.map(t => rd.pick(t, 'dur', 'prior')).filter(Boolean);
      daP = pp.length === parts.length ? { val: pp.reduce((s, p) => s + p.val, 0) } : null;
      daSrc = parts.map(p => ({ tag: p.tag, val: p.val, end: p.end, start: p.start, role: 'depreciation and amortization' }));
      notes.push('Depreciation and amortization is the sum of depreciation and intangible amortization from the notes, which companies often round, so EBITDA here is approximate.');
    }
  }
  const interest = sector === 'bank' ? null : rd.first(TAGS.interestExpense, 'dur', 'cur');
  const interestP = interest ? rd.pick(interest.tag, 'dur', 'prior') : null;
  const pretax = rd.first(TAGS.pretax, 'dur', 'cur');
  const pretaxP = pretax ? rd.pick(pretax.tag, 'dur', 'prior') : null;

  // EBIT for coverage and EBITDA: operating income, else pre-tax income plus interest.
  let ebit = val(opi), ebitP = val(opiP), ebitBasis = 'operating income';
  if (ebit === null && pretax && interest) {
    ebit = pretax.val + interest.val; ebitP = pretaxP && interestP ? pretaxP.val + interestP.val : null; ebitBasis = 'pre-tax income plus interest expense';
  }
  const ebitda = ebit !== null && da ? ebit + da.val : null;
  const ebitdaP = ebitP !== null && daP ? ebitP + daP.val : null;

  // ----- cash flow -----
  const cfo = rd.first(TAGS.cfo, 'dur', 'cur');
  const cfoP = cfo ? rd.pick(cfo.tag, 'dur', 'prior') : null;
  let capex = rd.first(TAGS.capex, 'dur', 'cur');
  let capexP = capex ? rd.pick(capex.tag, 'dur', 'prior') : null;
  let capexSrc = src(capex, 'capital expenditure');
  if (capex && capex.tag === 'PaymentsForProceedsFromProductiveAssets') notes.push('Capital expenditure is tagged net of proceeds from selling assets, so it can be slightly lower than gross spending.');
  if (!capex && sector === 'reit') {
    const parts = TAGS.reitCapex.map(t => rd.pick(t, 'dur', 'cur') && { tag: t, ...rd.pick(t, 'dur', 'cur') }).filter(Boolean);
    if (parts.length) {
      capex = { tag: 'derived', val: parts.reduce((s, p) => s + p.val, 0) };
      const pp = TAGS.reitCapex.map(t => rd.pick(t, 'dur', 'prior')).filter(Boolean);
      capexP = pp.length ? { val: pp.reduce((s, p) => s + p.val, 0) } : null;
      capexSrc = parts.map(p => ({ tag: p.tag, val: p.val, end: p.end, start: p.start, role: 'capital spending' }));
      notes.push('For a REIT, capital spending here is spending on existing and developing properties. Buying new properties is treated as investment, not capex, so it is not taken off free cash flow.');
    }
  }
  const fcf = cfo && capex ? cfo.val - capex.val : null;
  const fcfP = cfoP && capexP ? cfoP.val - capexP.val : null;
  const sbc = rd.first(TAGS.sbc, 'dur', 'cur');
  const sbcP = sbc ? rd.pick(sbc.tag, 'dur', 'prior') : null;
  const div = rd.first(TAGS.dividends, 'dur', 'cur');
  const buy = rd.first(TAGS.buybacks, 'dur', 'cur');
  const payout = (div || buy) ? val(div) + val(buy) : null;

  // ----- balance sheet -----
  const eq = rd.first(TAGS.equity, 'inst', 'cur');
  const eqP = eq ? rd.pick(eq.tag, 'inst', 'prior') : null;
  const assets = rd.first(TAGS.assets, 'inst', 'cur');
  const assetsP = rd.first(TAGS.assets, 'inst', 'prior');
  const cash = rd.first(TAGS.cash, 'inst', 'cur');
  const cashP = cash ? rd.pick(cash.tag, 'inst', 'prior') : null;
  const stInv = rd.first(TAGS.shortInvest, 'inst', 'cur');
  const stInvP = stInv ? rd.pick(stInv.tag, 'inst', 'prior') : null;
  const liquid = cash ? cash.val + (stInv ? stInv.val : 0) : null;
  const liquidP = cashP ? cashP.val + (stInvP ? stInvP.val : 0) : null;
  const debt = sector === 'bank' ? null : debtAt(rd, 'cur');
  const debtP = sector === 'bank' ? null : debtAt(rd, 'prior', debt ? debt.shortInsideLongTerm : undefined);
  const netDebt = debt && liquid !== null ? debt.val - liquid : (liquid !== null && !debt ? -liquid : null);
  const netDebtP = debtP && liquidP !== null ? debtP.val - liquidP : (liquidP !== null && !debtP ? -liquidP : null);
  if (!debt && sector !== 'bank') notes.push('No borrowings are tagged in the filing, so the company is treated as having no debt. Check the balance sheet if that looks wrong.');
  const ac = rd.first(TAGS.assetsCurrent, 'inst', 'cur'), lc = rd.first(TAGS.liabilitiesCurrent, 'inst', 'cur');
  const acP = rd.first(TAGS.assetsCurrent, 'inst', 'prior'), lcP = rd.first(TAGS.liabilitiesCurrent, 'inst', 'prior');

  // ----- metrics -----
  const S = {};
  const growth = R !== null && Rp !== null && Rp > 0 ? (R - Rp) / Rp : null;
  S.revenue = metric('revenue', sector === 'bank' ? 'Revenue (net of interest expense)' : 'Revenue', 'usd', R, Rp, 'Total revenue for the fiscal year', revenueSrc);
  S.revenueGrowth = metric('revenueGrowth', 'Revenue growth', 'pct', growth, null, '(Revenue - prior year revenue) / prior year revenue', revenueSrc);

  const negEq = eq && eq.val <= 0;
  const roe = (() => {
    const a = avg(val(eq), val(eqP));
    if (NI === null || !eq) return metric('roe', 'Return on equity', 'pct', null, null, 'Net income / average shareholders\' equity', []);
    if (val(eq) <= 0 || (eqP && eqP.val <= 0) || a === null) return metric('roe', 'Return on equity', 'pct', null, null, 'Net income / average shareholders\' equity', src(eq, 'equity'), { status: 'nm', why: 'Shareholders\' equity is negative or missing in one of the two years, so the ratio has no meaning.' });
    return metric('roe', 'Return on equity', 'pct', NI / a, null, 'Net income / average of this year\'s and last year\'s shareholders\' equity', src(ni, 'net income').concat(src(eq, 'equity'), eqP ? [{ tag: eq.tag, val: eqP.val, end: eqP.end, role: 'equity, prior year' }] : []));
  })();

  const sections = [];
  if (sector === 'bank') {
    const nii = rd.first(TAGS.netInterestIncome, 'dur', 'cur'), niiP = nii ? rd.pick(nii.tag, 'dur', 'prior') : null;
    const nie = rd.first(TAGS.noninterestExpense, 'dur', 'cur'), nieP = nie ? rd.pick(nie.tag, 'dur', 'prior') : null;
    const prov = rd.first(TAGS.provision, 'dur', 'cur'), provP = prov ? rd.pick(prov.tag, 'dur', 'prior') : null;
    const dep = rd.first(TAGS.deposits, 'inst', 'cur'), loans = rd.first(TAGS.loans, 'inst', 'cur');
    const depP = dep ? rd.pick(dep.tag, 'inst', 'prior') : null, loansP = loans ? rd.pick(loans.tag, 'inst', 'prior') : null;
    const roa = NI !== null && assets && assetsP ? NI / avg(assets.val, assetsP.val) : null;
    sections.push({ key: 'profitability', title: 'Profitability', metrics: [
      S.revenue, S.revenueGrowth,
      metric('nii', 'Net interest income', 'usd', val(nii), val(niiP), 'Interest earned minus interest paid', src(nii)),
      metric('efficiency', 'Efficiency ratio', 'pct', ratio(val(nie), R), ratio(val(nieP), Rp), 'Noninterest expense / revenue (lower is better)', src(nie, 'noninterest expense')),
      metric('provisionShare', 'Credit loss provisions, share of revenue', 'pct', ratio(val(prov), R), ratio(val(provP), Rp), 'Provision for credit losses / revenue', src(prov, 'provision')),
      metric('netIncome', 'Net income', 'usd', NI, NIp, 'Net income for the fiscal year', src(ni)),
      metric('netMargin', 'Net margin', 'pct', ratio(NI, R), ratio(NIp, Rp), 'Net income / revenue', src(ni)),
      roe,
      metric('roa', 'Return on assets', 'pct', roa, null, 'Net income / average total assets', src(assets, 'total assets'))
    ] });
    sections.push({ key: 'balance', title: 'Balance sheet', metrics: [
      metric('assets', 'Total assets', 'usd', val(assets), val(assetsP), 'Total assets at year end', src(assets)),
      metric('equityToAssets', 'Equity to assets', 'pct', ratio(val(eq), val(assets)), ratio(val(eqP), val(assetsP)), 'Shareholders\' equity / total assets (a simple capital cushion)', src(eq, 'equity').concat(src(assets, 'assets'))),
      metric('loansToDeposits', 'Loans to deposits', 'pct', ratio(val(loans), val(dep)), ratio(val(loansP), val(depP)), 'Loans after loss allowance / deposits', src(loans, 'loans').concat(src(dep, 'deposits'))),
      metric('deposits', 'Deposits', 'usd', val(dep), val(depP), 'Customer deposits at year end', src(dep))
    ] });
    const payoutM = metric('payout', 'Dividends and buybacks', 'usd', payout, null, 'Dividends paid + shares repurchased', src(div, 'dividends').concat(src(buy, 'buybacks')));
    sections.push({ key: 'cash', title: 'Cash returned', metrics: [
      payoutM,
      metric('payoutRatio', 'Dividends and buybacks, share of net income', 'pct', ratio(payout, NI), null, '(Dividends + buybacks) / net income', [])
    ] });
    notes.push('For a bank, operating and free cash flow are not meaningful: loans and deposits run through them, so they swing by tens of billions for reasons that say little about profit. Debt ratios built for industrial companies do not apply either; regulatory capital ratios such as CET1 are not in these tags.');
  } else {
    const opm = metric('operatingMargin', 'Operating margin', 'pct', ratio(val(opi), R), ratio(val(opiP), Rp), 'Operating income / revenue', src(opi, 'operating income'));
    // Many drug makers, oil companies, insurers and REITs have no operating income line;
    // the pre-tax margin is shown in its place, under its own name.
    let ptm = null;
    if (!opi && pretax && R) {
      opm.why = 'The company does not report an operating income line (common for drug makers, oil companies, insurers and REITs), so the pre-tax margin is shown instead.';
      ptm = metric('pretaxMargin', 'Pre-tax margin', 'pct', ratio(pretax.val, R), ratio(pretaxP ? pretaxP.val : null, Rp), 'Income before income taxes / revenue', src(pretax, 'pre-tax income'));
    }
    const gm = metric('grossMargin', 'Gross margin', 'pct', ratio(val(gp), R), ratio(val(gpP), Rp), gpFormula, gpSrc);
    if (!gp) { gm.status = 'na'; gm.display = 'n/a'; gm.why = 'The filing does not report gross profit or a cost of revenue line (common for franchisors, utilities and REITs).'; }
    sections.push({ key: 'profitability', title: 'Profitability', metrics: [
      S.revenue, S.revenueGrowth, gm,
      opm,
      ...(ptm ? [ptm] : []),
      metric('netIncome', 'Net income', 'usd', NI, NIp, 'Net income for the fiscal year', src(ni)),
      metric('netMargin', 'Net margin', 'pct', ratio(NI, R), ratio(NIp, Rp), 'Net income / revenue', src(ni)),
      roe
    ] });
    const fcfM = metric('fcf', 'Free cash flow', 'usd', fcf, fcfP, 'Cash from operations - capital expenditure', src(cfo, 'cash from operations').concat(capexSrc),
      fcf === null && cfo && !capex ? { why: 'Needs capital expenditure, which is not tagged with a standard label.' } : undefined);
    const conv = (() => {
      if (fcf === null || NI === null) return metric('fcfConversion', 'Free cash flow / net income', 'pct', null, null, 'Free cash flow / net income', []);
      const f = 'Free cash flow / net income';
      if (NI <= 0) return metric('fcfConversion', f, 'pct', null, null, f, [], { status: 'nm', why: 'Net income is zero or a loss, so the ratio has no meaning.' });
      if (fcf <= 0) return metric('fcfConversion', f, 'pct', null, null, f, [], { status: 'nm', why: 'Free cash flow is negative, so the ratio has no meaning.' });
      // Below a 2% net margin, profit is close to zero and the ratio explodes.
      const tiny = (n, r) => r !== null && r > 0 && n / r < 0.02;
      if (tiny(NI, R)) return metric('fcfConversion', f, 'pct', null, null, f, [], { status: 'nm', why: 'Net income is close to zero (under 2% of revenue), so the ratio is not informative.' });
      const priorOk = fcfP !== null && fcfP > 0 && NIp !== null && NIp > 0 && !tiny(NIp, Rp);
      return metric('fcfConversion', f, 'pct', fcf / NI, priorOk ? fcfP / NIp : null, f, []);
    })();
    sections.push({ key: 'cash', title: 'Cash flow', metrics: [
      metric('cfo', 'Cash from operations', 'usd', val(cfo), val(cfoP), 'Net cash provided by operating activities', src(cfo)),
      metric('capex', 'Capital expenditure', 'usd', val(capex), val(capexP), 'Cash spent on property and equipment', capexSrc,
        capex ? undefined : { why: sector === 'insurance' ? 'Insurers rarely report capital spending as a separate line, so free cash flow cannot be calculated.' : 'No capital spending line is tagged with a standard SEC label (the company uses its own), so free cash flow cannot be calculated.' }),
      fcfM,
      metric('fcfMargin', 'Free cash flow margin', 'pct', ratio(fcf, R), ratio(fcfP, Rp), 'Free cash flow / revenue', []),
      conv,
      metric('sbcShare', 'Stock-based pay, share of revenue', 'pct', ratio(val(sbc), R), ratio(val(sbcP), Rp), 'Share-based compensation / revenue (a real cost that is not a cash outflow)', src(sbc)),
      metric('payout', 'Dividends and buybacks', 'usd', payout, null, 'Dividends paid + shares repurchased', src(div, 'dividends').concat(src(buy, 'buybacks'))),
      (() => {
        if (payout === null || fcf === null) return metric('payoutShare', 'Dividends and buybacks, share of free cash flow', 'pct', null, null, '(Dividends + buybacks) / free cash flow', []);
        if (fcf <= 0) return metric('payoutShare', 'Dividends and buybacks, share of free cash flow', 'pct', null, null, '(Dividends + buybacks) / free cash flow', [], { status: 'nm', why: 'Free cash flow is negative, so the payouts were funded from other sources.' });
        return metric('payoutShare', 'Dividends and buybacks, share of free cash flow', 'pct', payout / fcf, null, '(Dividends + buybacks) / free cash flow', []);
      })()
    ] });
    const debtSrc = debt ? debt.parts.map(p => ({ tag: p.tag, label: p.label, val: p.val, end: periodEnd, role: 'debt' })) : [];
    const lev = (() => {
      const f = 'Net debt / EBITDA (EBITDA = ' + ebitBasis + ' + depreciation and amortization)';
      if (netDebt === null || ebitda === null) return metric('netDebtToEbitda', 'Net debt / EBITDA', 'x', null, null, f, []);
      if (netDebt <= 0) return metric('netDebtToEbitda', 'Net debt / EBITDA', 'x', null, null, f, [], { status: 'nm', why: 'The company holds more cash and short-term investments than debt (net cash), so leverage is not a concern on this measure.', netCash: true });
      if (ebitda <= 0) return metric('netDebtToEbitda', 'Net debt / EBITDA', 'x', null, null, f, [], { status: 'nm', why: 'EBITDA is zero or negative, so the ratio has no meaning; the debt is not covered by earnings at all.' });
      return metric('netDebtToEbitda', 'Net debt / EBITDA', 'x', netDebt / ebitda, netDebtP !== null && ebitdaP > 0 && netDebtP > 0 ? netDebtP / ebitdaP : null, f, daSrc);
    })();
    const cov = (() => {
      const f = 'EBIT / interest expense (EBIT = ' + ebitBasis + ')';
      if (!interest || ebit === null) return metric('interestCoverage', 'Interest coverage', 'x', null, null, f, [], { why: interest ? undefined : 'No interest expense is tagged.' });
      if (interest.val <= 0) return metric('interestCoverage', 'Interest coverage', 'x', null, null, f, [], { status: 'nm', why: 'Interest expense is zero or reported net of interest income.' });
      if (ebit <= 0) return metric('interestCoverage', 'Interest coverage', 'x', null, null, f, src(interest, 'interest expense'), { status: 'nm', why: 'Operating profit is negative, so interest is not covered by earnings this year.' });
      return metric('interestCoverage', 'Interest coverage', 'x', ebit / interest.val, ebitP !== null && interestP && interestP.val > 0 && ebitP > 0 ? ebitP / interestP.val : null, f, src(interest, 'interest expense'));
    })();
    const de = (() => {
      if (!debt || !eq) return metric('debtToEquity', 'Debt / equity', 'x', null, null, 'Total debt / shareholders\' equity', []);
      if (negEq) return metric('debtToEquity', 'Debt / equity', 'x', null, null, 'Total debt / shareholders\' equity', src(eq, 'equity'), { status: 'nm', why: 'Shareholders\' equity is negative, usually because years of buybacks and dividends exceeded retained profits, so the ratio has no meaning.' });
      return metric('debtToEquity', 'Debt / equity', 'x', debt.val / eq.val, debtP && eqP && eqP.val > 0 ? debtP.val / eqP.val : null, 'Total debt / shareholders\' equity', src(eq, 'equity'));
    })();
    sections.push({ key: 'balance', title: 'Debt and balance sheet', metrics: [
      metric('debt', 'Total debt', 'usd', debt ? debt.val : (liquid !== null ? 0 : null), debtP ? debtP.val : null, 'Borrowings on the balance sheet, excluding leases', debtSrc, { parts: debt ? debt.parts : [] }),
      metric('liquid', 'Cash and short-term investments', 'usd', liquid, liquidP, 'Cash and equivalents + short-term investments', src(cash, 'cash').concat(src(stInv, 'short-term investments'))),
      metric('netDebt', netDebt !== null && netDebt < 0 ? 'Net cash' : 'Net debt', 'usd', netDebt !== null && netDebt < 0 ? -netDebt : netDebt, netDebtP !== null ? (netDebt !== null && netDebt < 0 ? -netDebtP : netDebtP) : null, netDebt !== null && netDebt < 0 ? 'Cash and short-term investments - total debt' : 'Total debt - cash and short-term investments', [], { netCash: netDebt !== null && netDebt < 0 }),
      metric('ebitda', 'EBITDA', 'usd', ebitda, ebitdaP, ebitBasis.charAt(0).toUpperCase() + ebitBasis.slice(1) + ' + depreciation and amortization', daSrc),
      lev, cov, de,
      metric('equity', 'Shareholders\' equity', 'usd', val(eq), val(eqP), 'Total shareholders\' equity at year end', src(eq)),
      metric('currentRatio', 'Current ratio', 'x', ac && lc ? ac.val / lc.val : null, acP && lcP ? acP.val / lcP.val : null, 'Current assets / current liabilities', src(ac, 'current assets').concat(src(lc, 'current liabilities')),
        ac && lc ? undefined : { why: 'The balance sheet is not split into current and non-current items (common for REITs, banks and insurers).' })
    ] });
    if (negEq) notes.push('Shareholders\' equity is negative. That is usually the result of buying back more stock than the company has kept in profits, not a sign of insolvency on its own, but ratios built on equity (return on equity, debt / equity) have no meaning.');
    if (debt && debt.shortInsideLongTerm) notes.push('The company classifies its commercial paper and current maturities within long-term debt (backed by a long-term credit line), so they are not added a second time.');
    if (debt) notes.push('Debt counts borrowings tagged with standard SEC labels and leaves out leases. Lines a company tags with its own custom labels are not in the SEC\'s structured data, so the total can be lower than the balance sheet shows; the components are listed with the figure.');
    if (sector === 'utility') notes.push('Utilities usually spend more on their networks than they earn in cash and fund the gap with debt and new shares; regulators then let them earn a return on that investment through rates. Negative free cash flow and high leverage are normal for the industry, not on their own a warning.');
    if (sector === 'reit') notes.push('REITs are judged on funds from operations (FFO), which adds property depreciation back to net income. FFO is not a standard SEC tag, so it is not shown; net income understates a REIT\'s cash earnings for that reason.');
    if (sector === 'insurance') notes.push('Insurers are only partly covered: underwriting measures such as the combined ratio are not in these tags, and debt ratios mean less for them.');
  }

  // Continuity check. A balance sheet line that was tagged a year earlier but has no
  // standard tag in this filing is usually a company switching to its own custom label
  // (Nvidia's marketable securities in its fiscal 2026 10-K, for example). Leaving it out
  // silently would understate cash or debt, so the page says so.
  if (sector !== 'bank') {
    const g = (companyfacts.facts && companyfacts.facts['us-gaap']) || {};
    const priorInst = (eqP && eqP.end) || (assetsP && assetsP.end) || null;
    const threshold = assets ? 0.01 * assets.val : 0;
    const taggedBefore = tags => priorInst && tags.some(t => ((g[t] && g[t].units && g[t].units.USD) || [])
      .some(f => !f.start && Math.abs(daysBetween(f.end, priorInst)) <= 10 && f.val > threshold));
    if (!stInv && taggedBefore(TAGS.shortInvest)) {
      warnings.push('Short-term investments were tagged with a standard label a year earlier, but this filing reports them under a company-specific label that the SEC\'s structured data does not carry. Cash and investments, and so net debt, leave them out here: check the balance sheet before relying on the net debt figures.');
    }
    const debtTags = ['LongTermDebt', 'LongTermDebtNoncurrent', 'LongTermDebtAndCapitalLeaseObligations', 'LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities', 'NotesPayable', 'SeniorNotes', 'ConvertibleNotesPayable'];
    if (!debt && taggedBefore(debtTags)) {
      warnings.push('Borrowings were tagged a year earlier but none are tagged in this filing. The debt may have been repaid, or be reported under a company-specific label: check the balance sheet before relying on the debt figures.');
    }
  }

  const company = {
    name: sub.name || companyfacts.entityName, cik: Number(sub.cik || companyfacts.cik), tickers: sub.tickers || [],
    sic: sub.sic || null, sicDescription: sub.sicDescription || null, sector
  };
  const accnNoDash = filing.accn.replace(/-/g, '');
  const priorEnd = (rev && revP && revP.end) || (ni && niP && niP.end) || null;
  return {
    company,
    filing: {
      form: filing.form, accn: filing.accn, filed: filing.filed, periodEnd, priorEnd,
      periodLabel: 'fiscal year ended ' + fmtDate(periodEnd), filedLabel: fmtDate(filing.filed),
      priorLabel: priorEnd ? 'fiscal year ended ' + fmtDate(priorEnd) : null,
      url: `https://www.sec.gov/Archives/edgar/data/${company.cik}/${accnNoDash}/${filing.primaryDocument}`,
      indexUrl: `https://www.sec.gov/Archives/edgar/data/${company.cik}/${accnNoDash}/`
    },
    sections, notes, warnings,
    history: buildHistory(companyfacts, periodEnd, sector, revTags)
  };
}


// ---------------------------------------------------------------------------------
// Five year history. Unlike the main report, which uses only the latest 10-K, each past
// year takes the figure from the most recent annual report that states it, so restated
// figures replace the originals. Only 10-K facts with a full year duration count.
// ---------------------------------------------------------------------------------
const ANNUAL_FORMS = new Set(['10-K', '10-KT', '10-K/A', '10-KT/A']);

function annualValue(companyfacts, tags, end) {
  const g = (companyfacts.facts && companyfacts.facts['us-gaap']) || {};
  for (const tag of tags) {
    const usd = g[tag] && g[tag].units && g[tag].units.USD;
    if (!usd) continue;
    let best = null;
    for (const f of usd) {
      if (!f.start || (f.form && !ANNUAL_FORMS.has(f.form))) continue;
      const len = daysBetween(f.start, f.end);
      if (len < 300 || len > 400 || Math.abs(daysBetween(end, f.end)) > 10) continue;
      if (!best || String(f.filed || '') > String(best.filed || '') || (f.filed === best.filed && String(f.accn) > String(best.accn))) best = f;
    }
    if (best) return { tag, val: best.val, end: best.end, accn: best.accn || null };
  }
  return null;
}

function yearEnds(companyfacts, tags, periodEnd, n) {
  const g = (companyfacts.facts && companyfacts.facts['us-gaap']) || {};
  const ends = new Set();
  for (const tag of tags) {
    const usd = g[tag] && g[tag].units && g[tag].units.USD;
    if (!usd) continue;
    for (const f of usd) {
      if (!f.start || (f.form && !ANNUAL_FORMS.has(f.form))) continue;
      const len = daysBetween(f.start, f.end);
      if (len >= 300 && len <= 400) ends.add(f.end);
    }
  }
  const all = [...ends];
  const out = [periodEnd];
  while (out.length < n) {
    const last = out[out.length - 1];
    let best = null;
    for (const e of all) {
      const d = daysBetween(e, last);
      if (d < 330 || d > 400) continue;
      if (!best || Math.abs(d - 364) < Math.abs(daysBetween(best, last) - 364)) best = e;
    }
    if (!best) break;
    out.push(best);
  }
  return out.reverse();
}

function buildHistory(companyfacts, periodEnd, sector, revTags) {
  const ends = yearEnds(companyfacts, revTags.concat(TAGS.netIncome), periodEnd, 5);
  const years = ends.map(end => {
    let rev = annualValue(companyfacts, revTags, end);
    if (!rev && sector === 'bank') {
      const a = annualValue(companyfacts, TAGS.netInterestIncome, end), b = annualValue(companyfacts, TAGS.noninterestIncome, end);
      if (a && b) rev = { tag: 'derived', val: a.val + b.val };
    }
    const ni = annualValue(companyfacts, TAGS.netIncome, end);
    const y = { end, label: 'FY' + end.slice(0, 4), revenue: rev ? rev.val : null, netIncome: ni ? ni.val : null, operatingMargin: null, fcf: null };
    if (sector !== 'bank') {
      const op = annualValue(companyfacts, TAGS.operatingIncome, end);
      if (op && rev && rev.val > 0) y.operatingMargin = op.val / rev.val;
      const pt = annualValue(companyfacts, TAGS.pretax, end);
      if (pt && rev && rev.val > 0) y.pretaxMargin = pt.val / rev.val;
      const cfo = annualValue(companyfacts, TAGS.cfo, end);
      let capex = null;
      if (sector === 'reit') {
        const parts = TAGS.reitCapex.map(t => annualValue(companyfacts, [t], end)).filter(Boolean);
        if (parts.length) capex = parts.reduce((s, p) => s + p.val, 0);
      }
      if (capex === null) { const c = annualValue(companyfacts, TAGS.capex, end); if (c) capex = c.val; }
      if (cfo && capex !== null) y.fcf = cfo.val - capex;
    } else if (ni && rev && rev.val > 0) {
      y.netMargin = ni.val / rev.val;
    }
    return y;
  });
  // Two fiscal years ending in the same calendar year (a changed year end) would share a
  // label; mark them with the month instead.
  const labels = years.map(y => y.label);
  years.forEach(y => { if (labels.filter(l => l === y.label).length > 1) y.label = fmtDate(y.end).split(' ').slice(1).join(' '); });
  const withRev = years.filter(y => y.revenue !== null && y.revenue > 0);
  const h = { years, figures: [] };
  if (withRev.length >= 3) {
    const first = withRev[0], last = withRev[withRev.length - 1];
    const span = daysBetween(first.end, last.end) / 365.25;
    const nYears = Math.round(span);
    if (last === years[years.length - 1] && nYears >= 2) {
      h.cagr = Math.pow(last.revenue / first.revenue, 1 / span) - 1;
      h.cagrYears = nYears;
      h.firstLabel = first.label; h.lastLabel = last.label;
      h.figures.push({ name: `Revenue growth a year, ${first.label} to ${last.label}`, value: fmtSigned(fmtPct(h.cagr)) });
      h.figures.push({ name: `Revenue in ${first.label}`, value: fmtUsd(first.revenue) });
    }
  }
  const om = years.filter(y => y.operatingMargin !== null);
  if (om.length >= 3) {
    h.figures.push({ name: `Operating margin in ${om[0].label}`, value: fmtPct(om[0].operatingMargin) });
    const lo = om.reduce((a, b) => (b.operatingMargin < a.operatingMargin ? b : a)), hi = om.reduce((a, b) => (b.operatingMargin > a.operatingMargin ? b : a));
    h.figures.push({ name: `Lowest operating margin of the ${om.length} years (${lo.label})`, value: fmtPct(lo.operatingMargin) });
    h.figures.push({ name: `Highest operating margin of the ${om.length} years (${hi.label})`, value: fmtPct(hi.operatingMargin) });
  }
  const f = years.filter(y => y.fcf !== null);
  if (f.length >= 3) {
    const neg = f.filter(y => y.fcf < 0).length;
    h.fcfYears = f.length; h.fcfNegative = neg;
  }
  return h;
}

// Every display string the narrative is allowed to use, with a short name.
function allowedFigures(report) {
  const out = [];
  for (const s of report.sections) for (const m of s.metrics) {
    if (m.value !== null) out.push({ name: m.label, value: m.display, ...(m.priorDisplay ? { prior_year: m.priorDisplay } : {}), ...(m.changeDisplay ? { change: m.changeDisplay } : {}) });
    else out.push({ name: m.label, value: m.display, ...(m.why ? { why: m.why } : {}) });
  }
  if (report.history) for (const f of report.history.figures) out.push(f);
  return out;
}

module.exports = { buildReport, allowedFigures, factsForFiling, chooseFiling, debtAt, makeReader, sectorOf, fmtUsd, fmtUsdShort, fmtPct, fmtX, fmtDate, ExplainerError, ALL_TAGS, TAGS, buildHistory };
