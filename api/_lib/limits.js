// Cost guards for the Claude call. Three layers:
//  1. Vercel's edge cache keeps each ticker's answer for a day, so the model runs at most
//     once a day per company however many people look it up (see Cache-Control below).
//  2. Per visitor: at most 6 new explanations per 10 minutes per IP address.
//  3. Per instance: at most EXPLAINER_DAILY_CAP model calls a day (default 150), and
//     NEWS_DAILY_CAP headline searches a day (default 100) for api/news.js, and CHAT_DAILY_CAP
//     answers a day (default 60, 200 on previews for the test run) for api/chat.js.
// Past a limit the visitor still gets the figures and the rule-based read, never an error.
// The hard ceiling is the monthly spend limit set on the API key in the Claude Console.
'use strict';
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
const chat = limiter('CHAT_DAILY_CAP', process.env.VERCEL_ENV === 'preview' ? 200 : 60, 10);

function clientIp(req) {
  const f = req.headers['x-forwarded-for'];
  return (Array.isArray(f) ? f[0] : String(f || '')).split(',')[0].trim() || req.headers['x-real-ip'] || 'unknown';
}

module.exports = { allow: explain.allow, clientIp, news, chat, _reset: explain._reset };
