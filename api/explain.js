// GET /api/explain?ticker=AAPL
// The figures plus a plain-English read. Claude writes the read from the computed figures
// only, and every number in its text is checked against them (see _lib/narrative.js). With
// no ANTHROPIC_API_KEY, past a usage limit, or if the check fails, the rule-based read is
// returned instead, so the page is always correct.
'use strict';
const { reportFor, sendError, canonical } = require('./_lib/handler');
const { claudeNarrative, rulesNarrative, validate } = require('./_lib/narrative');
const limits = require('./_lib/limits');

// The stored value can pick up extra pasted text (a label, an arrow, a line break). HTTP
// headers only take plain ASCII, so keep just the key itself.
function apiKey(raw) {
  if (!raw) return '';
  const m = String(raw).match(/sk-ant-[A-Za-z0-9_-]+/);
  return m ? m[0] : String(raw).trim();
}

module.exports = async function handler(req, res) {
  const raw = canonical(req, res, '/api/explain');
  if (raw === null) return;
  let report;
  try { report = await reportFor(raw); } catch (e) { return sendError(res, e); }

  const rules = rulesNarrative(report);
  let narrative = { source: 'rules', ...rules };
  let cache = 'public, s-maxage=86400, stale-while-revalidate=604800';
  const key = apiKey(process.env.ANTHROPIC_API_KEY);
  if (!key || process.env.EXPLAINER_AI === 'off') {
    narrative.reason = 'ai_off';
  } else {
    // Preview deployments sit behind Vercel's login, so only Patrik can reach them: skip the
    // per visitor limit there so a full test run fits (the daily cap still applies).
    const preview = process.env.VERCEL_ENV === 'preview';
    const gate = limits.allow(preview ? `preview-${Date.now()}-${Math.random()}` : limits.clientIp(req));
    if (!gate.ok) {
      narrative.reason = gate.reason;
      cache = 'public, s-maxage=600'; // try the model again soon for this ticker
    } else {
      try {
        const out = await claudeNarrative(report, key);
        const check = validate(out.narrative, report);
        if (check.ok) narrative = { source: 'claude', model: out.model, ...out.narrative };
        else { narrative.reason = 'check_failed'; narrative.problems = check.problems.slice(0, 5); if (preview) narrative.rejected = out.narrative; console.warn('explain: narrative rejected', report.company.ticker, check.problems); }
      } catch (e) {
        narrative.reason = 'model_error';
        cache = 'public, s-maxage=600';
        console.warn('explain: model call failed', report.company.ticker, e && e.message);
        // Shape of the stored key only (never its characters), to diagnose setup problems.
        const raw = String(process.env.ANTHROPIC_API_KEY || '');
        const odd = [...raw].map((ch, i) => (ch.charCodeAt(0) > 126 || ch.charCodeAt(0) < 33) ? i : -1).filter(i => i >= 0);
        console.warn('explain: key shape', JSON.stringify({ rawLength: raw.length, usedLength: key.length, prefixOk: key.startsWith('sk-ant-'), oddPositions: odd.slice(0, 10), stack: String(e && e.stack || '').split('\n').slice(0, 4).join(' / ') }));
      }
    }
  }
  res.setHeader('Cache-Control', cache);
  return res.status(200).json({ ok: true, ...report, narrative });
};
