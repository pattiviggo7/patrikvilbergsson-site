// The plain-English read. Claude writes it from the computed figures only; this file
// then checks every number in the text against those figures and rejects the text if
// any number is new, so the model cannot introduce a figure of its own. When there is
// no API key, the daily cap is reached, or a check fails, a rule-based read written from
// the same figures is used instead, so the page always has a correct read.
'use strict';
const { allowedFigures } = require('./metrics');

const MODEL = process.env.EXPLAINER_MODEL || 'claude-opus-5-5';

const SYSTEM = `You explain a US public company's latest annual financial statements to a curious visitor who is not a finance professional (a recruiter, a student, a journalist).

You receive JSON with the company, the fiscal period, its sector, a list of figures (each with a value, often a prior year value and a change), notes and warnings. Every figure was computed in code from the company's own SEC filing. Your job is to explain what they say about three things: profitability, cash flow and debt.

Rules, all of them strict:
1. Use only numbers that appear in the figures list, written exactly as they appear there (for example "$478.8 billion", "48.8%", "+1.9 pts", "2.7x"). Never calculate, round, convert or combine numbers yourself, and never bring in numbers you know from elsewhere (share prices, market values, analyst estimates, other years). Do not restate a percentage another way (no "46 cents of every dollar", "nearly half", "one in five" or "nearly doubled"; quote the figure instead). Write small counts in words ("two", "three"). Do not write form numbers such as 10-K; say "annual report". When a verb already gives the direction, drop the sign: "fell 9.4%", not "fell -9.4%".
2. A figure shown as n/a or n/m has no value: say briefly why if the figure gives a reason, and do not guess one.
3. Explain what each ratio you use means in plain words the first time, in a few words ("operating margin, the share of revenue left after running the business").
4. Use the notes for sector context. A utility, a REIT or a bank is judged differently from a software company; say so where it matters. If there are warnings, mention the relevant one in the section it affects.
5. Be balanced and factual. No investment advice: never say whether to buy, sell or hold the stock, never call it cheap, expensive, undervalued or overvalued, and never mention the share price or valuation.
6. Call goods a company holds for sale "inventory", never "stock", so it cannot be confused with shares.
7. Style: short, clear sentences. No dashes used as punctuation (no em dashes or spaced hyphens); use commas, colons or full stops. No bullet characters inside strings. No hype words.

Return JSON with:
- headline: one sentence, at most 35 words, the single most important thing these statements say.
- profitability: 2 to 4 sentences.
- cash_flow: 2 to 4 sentences. For a bank, write about the cash returned to shareholders instead, and say why cash flow is not used for banks.
- balance_sheet: 2 to 4 sentences on debt and the balance sheet.
- watch: 2 or 3 short items (each one sentence) a careful reader would want to check next, drawn only from these figures, notes and warnings.`;

const SCHEMA = {
  type: 'object',
  additionalProperties: false,
  required: ['headline', 'profitability', 'cash_flow', 'balance_sheet', 'watch'],
  properties: {
    headline: { type: 'string' },
    profitability: { type: 'string' },
    cash_flow: { type: 'string' },
    balance_sheet: { type: 'string' },
    watch: { type: 'array', items: { type: 'string' } }
  }
};

function payloadFor(report) {
  return {
    company: displayName(report.company.name),
    ticker: report.company.tickers[0] || null,
    industry: report.company.sicDescription,
    sector_treatment: report.company.sector,
    period: report.filing.periodLabel,
    prior_period: report.filing.priorLabel,
    figures: allowedFigures(report),
    notes: report.notes,
    warnings: report.warnings
  };
}

// ---------------------------------------------------------------------------------
// The number check
// ---------------------------------------------------------------------------------
const UNIT_WORDS = { trillion: 'trillion', billion: 'billion', million: 'million', '%': '%', percent: '%', x: 'x', times: 'x', pts: 'pts', points: 'pts', point: 'pts', 'percentage points': 'pts', 'percentage point': 'pts' };
const NUM_RE = /(?<![A-Za-z\d.,])(\$)?(\d[\d,]*(?:\.\d+)?)(?:\s*(trillion|billion|million|percentage points?|percent|points?|pts|times|%|x\b))?/gi;

