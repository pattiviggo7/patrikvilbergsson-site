// Fetching from SEC EDGAR, with in-memory caches so a warm function instance does not
// ask the SEC twice for the same company. The SEC's fair access policy asks for a
// descriptive User-Agent and at most 10 requests a second; this tool makes at most three
// requests per company, and Vercel's edge cache absorbs repeat visitors.
'use strict';
const { ALL_TAGS, ExplainerError } = require('./metrics');

// SEC asks automated clients to identify themselves. Set SEC_USER_AGENT in Vercel to a
// string with a contact email if you want one there; the default names the site only.
const UA = process.env.SEC_USER_AGENT || 'patrikvilbergsson.com financial statement explainer (https://patrikvilbergsson.com/explainer)';

const HOUR = 3600e3;
const tickerCache = { at: 0, map: null };
const companyCache = new Map(); // cik -> { at, data }
const MAX_COMPANIES = 200;

async function getJson(url, timeoutMs) {
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), timeoutMs || 8000);
  try {
    const r = await fetch(url, { signal: ctl.signal, headers: { 'User-Agent': UA, Accept: 'application/json' } });
    if (r.status === 404) return null;
    if (!r.ok) throw new ExplainerError('sec_unavailable', `SEC EDGAR answered ${r.status}. Please try again in a minute.`);
    return await r.json();
  } catch (e) {
    if (e instanceof ExplainerError) throw e;
    throw new ExplainerError('sec_unavailable', 'SEC EDGAR did not answer in time. Please try again in a minute.');
  } finally { clearTimeout(timer); }
}

// "brk.b" -> "BRK-B" (the SEC writes share classes with a hyphen).
function normaliseTicker(raw) {
  const t = String(raw || '').trim().toUpperCase().replace(/\./g, '-');
  if (!/^[A-Z][A-Z0-9-]{0,9}$/.test(t)) return null;
  return t;
}

// The SEC's ticker list (about 10,000 companies, roughly in order of market value). Loaded
// once a day per warm instance; shared by the ticker lookup and the company search.
async function tickerList() {
  if (!tickerCache.map || Date.now() - tickerCache.at > 24 * HOUR) {
    const j = await getJson('https://www.sec.gov/files/company_tickers.json', 10000);
    if (!j) throw new ExplainerError('sec_unavailable', 'Could not load the SEC ticker list.');
    const map = new Map(), list = [];
    for (const k of Object.keys(j)) {
      const t = String(j[k].ticker).toUpperCase();
      map.set(t, { cik: j[k].cik_str, title: j[k].title });
      list.push({ t, n: j[k].title, cik: j[k].cik_str });
    }
    tickerCache.map = map; tickerCache.list = list; tickerCache.at = Date.now();
  }
  return tickerCache;
}

async function resolveTicker(ticker) {
  const { map } = await tickerList();
  const hit = map.get(ticker);
  if (!hit) throw new ExplainerError('unknown_ticker', `${ticker} is not in the SEC's list of company tickers. US listed companies only; funds and most foreign listings are not included.`);
  return { ticker, cik: hit.cik, title: hit.title };
}

// Keep only what the engine reads, so a cached company costs kilobytes, not megabytes.
function trimFacts(cf) {
  const g = (cf.facts && cf.facts['us-gaap']) || {};
  const keep = {};
  for (const t of Object.keys(g)) if (ALL_TAGS.has(t)) keep[t] = { units: { USD: (g[t].units && g[t].units.USD) || [] } };
  const facts = {};
  for (const k of Object.keys(cf.facts || {})) facts[k] = {};
  facts['us-gaap'] = keep;
  return { cik: cf.cik, entityName: cf.entityName, facts };
}
function trimSubmissions(s) {
  // Big banks file thousands of prospectus supplements a year, so their 10-K can sit far
  // down the list: keep every annual report and foreign annual form, plus the latest 400.
  const r = (s.filings && s.filings.recent) || {};
  const ANNUAL = new Set(['10-K', '10-KT', '10-K/A', '10-KT/A', '20-F', '40-F', '20-F/A']);
  const idx = (r.form || []).map((f, i) => i).filter(i => i < 400 || ANNUAL.has(r.form[i]));
  const pick = k => idx.map(i => (r[k] || [])[i]);
  return { cik: s.cik, name: s.name, sic: s.sic, sicDescription: s.sicDescription, tickers: s.tickers, fiscalYearEnd: s.fiscalYearEnd,
    filings: { recent: { form: pick('form'), accessionNumber: pick('accessionNumber'), filingDate: pick('filingDate'), reportDate: pick('reportDate'), primaryDocument: pick('primaryDocument'), items: pick('items') } } };
}

async function loadCompany(cik) {
  const c = companyCache.get(cik);
  if (c && Date.now() - c.at < 6 * HOUR) return c.data;
  const id = String(cik).padStart(10, '0');
  const [facts, subs] = await Promise.all([
    getJson(`https://data.sec.gov/api/xbrl/companyfacts/CIK${id}.json`, 12000),
    getJson(`https://data.sec.gov/submissions/CIK${id}.json`, 8000)
  ]);
  if (!subs) throw new ExplainerError('unknown_ticker', 'The SEC has no filing history for this company.');
  if (!facts) throw new ExplainerError('no_usgaap', 'The SEC has no structured financial data for this company (it may be a fund, a trust or a very recent listing).');
  const data = { companyfacts: trimFacts(facts), submissions: trimSubmissions(subs) };
  if (companyCache.size >= MAX_COMPANIES) companyCache.delete(companyCache.keys().next().value);
  companyCache.set(cik, { at: Date.now(), data });
  return data;
}

module.exports = { normaliseTicker, tickerList, resolveTicker, loadCompany, trimFacts, trimSubmissions, UA };
