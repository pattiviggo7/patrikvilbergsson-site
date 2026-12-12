// GET /api/search?q=appl
// Up to eight US listed companies whose name or ticker matches, from the SEC's public
// ticker list. No key, no model. Cached at Vercel's edge for a day per query; if the SEC
// list cannot be loaded the page still searches its own list of popular companies.
'use strict';
const { tickerList } = require('./_lib/edgar');
const { searchCompanies } = require('./_lib/search');
const { displayName } = require('./_lib/narrative');

module.exports = async function handler(req, res) {
  const q = String((req.query && req.query.q) || '').slice(0, 40);
  if (!q.trim()) { res.setHeader('Cache-Control', 'public, s-maxage=86400'); return res.status(200).json({ ok: true, results: [] }); }
  try {
    const { list } = await tickerList();
    const results = searchCompanies(list, q, 8).map(r => ({ t: r.t, n: displayName(r.n) }));
    res.setHeader('Cache-Control', 'public, s-maxage=86400, stale-while-revalidate=604800');
    return res.status(200).json({ ok: true, results });
  } catch (e) {
    res.setHeader('Cache-Control', 'no-store');
    return res.status(503).json({ ok: false, results: [] });
  }
};