function tokensOf(text) {
  const out = [];
  let m;
  // Names that contain a digit are not figures: "Tier 1 capital", "CET1" (handled by the lookbehind).
  text = String(text).replace(/\bTier [12]\b/gi, 'Tier');
  NUM_RE.lastIndex = 0;
  while ((m = NUM_RE.exec(text))) {
    const n = m[2].replace(/,/g, '');
    const unitRaw = (m[3] || '').toLowerCase();
    const unit = unitRaw ? UNIT_WORDS[unitRaw] || unitRaw : (m[1] ? 'usd' : 'bare');
    out.push({ raw: m[0], key: `${Number(n)}|${unit}` });
  }
  return out;
}

function allowedKeys(report) {
  const keys = new Set();
  const addText = s => { if (s) for (const t of tokensOf(String(s))) keys.add(t.key); };
  for (const s of report.sections) for (const m of s.metrics) {
    addText(m.display); addText(m.priorDisplay); addText(m.changeDisplay);
  }
  if (report.history) {
    for (const f of report.history.figures) addText(f.value);
    for (const y of report.history.years) { keys.add(`${Number(y.end.slice(0, 4))}|bare`); addText(y.label); }
  }
  // Dates of the period, the prior period and the filing ("31 December 2025").
  for (const iso of [report.filing.periodEnd, report.filing.priorEnd, report.filing.filed]) {
    if (!iso) continue;
    const [y, mo, d] = iso.split('-').map(Number);
    keys.add(`${y}|bare`); keys.add(`${d}|bare`); keys.add(`${mo}|bare`);
  }
  return keys;
}

const ADVICE_RE = /\b(?:(?:buy|sell|hold)(?:ing)? (?:the|this|its) (?:stock|shares)|undervalued|overvalued|price target|fair value|cheap stock|we recommend|recommend (?:buying|selling))\b/i;

function cleanText(s) {
  return String(s || '')
    .replace(/\s+[—–]\s+/g, ', ')
    .replace(/[—–]/g, ', ')
    .replace(/\s+-\s+/g, ', ')
    .replace(/\b10-K\b/g, 'annual report')
    // A falling verb already gives the direction: "fell -9.4%" reads as a double negative.
    .replace(/\b(fell|slipped|declined|dropped|decreased|shrank|slid|eased|contracted|cut|cutting|reduced|lowered|down)(\s+by)?\s+[-−](?=\$?\d)/gi, '$1$2 ')
    .replace(/\b(cut|cutting|reduced|lowered|trimmed)(\s+[a-z ]{1,40}?\s+by)\s+[-−](?=\$?\d)/gi, '$1$2 ')
    .replace(/\s{2,}/g, ' ')
    .trim();
}

function validate(n, report) {
  const problems = [];
  if (!n || typeof n !== 'object') return { ok: false, problems: ['no output'] };
  const keys = allowedKeys(report);
  const fields = ['headline', 'profitability', 'cash_flow', 'balance_sheet'];
  for (const f of fields) if (typeof n[f] !== 'string' || n[f].length < 20) problems.push(`${f} is missing or too short`);
  if (!Array.isArray(n.watch) || n.watch.length < 1 || n.watch.length > 4) problems.push('watch list must have 1 to 4 items');
  const texts = fields.map(f => n[f] || '').concat(Array.isArray(n.watch) ? n.watch : []);
  for (const t of texts) {
    for (const tok of tokensOf(t)) if (!keys.has(tok.key)) problems.push(`number not in the computed figures: "${tok.raw.trim()}"`);
    if (ADVICE_RE.test(t)) problems.push('reads as investment advice');
    if (t.length > 900) problems.push('a section is too long');
  }
  return { ok: problems.length === 0, problems };
}

