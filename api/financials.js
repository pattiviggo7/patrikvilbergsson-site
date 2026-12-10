// GET /api/financials?ticker=AAPL
// The computed figures for a company's latest 10-K, straight from SEC EDGAR. No model,
// no key. Cached at Vercel's edge for a day.
'use strict';
const { reportFor, sendError, canonical } = require('./_lib/handler');

module.exports = async function handler(req, res) {
  const raw = canonical(req, res, '/api/financials');
  if (raw === null) return;
  try {
    const report = await reportFor(raw);
    res.setHeader('Cache-Control', 'public, s-maxage=86400, stale-while-revalidate=604800');
    return res.status(200).json({ ok: true, ...report });
  } catch (e) { return sendError(res, e); }
};
