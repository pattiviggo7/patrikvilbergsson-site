// GET /api/news?ticker=NVDA
// A few recent press headlines for one company, found with Claude's web search tool (see
// _lib/news.js). Separate from the number-checked read. Cached at Vercel's edge for a day
// per company; with no key, past a limit or on any failure it returns an empty list and the
// page hides the section.
'use strict';
const { canonical } = require('./_lib/handler');
const { normaliseTicker, resolveTicker } = require('./_lib/edgar');
const { displayName } = require('./_lib/narrative');
const { claudeHeadlines } = require('./_lib/news');
const limits = require('./_lib/limits');

function apiKey(raw) {
  if (!raw) return '';
  const m = String(raw).match(/sk-ant-[A-Za-z0-9_-]+/);
  return m ? m[0] : String(raw).trim();
}

module.exports = async function handler(req, res) {
  const raw = canonical(req, res, '/api/news');
  if (raw === null) return;
  const ticker = normaliseTicker(raw);
  const empty = (reason, cache) => { res.setHeader('Cache-Control', cache); return res.status(200).json({ ok: true, ticker, items: [], reason }); };
  if (!ticker) return empty('bad_ticker', 'public, s-maxage=3600');
  let hit;
  try { hit = await resolveTicker(ticker); } catch (e) { return empty(e && e.code === 'unknown_ticker' ? 'unknown_ticker' : 'sec_unavailable', 'public, s-maxage=600'); }

  const key = apiKey(process.env.ANTHROPIC_API_KEY);
  if (!key || process.env.EXPLAINER_AI === 'off' || process.env.NEWS_AI === 'off') return empty('ai_off', 'public, s-maxage=3600');
  const preview = process.env.VERCEL_ENV === 'preview';
  const gate = limits.news.allow(preview ? `preview-${Date.now()}-${Math.random()}` : limits.clientIp(req));
  if (!gate.ok) return empty(gate.reason, 'public, s-maxage=600');

  try {
    const out = await claudeHeadlines({ name: displayName(hit.title || ticker), ticker }, key);
    if (out.problems.length) console.warn('news: dropped', ticker, out.problems);
    // An empty answer is retried sooner than a full one.
    res.setHeader('Cache-Control', out.items.length ? 'public, s-maxage=86400, stale-while-revalidate=172800' : 'public, s-maxage=3600');
    return res.status(200).json({ ok: true, ticker, items: out.items, source: 'claude_web_search', model: out.model, ...(preview ? { dropped: out.problems, searches: out.searches, debug: out.debug } : {}) });
  } catch (e) {
    console.warn('news: failed', ticker, e && e.message);
    return empty('model_error', 'public, s-maxage=600');
  }
};