// ---------------------------------------------------------------------------------
// Claude
// ---------------------------------------------------------------------------------
function anthropicClient(apiKey) {
  const mod = require('@anthropic-ai/sdk');
  const Anthropic = mod.default || mod;
  return { Anthropic, client: new Anthropic({ apiKey, maxRetries: 1, timeout: 45000 }) };
}

async function claudeNarrative(report, apiKey) {
  const { Anthropic, client } = anthropicClient(apiKey);
  const base = {
    model: MODEL,
    max_tokens: 8000,
    system: SYSTEM,
    output_config: { effort: 'medium', format: { type: 'json_schema', schema: SCHEMA } },
    messages: [{ role: 'user', content: JSON.stringify(payloadFor(report)) }]
  };
  let resp;
  try {
    // Server-side fallback: if the model declines (rare, for safety classifiers), the API
    // reruns the request on a fallback model inside the same call.
    resp = await client.beta.messages.create({ ...base, betas: ['server-side-fallback-2026-07-01'], fallbacks: 'default' });
  } catch (e) {
    if (e instanceof Anthropic.BadRequestError) resp = await client.messages.create(base);
    else throw e;
  }
  if (resp.stop_reason === 'refusal') throw new Error('model declined');
  if (resp.stop_reason === 'max_tokens') throw new Error('output cut off');
  const text = resp.content.filter(b => b.type === 'text').map(b => b.text).join('');
  let parsed;
  try { parsed = JSON.parse(text); } catch (e) { throw new Error('output was not valid JSON'); }
  const out = {
    headline: cleanText(parsed.headline), profitability: cleanText(parsed.profitability),
    cash_flow: cleanText(parsed.cash_flow), balance_sheet: cleanText(parsed.balance_sheet),
    watch: (parsed.watch || []).map(cleanText).filter(Boolean)
  };
  return { narrative: out, model: resp.model, usage: resp.usage ? { input: resp.usage.input_tokens, output: resp.usage.output_tokens } : null };
}

// ---------------------------------------------------------------------------------
// The rule-based read (no model): same figures, fixed sentences.
// ---------------------------------------------------------------------------------
// "+10.7%" without the sign, exactly as the history figure is displayed.
function fmtPctPlain(v) { return (Math.round(v * 1000) / 10).toFixed(1) + '%'; }

