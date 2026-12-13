// Shared request handling for /api/financials and /api/explain.
'use strict';
const { buildReport, ExplainerError } = require('./metrics');
const { displayName } = require('./narrative');
const { normaliseTicker, resolveTicker, loadCompany } = require('./edgar');
const { recentEvents } = require('./events');

const MESSAGES = {
  bad_ticker: 'Enter a US stock ticker, such as AAPL or JPM.'
};

async function reportFor(rawTicker) {
  const ticker = normaliseTicker(rawTicker);
  if (!ticker) throw new ExplainerError('bad_ticker', MESSAGES.bad_ticker);
  const hit = await resolveTicker(ticker);
  const data = await loadCompany(hit.cik);
  const report = buildReport(data.companyfacts, data.submissions);
  report.company.ticker = ticker;
  report.company.displayName = displayName(report.company.name);
  report.events = recentEvents(data.submissions);
  return report;
}

function sendError(res, e) {
  const known = e instanceof ExplainerError;
  const status = !known ? 500 : (e.code === 'sec_unavailable' ? 503 : (e.code === 'bad_ticker' || e.code === 'unknown_ticker' ? 404 : 422));
  // Unknown tickers and unsupported companies are cached briefly; outages are not.
  res.setHeader('Cache-Control', status === 503 || status === 500 ? 'no-store' : 'public, s-maxage=3600');
  return res.status(status).json({ ok: false, code: known ? e.code : 'internal', error: known ? e.message : 'Something went wrong while reading the filing.' });
}

// One canonical URL per ticker keeps the edge cache effective (aapl, AAPL and brk.b all
// map to one entry).
function canonical(req, res, path) {
  const raw = (req.query && req.query.ticker) || '';
  const t = normaliseTicker(raw);
  if (t && t !== raw) { res.setHeader('Cache-Control', 'public, s-maxage=86400'); res.redirect(308, `${path}?ticker=${encodeURIComponent(t)}`); return null; }
  return raw;
}

module.exports = { reportFor, sendError, canonical };
