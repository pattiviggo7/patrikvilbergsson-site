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
// survives a new deployment. Each copy also remembers its own counts, so a cache that is
// slow or down does not open the door.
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

// The cache cannot add one to a number in a single step, so two copies that count at the same
// moment would both write "7". Instead each of a visitor's 10 questions is a numbered place: a
// question writes its own ticket on a free place, waits a moment, and has the place only if its
// ticket is still there. Of many written at once, one is
// left. The cache can lag a moment, so a large burst can still let some extra through, once.
const SETTLE = 150;
function dailyLimiter(capEnv, defaultCap, perVisitor) {
  const mine = new Map();      // this copy's own view: key -> { id or n, until }
  let settle = SETTLE;
  const live = r => (r && r.until > Date.now() ? r : null);
  async function read(key) {
    try { return live(await within(sharedCache().get(key), 800)); }
    catch (e) { console.warn('chat limit: shared count not read:', e.message); return null; }
  }
  async function write(key, r) {
    mine.delete(key); mine.set(key, r);
    try { await within(sharedCache().set(key, r, { ttl: Math.max(1, Math.ceil((r.until - Date.now()) / 1000)) }), 800); }
    catch (e) { console.warn('chat limit: shared count not saved:', e.message); }
  }
  async function allow(ip) {
    const who = 'v:' + crypto.createHmac('sha256', process.env.ANTHROPIC_API_KEY || 'local').update(network(ip)).digest('hex').slice(0, 32);
    const all = 'all:' + new Date().toISOString().slice(0, 10), id = crypto.randomUUID();
    const places = Array.from({ length: perVisitor }, (_, i) => `${who}:${i}`);
    const total = async () => Math.max((await read(all) || { n: 0 }).n, (live(mine.get(all)) || { n: 0 }).n);
    const [n, ...seen] = await Promise.all([total(), ...places.map(read)]);
    // A visitor's places all open again together, 24 hours after the first question.
    const taken = i => live(mine.get(places[i])) || seen[i];
    const until = Math.min(...places.map((_, i) => (taken(i) || { until: Infinity }).until), Date.now() + DAY);
    if (mine.size > 20000) for (const [k, r] of mine) if (r.until <= Date.now() || mine.size > 20000) mine.delete(k);
    let lost = false;
    for (let i = 0; i < perVisitor; i++) {
      if (taken(i)) continue;
      // After losing a place the first look is out of date: look again, so as not to write
      // over a place that someone else has already won.
      const won = lost && await read(places[i]);
      if (won) { mine.set(places[i], won); continue; }
      if (n >= Number(process.env[capEnv] || defaultCap)) return { ok: false, reason: 'daily_cap' };
      await write(places[i], { id, until });
      await new Promise(r => setTimeout(r, settle));
      const now = await read(places[i]);
      if (now && now.id !== id) { mine.set(places[i], now); lost = true; continue; }
      await write(all, { n: await total() + 1, until: Date.now() + DAY });
      return { ok: true };
    }
    return { ok: false, reason: 'rate_limited' };
  }
  return { allow, _reset: () => mine.clear(), _useCache: (c, wait = 1) => { shared = c; settle = c ? wait : SETTLE; } };
}
const chat = dailyLimiter('CHAT_DAILY_CAP', process.env.VERCEL_ENV === 'preview' ? 500 : 60, CHAT_PER_VISITOR);

function clientIp(req) {
  const f = req.headers['x-forwarded-for'];
  return (Array.isArray(f) ? f[0] : String(f || '')).split(',')[0].trim() || req.headers['x-real-ip'] || 'unknown';
}

module.exports = { allow: explain.allow, clientIp, network, CHAT_PER_VISITOR, news, chat, _reset: explain._reset };
