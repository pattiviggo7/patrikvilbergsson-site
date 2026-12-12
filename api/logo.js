// GET /api/logo?t=TGT
// The company's logo (its website icon) for the explainer's popular companies, fetched once
// from Google's public favicon service (DuckDuckGo's as a fallback), then cached at Vercel's
// edge for 30 days so visitors never wait on a third party. No key. Unknown tickers and
// missing icons answer 404, and the page shows an initials circle instead.
'use strict';
const { DOMAINS } = require('./_lib/domains');

async function fetchImage(url) {
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), 4000);
  try {
    const r = await fetch(url, { signal: ctl.signal, headers: { 'User-Agent': 'patrikvilbergsson.com explainer' } });
    const type = r.headers.get('content-type') || '';
    if (!r.ok || !type.startsWith('image/')) return null;
    const buf = Buffer.from(await r.arrayBuffer());
    if (buf.length < 200) return null; // blank or placeholder
    return { type, buf };
  } catch (e) { return null; } finally { clearTimeout(timer); }
}

module.exports = async function handler(req, res) {
  const t = String((req.query && req.query.t) || '').toUpperCase();
  const domain = DOMAINS[t];
  if (!domain) { res.setHeader('Cache-Control', 'public, s-maxage=86400'); return res.status(404).end(); }
  const img = await fetchImage(`https://www.google.com/s2/favicons?domain=${domain}&sz=128`)
    || await fetchImage(`https://icons.duckduckgo.com/ip3/${domain}.ico`);
  if (!img) { res.setHeader('Cache-Control', 'public, s-maxage=3600'); return res.status(404).end(); }
  res.setHeader('Content-Type', img.type);
  res.setHeader('Cache-Control', 'public, max-age=86400, s-maxage=2592000, stale-while-revalidate=2592000');
  return res.status(200).send(img.buf);
};