function rulesNarrative(report) {
  const M = {};
  for (const s of report.sections) for (const m of s.metrics) M[m.key] = m;
  const has = k => M[k] && M[k].value !== null;
  const d = k => M[k].display;
  const name = shortName(report.company.name);
  const sector = report.company.sector;
  const up = k => M[k] && M[k].value > 0;

  // Profitability
  const p = [];
  if (has('revenue')) {
    let s = `${name} reported revenue of ${d('revenue')} for the ${report.filing.periodLabel}`;
    if (has('revenueGrowth')) s += M.revenueGrowth.value >= 0 ? `, up ${d('revenueGrowth')} on the year before` : `, down ${M.revenueGrowth.display.replace('-', '')} on the year before`;
    p.push(s + '.');
  }
  if (sector === 'bank') {
    if (has('efficiency')) p.push(`Its efficiency ratio, running costs as a share of revenue, was ${d('efficiency')} (lower is better).`);
    if (has('provisionShare')) p.push(`Money set aside for loans that may go bad took ${d('provisionShare')} of revenue.`);
  } else {
    if (has('grossMargin')) p.push(`Its gross margin, the share of revenue left after the direct cost of what it sells, was ${d('grossMargin')}.`);
    if (!has('operatingMargin') && has('pretaxMargin')) p.push(`It does not report an operating income line, so the pre-tax margin, profit before tax as a share of revenue, is the closest measure: ${d('pretaxMargin')}.`);
    if (has('operatingMargin')) p.push(`After running the business it kept an operating margin of ${d('operatingMargin')}${M.operatingMargin.changeDisplay ? ` (${M.operatingMargin.changeDisplay} on the year before)` : ''}.`);
  }
  if (has('netIncome') && has('netMargin')) p.push(M.netIncome.value >= 0 ? `Net income was ${d('netIncome')}, a net margin of ${d('netMargin')}.` : `It made a net loss of ${d('netIncome').replace('-', '')}.`);
  const h = report.history;
  if (h && h.cagr !== undefined) {
    const yrs = h.cagrYears === 1 ? 'year' : `${['zero', 'one', 'two', 'three', 'four', 'five', 'six'][h.cagrYears] || h.cagrYears} years`;
    p.push(h.cagr >= 0
      ? `Over the ${yrs} from ${h.firstLabel} to ${h.lastLabel}, revenue grew ${fmtPctPlain(h.cagr)} a year on average.`
      : `Over the ${yrs} from ${h.firstLabel} to ${h.lastLabel}, revenue shrank ${fmtPctPlain(-h.cagr)} a year on average.`);
  }
  if (M.roe && M.roe.status === 'nm') p.push('Return on equity is not meaningful here because shareholders\' equity is negative or close to it.');
  else if (has('roe')) p.push(`Return on equity, profit as a share of the money shareholders have in the business, was ${d('roe')}.`);

  // Cash flow
  const c = [];
  if (sector === 'bank') {
    c.push('Cash flow is not a useful lens for a bank, because lending and deposits run through it.');
    if (has('payout')) c.push(`It returned ${d('payout')} to shareholders through dividends and buybacks${has('payoutRatio') ? `, ${d('payoutRatio')} of net income` : ''}.`);
  } else {
    if (has('cfo')) c.push(`Operations brought in ${d('cfo')} of cash${has('capex') ? ` and the company spent ${d('capex')} on property and equipment` : ''}.`);
    if (has('fcf')) c.push(M.fcf.value >= 0
      ? `That left free cash flow of ${d('fcf')}${has('fcfMargin') ? `, or ${d('fcfMargin')} of revenue` : ''}.`
      : `Spending was larger than the cash operations produced, so free cash flow was negative at ${d('fcf')}${sector === 'utility' ? ', which is normal for a utility building out its network' : ''}.`);
    if (has('fcfConversion')) c.push(`Free cash flow was ${d('fcfConversion')} of net income${M.fcfConversion.value >= 1 ? ', so reported profit is backed by cash' : ''}.`);
    if (has('sbcShare') && M.sbcShare.value >= 0.05) c.push(`Stock-based pay was ${d('sbcShare')} of revenue: it does not use cash, but it is a real cost to shareholders through dilution.`);
    if (has('payout') && has('payoutShare')) c.push(`Dividends and buybacks took ${d('payout')}, ${d('payoutShare')} of free cash flow.`);
  }

  // Balance sheet
  const b = [];
  if (sector === 'bank') {
    if (has('equityToAssets')) b.push(`Shareholders' equity was ${d('equityToAssets')} of total assets of ${d('assets')}, the cushion that absorbs losses.`);
    if (has('loansToDeposits')) b.push(`Loans were ${d('loansToDeposits')} of deposits.`);
  } else {
    if (M.netDebt && M.netDebt.netCash && has('netDebt')) b.push(`It holds more cash and short-term investments (${d('liquid')}) than debt (${d('debt')}), a net cash position of ${d('netDebt')}.`);
    else if (has('debt') && has('netDebt')) b.push(`Debt was ${d('debt')} against ${d('liquid')} of cash and short-term investments, leaving net debt of ${d('netDebt')}.`);
    if (has('netDebtToEbitda')) b.push(`That is ${d('netDebtToEbitda')} EBITDA, roughly the years of operating earnings before depreciation it would take to repay it.`);
    if (has('interestCoverage')) b.push(`Operating profit covered interest ${d('interestCoverage')}.`);
    if (M.debtToEquity && M.debtToEquity.status === 'nm' && M.debtToEquity.why) b.push(M.debtToEquity.why);
  }
  if (!b.length) b.push('The filing does not tag enough balance sheet lines to say more about debt.');

  // Headline
  let headline;
  const growthWord = has('revenueGrowth') ? (M.revenueGrowth.value >= 0 ? `grew revenue ${d('revenueGrowth')} to ${d('revenue')}` : `saw revenue fall ${M.revenueGrowth.display.replace('-', '')} to ${d('revenue')}`) : (has('revenue') ? `reported revenue of ${d('revenue')}` : 'filed its annual report');
  if (sector === 'bank') headline = `${name} ${growthWord}${has('roe') ? ` and earned a ${d('roe')} return on equity` : ''}.`;
  else if (has('netIncome') && M.netIncome.value < 0) headline = `${name} ${growthWord} but made a net loss of ${d('netIncome').replace('-', '')}.`;
  else {
    let tail = '';
    if (M.netDebt && M.netDebt.netCash && has('netDebt')) tail = `, with net cash of ${d('netDebt')}`;
    else if (has('netDebtToEbitda')) tail = `, with net debt at ${d('netDebtToEbitda')} EBITDA`;
    headline = `${name} ${growthWord}${has('operatingMargin') ? ` at a ${d('operatingMargin')} operating margin` : has('pretaxMargin') ? ` at a ${d('pretaxMargin')} pre-tax margin` : ''}${tail}.`;
  }

  // What to check next
  const watch = [];
  for (const w of report.warnings) watch.push(w.split('. ')[0] + '.');
  if (M.debtToEquity && M.debtToEquity.status === 'nm') watch.push('Why shareholders\' equity is negative: usually buybacks, which makes equity based ratios unusable.');
  if (sector === 'utility') watch.push('How the gap between capital spending and operating cash is funded, and what regulators allow the company to earn on it.');
  if (sector === 'reit') watch.push('Funds from operations (FFO) in the company\'s own results, the measure REITs are usually judged on.');
  if (has('sbcShare') && M.sbcShare.value >= 0.1) watch.push('How much stock-based pay dilutes shareholders each year.');
  if (has('payoutShare') && M.payoutShare.value > 1) watch.push('Dividends and buybacks exceeded free cash flow, so check how the difference was funded.');
  if (watch.length < 2) watch.push('Whether the margins hold in the quarterly reports since this annual report.');
  if (watch.length < 2) watch.push('The debt maturity schedule in the notes to the financial statements.');

  return { headline, profitability: p.join(' '), cash_flow: c.join(' '), balance_sheet: b.join(' '), watch: watch.slice(0, 3) };
}

