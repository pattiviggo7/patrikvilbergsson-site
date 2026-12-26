// Cost guards for the Claude call. Three layers:
//  1. Vercel's edge cache keeps each ticker's answer for a day, so the model runs at most
//     once a day per company however many people look it up (see Cache-Control below).
//  2. Per visitor: at most 6 new explanations per 10 minutes per IP address.
//     The chat is stricter, see dailyLimiter below.
//  3. Per instance: at most EXPLAINER_DAILY_CAP model calls a day (default 150), and
//     NEWS_DAILY_CAP headline searches a day (default 100) for api/news.js.
// Past a limit the visitor still gets the figures and the rule-based read, never an error.
// The hard ceiling is the monthly spend limit set on the API key in the Claude Console.
'use strict';
const crypto = require('crypto');
const WINDOW = 10 * 60e3;

// One limiter per feature, so the news headlines (api/news.js) have their own budget.
function limiter(capEnv, defaultCap, perIp) {
  const visitors = new Map();
  let day = '', calls = 0;
  function allow(ip) {
    const now = Date.now();
    const today = new Date().toISOString().slice(0, 10);
    if (today !== day) { day = today; calls = 0; }
    const cap = Number(process.env[capEnv] || defaultCap);
    if (calls >= cap) return { ok: false, reason: 'daily_cap' };
    const list = (visitors.get(ip) || []).filter(t => now - t < WINDOW);
    if (list.length >= perIp) { visitors.set(ip, list); return { ok: false, reason: 'rate_limited' }; }
    list.push(now); visitors.set(ip, list);
    if (visitors.size > 5000) visitors.delete(visitors.keys().next().value);
    calls++;
    return { ok: true };
  }
  return { allow, _reset: () => { visitors.clear(); day = ''; calls = 0; } };
}

const explain = limiter('EXPLAINER_DAILY_CAP', 150, 6);
const news = limiter('NEWS_DAILY_CAP', 100, 6);

// The chat: a visitor gets 10 questions, and the next ones 24 hours after the first. All
// visitors together get CHAT_DAILY_CAP answers a day (default 60, 500 on previews for the test
// run), which is what stops someone who keeps changing address.
// The counts sit in Vercel's Runtime Cache, which every copy of the function shares and which
// survives a new deployment. Each copy also remembers its own counts, so questions sent at the
// same moment, or a cache that is slow or down, do not open the door.
// An address is stored only as a keyed hash, for at most 24 hours.
const DAY = 24 * 3600e3, CHAT_PER_VISITOR = 10;
let shared = null;
function sharedCache() {
  if (!shared) shared = process.env.VERCEL ? require('@vercel/functions').getCache({ namespace: 'chat-limit' }) : { get: async () => null, set: async () => {} };
  return shared;
}
const within = (p, ms) => { let t; return Promise.race([p, new Promise((_, no) => { t = setTimeout(() => no(new Error('timeout')), ms); })]).finally(() => clearTimeout(t)); };

// One home connection owns a whole /64 of IPv6 addresses, so it counts as one visitor.
function network(ip) {
  const s = String(ip).toLowerCase();
  if (!s.includes(':') || s.includes('.')) return s.replace(/^::ffff:/, '');
  const [head, tail] = s.split('::');
  const a = head ? head.split(':') : [], b = tail ? tail.split(':') : [];
  const full = tail === undefined ? a : [...a, ...Array(Math.max(0, 8 - a.length - b.length)).fill('0'), ...b];
  return full.slice(0, 4).map(x => x.replace(/^0+(?=.)/, '')).join(':');
}

function dailyLimiter(capEnv, defaultCap, perVisitor) {
  const mine = new Map();      // key -> { n, until }
  const live = (r, now) => (r && r.n > 0 && r.until > now ? r : null);
  async function read(key) {
    try { return await within(sharedCache().get(key), 800); }
    catch (e) { console.warn('chat limit: shared count not read:', e.message); return null; }
  }
  // The higher of the shared count and this copy's own.
  const count = (key, seen, now) => [live(seen, now), live(mine.get(key), now)].filter(Boolean).sort((a, b) => b.n - a.n)[0];
  async function allow(ip) {
    const who = 'v:' + crypto.createHmac('sha256', process.env.ANTHROPIC_API_KEY || 'local').update(network(ip)).digest('hex').slice(0, 32);
    const all = 'all:' + new Date().toISOString().slice(0, 10);
    const [a, b] = await Promise.all([read(who), read(all)]);
    // From here to the end of the two mine.set calls nothing waits, so two questions
    // in the same copy cannot both take the last place.
    const now = Date.now();
    const v = count(who, a, now) || { n: 0, until: now + DAY }, t = count(all, b, now) || { n: 0, until: now + DAY };
    if (v.n >= perVisitor) return { ok: false, reason: 'rate_limited' };
    if (t.n >= Number(process.env[capEnv] || defaultCap)) return { ok: false, reason: 'daily_cap' };
    const next = [[who, { n: v.n + 1, until: v.until }], [all, { n: t.n + 1, until: t.until }]];
    if (mine.size > 5000) for (const [k, r] of mine) if (r.until <= now || mine.size > 5000) mine.delete(k);
    for (const [k, r] of next) { mine.delete(k); mine.set(k, r); }
    try { await within(Promise.all(next.map(([k, r]) => sharedCache().set(k, r, { ttl: Math.ceil((r.until - now) / 1000) }))), 800); }
    catch (e) { console.warn('chat limit: shared count not saved:', e.message); }
    return { ok: true };
  }
  return { allow, _reset: () => mine.clear(), _useCache: c => { shared = c; } };
}
const chat = dailyLimiter('CHAT_DAILY_CAP', process.env.VERCEL_ENV === 'preview' ? 500 : 60, CHAT_PER_VISITOR);

function clientIp(req) {
  const f = req.headers['x-forwarded-for'];
  return (Array.isArray(f) ? f[0] : String(f || '')).split(',')[0].trim() || req.headers['x-real-ip'] || 'unknown';
}

module.exports = { allow: explain.allow, clientIp, network, CHAT_PER_VISITOR, news, chat, _reset: explain._reset };
