// The chat assistant's endpoint (see _lib/chat.js for how an answer is made and checked).
//
// POST /api/chat  { question, page, history }   a typed question
// GET  /api/chat?starter=background             a ready made question, cached for a day at
// GET  /api/chat?starter=page&page=whoop        Vercel's edge so the common ones cost nothing
//
// The reply is newline separated JSON: any number of { type: 'status', text } lines while it
// works, then one { type: 'answer', text, sources, status, mode }. With no ANTHROPIC_API_KEY,
// past the site's daily total or when a reply fails its check, the answer is the best matching
// passage instead. A visitor past their own 10 questions gets a note with Patrik's email.
// Questions are never logged or stored.
'use strict';
const knowledge = require('./_lib/knowledge');
const chat = require('./_lib/chat');
const limits = require('./_lib/limits');

function apiKey(raw) {
  if (!raw) return '';
  const m = String(raw).match(/sk-ant-[A-Za-z0-9_-]+/);
  return m ? m[0] : String(raw).trim();
}

// Browsers send these headers and pages cannot forge them, so other sites cannot use this
// endpoint as their own chatbot from a visitor's browser.
function sameSite(req) {
  const h = req.headers || {};
  if (h['sec-fetch-site'] && h['sec-fetch-site'] !== 'same-origin') return false;
  if (!h.origin) return true;
  try { return new URL(h.origin).host === (h['x-forwarded-host'] || h.host); } catch (e) { return false; }
}

module.exports = async function handler(req, res) {
  const fail = (code, error) => { res.setHeader('Cache-Control', 'no-store'); return res.status(code).json({ ok: false, error }); };
  let kb;
  try { kb = knowledge.load(); } catch (e) { console.error(e.message); return fail(500, 'unavailable'); }

  let ask, starter = false;
  if (req.method === 'GET') {
    const q = req.query || {};
    if (!Object.prototype.hasOwnProperty.call(chat.STARTERS, q.starter)) return fail(400, 'unknown_starter');
    if (q.starter === 'page' ? !kb.bySlug.has(q.page) : q.page !== undefined) return fail(400, 'unknown_page');
    starter = true;
    ask = { question: chat.STARTERS[q.starter], page: q.starter === 'page' ? q.page : '', history: [] };
  } else if (req.method === 'POST') {
    if (!sameSite(req)) return fail(403, 'forbidden');
    let body;
    try { body = typeof req.body === 'string' ? JSON.parse(req.body) : req.body; } catch (e) { return fail(400, 'bad_request'); }
    ask = chat.readRequest(body, kb);
    if (ask.error) return fail(400, ask.error);
  } else { res.setHeader('Allow', 'GET, POST'); return fail(405, 'method'); }

  const preview = process.env.VERCEL_ENV === 'preview';   // behind Vercel's login, for test runs
  const key = apiKey(process.env.ANTHROPIC_API_KEY);
  // Test runs on the preview may compare models and effort levels. They skip the visitor limit
  // unless they ask for it: limit: true counts by address, limit: 'some name' as that visitor.
  const trial = {}, b = req.method === 'POST' && req.body && typeof req.body === 'object' ? req.body : {};
  if (preview && ['claude-haiku-5-5', 'claude-sonnet-5-6', 'claude-opus-5-6'].includes(b.model)) trial.model = b.model;
  if (preview && ['low', 'medium', 'high'].includes(b.effort)) trial.effort = b.effort;
  let reason = '';
  if (!key || process.env.CHAT_AI === 'off') reason = 'ai_off';
  else {
    const gate = await limits.chat.allow(!preview || b.limit === true ? limits.clientIp(req) : typeof b.limit === 'string' ? `test-${b.limit}` : `preview-${Date.now()}-${Math.random()}`);
    if (!gate.ok) reason = gate.reason;
  }

  res.setHeader('Content-Type', 'application/x-ndjson; charset=utf-8');
  res.setHeader('X-Accel-Buffering', 'no');
  let answer = null;
  // A typed question streams its progress. A starter is sent in one piece so it can be cached.
  const line = o => res.write(JSON.stringify(o) + '\n');
  if (!starter) { res.setHeader('Cache-Control', 'no-store'); if (!reason) line({ type: 'status', text: 'Searching the site' }); }
  if (!reason) {
    try { answer = await chat.claudeAnswer(kb, ask, { apiKey: key, ...trial, onStatus: starter ? null : text => line({ type: 'status', text }) }); }
    catch (e) {
      reason = e.problems ? 'check_failed' : 'model_error';
      // The question itself is never logged.
      console.warn('chat:', reason, e.problems ? e.problems.length + ' problems' : e.message);
      if (preview) answer = { ...chat.searchAnswer(kb, ask, reason), problems: e.problems || [String(e.message)], rejected: e.rejected, usage: e.usage };
    }
  }
  if (!answer) answer = reason === 'rate_limited' ? chat.limitAnswer(limits.CHAT_PER_VISITOR) : chat.searchAnswer(kb, ask, reason);
  // One visitor's limit message must never be cached for the next visitor.
  if (starter) res.setHeader('Cache-Control', answer.mode === 'limit' ? 'no-store' : answer.mode === 'claude' ? 'public, s-maxage=86400, stale-while-revalidate=604800' : 'public, s-maxage=60');
  if (!preview) { delete answer.usage; delete answer.model; delete answer.retried; delete answer.first; }
  res.end(JSON.stringify({ type: 'answer', ...answer }) + '\n');
};
module.exports.sameSite = sameSite;
