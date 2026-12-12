// GET /api/logo?t=TGT
// The company's logo (its website icon) for the explainer's popular companies, fetched once
// and then cached at Vercel's edge for 30 days so visitors never wait on a third party.
// Sources, sharpest first: the company's own apple-touch-icon (usually 180px), Google's public
// favicon service, DuckDuckGo's. The largest image found wins. No key. Unknown tickers and
// missing icons answer 404, and the page shows an initials circle instead.
'use strict';
const { DOMAINS } = require('./_lib/domains');

async function fetchImage(url) {
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), 3000);
  try {
    const r = await fetch(url, { signal: ctl.signal, headers: { 'User-Agent': 'Mozilla/5.0 (compatible; patrikvilbergsson.com explainer)' }, redirect: 'follow' });
    const type = r.headers.get('content-type') || '';
    if (!r.ok || !type.startsWith('image/')) return null;
    const buf = Buffer.from(await r.arrayBuffer());
    if (buf.length < 200) return null; // blank or placeholder
    return { type, buf, width: pngWidth(buf) };
  } catch (e) { return null; } finally { clearTimeout(timer); }
}

// Width of a PNG from its header; 0 when unknown (ICO, JPEG, SVG).
function pngWidth(b) {
  return b.length > 24 && b[0] === 0x89 && b[1] === 0x50 ? b.readUInt32BE(16) : 0;
}

async function bestIcon(domain) {
  const touch = await Promise.all([`https://www.${domain}/apple-touch-icon.png`, `https://${domain}/apple-touch-icon.png`].map(fetchImage));
  const sharp = touch.filter(x => x && x.width >= 96).sort((a, b) => b.width - a.width)[0];
  if (sharp) return sharp;
  const g = await fetchImage(`https://www.google.com/s2/favicons?domain=${domain}&sz=128`);
  const pool = touch.concat([g]).filter(Boolean).sort((a, b) => b.width - a.width);
  return pool[0] || await fetchImage(`https://icons.duckduckgo.com/ip3/${domain}.ico`);
}

module.exports = async function handler(req, res) {
  const t = String((req.query && req.query.t) || '').toUpperCase();
  const domain = DOMAINS[t];
  if (!domain) { res.setHeader('Cache-Control', 'public, s-maxage=86400'); return res.status(404).end(); }
  const img = await bestIcon(domain);
  if (!img) { res.setHeader('Cache-Control', 'public, s-maxage=3600'); return res.status(404).end(); }
  res.setHeader('Content-Type', img.type);
  res.setHeader('Cache-Control', 'public, max-age=86400, s-maxage=2592000, stale-while-revalidate=2592000');
  return res.status(200).send(img.buf);
};
