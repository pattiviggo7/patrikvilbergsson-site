// Latest Eversource (NYSE: ES) share price for the live check on eversource.html.
// A Vercel serverless function: free public quote endpoints, no API key, no account.
// The answer is cached at Vercel's edge for 15 minutes, so the sources see at most a few
// requests an hour however many people visit. If every source fails the page keeps the
// memo's own price (3 Dec 2026) and says so.
const SOURCES = [
  async function yahoo(signal) {
    const r = await fetch('https://query1.finance.yahoo.com/v8/finance/chart/ES?range=5d&interval=1d', {
      signal, headers: { 'User-Agent': 'Mozilla/5.0 (portfolio site price check)', Accept: 'application/json' }
    });
    if (!r.ok) throw new Error('yahoo ' + r.status);
    const meta = (await r.json()).chart.result[0].meta;
    return { price: meta.regularMarketPrice, asOf: new Date(meta.regularMarketTime * 1000).toISOString(), source: 'Yahoo Finance' };
  },
  async function stooq(signal) {
    const r = await fetch('https://stooq.com/q/l/?s=es.us&f=sd2t2c&h&e=csv', { signal });
    if (!r.ok) throw new Error('stooq ' + r.status);
    const row = (await r.text()).trim().split('\n')[1].split(',');   // Symbol,Date,Time,Close
    // Stooq's time column is Warsaw time, so keep only the trading date and call it a close.
    return { price: parseFloat(row[3]), asOf: row[1] + 'T12:00:00Z', dateOnly: true, source: 'Stooq' };
  }
];

module.exports = async function handler(req, res) {
  for (const get of SOURCES) {
    const ctl = new AbortController();
    const timer = setTimeout(() => ctl.abort(), 4000);
    try {
      const q = await get(ctl.signal);
      // Sanity bounds: anything outside them is a bad read, not a price.
      if (q.price > 10 && q.price < 500 && !isNaN(Date.parse(q.asOf))) {
        res.setHeader('Cache-Control', 'public, s-maxage=900, stale-while-revalidate=86400');
        return res.status(200).json({ ticker: 'ES', price: Math.round(q.price * 100) / 100, asOf: q.asOf, dateOnly: !!q.dateOnly, source: q.source });
      }
    } catch (e) { /* try the next source */ } finally { clearTimeout(timer); }
  }
  res.setHeader('Cache-Control', 'public, s-maxage=60');
  return res.status(502).json({ error: 'No price source answered' });
};