// "APPLE INC." -> "Apple"; "Walmart Inc." -> "Walmart".
// SEC names are often in capitals (EVERSOURCE ENERGY); show them in title case.
function displayName(n) {
  let s = String(n || '');
  if (s !== s.toUpperCase()) return s;
  s = s.toLowerCase().replace(/\b([a-z])/g, c => c.toUpperCase()).replace(/\bMc([a-z])/g, (m, c) => 'Mc' + c.toUpperCase());
  return s.replace(/\bJpmorgan\b/g, 'JPMorgan').replace(/\bMcDonalds\b/g, "McDonald's").replace(/\b(Inc|Co|Corp|Ltd)\b(?!\.)/g, '$1.').replace(/\bPlc\b/g, 'plc');
}

function shortName(n) {
  let s = String(n || 'The company').replace(/,?\s+(inc\.?|corp\.?|corporation|co\.?|company|plc|ltd\.?|& co\.?)$/i, '').replace(/,?\s+(inc\.?|corp\.?|co\.?)$/i, '');
  if (s === s.toUpperCase()) s = s.toLowerCase().replace(/\b([a-z])/g, c => c.toUpperCase()).replace(/\bMc([a-z])/g, (m, c) => 'Mc' + c.toUpperCase());
  s = s.replace(/\bJpmorgan\b/g, 'JPMorgan').replace(/\bMcDonalds\b/g, "McDonald's");
  return s.replace(/^The /, '');
}

module.exports = { claudeNarrative, rulesNarrative, validate, tokensOf, allowedKeys, cleanText, payloadFor, SYSTEM, SCHEMA, MODEL, shortName, displayName };
