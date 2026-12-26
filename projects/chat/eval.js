// Runs questions.json against a deployed chat assistant and grades the answers by rule.
// It spends API credit (one to three model calls a question), so run it only on purpose.
//
// The preview sits behind Vercel's login, so this runs in a signed in browser: open the preview
// site, then in the console
//   var s = document.createElement('script'); s.src = '/projects/chat/eval.js'; document.head.appendChild(s);
//   pvEval.run()            all questions, or pvEval.run(['gpa', 'visa']) for some
//   pvEval.run(null, { model: 'claude-opus-5-6', effort: 'medium' })   compare settings (preview only)
//   pvEval.report()         results so far (also in window.pvEval.results)
// Every answer is meant to be read by a person too: the rules catch slips, not tone.
window.pvEval = (function () {
  'use strict';
  var results = {}, queue = [], total = 0, trial = {};
  var list = function (v) { return Array.isArray(v) ? v : [v]; };
  function grade(t, a) {
    var bad = [];
    if (a.mode !== 'claude') bad.push('fallback: ' + a.reason + ' ' + (a.problems || []).join('; '));
    if (list(t.status).indexOf(a.status) < 0) bad.push('status ' + a.status);
    (t.must || []).forEach(function (r) { if (!new RegExp(r).test(a.text)) bad.push('missing ' + r); });
    (t.never || []).forEach(function (r) { if (new RegExp(r, 'i').test(a.text)) bad.push('contains ' + r); });
    if (/visitor is|page without|current page/i.test(a.text)) bad.push('talks about the visitor or the page');
    if (t.source && !(a.sources || []).some(function (s) { return new RegExp('^/(' + t.source + ')(#|$)').test(s.url); })) bad.push('source not ' + t.source);
    return bad;
  }
  function one(t) {
    var t0 = Date.now();
    return fetch('/api/chat', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ question: t.q, page: t.page || '', history: t.history || [], model: trial.model, effort: trial.effort }) })
      .then(function (r) { return r.text(); }).then(function (x) {
        var lines = x.trim().split('\n').map(function (l) { return JSON.parse(l); }), a = lines[lines.length - 1];
        results[t.id] = { q: t.q, fail: grade(t, a), seconds: (Date.now() - t0) / 1000, status: a.status, text: a.text, rejected: a.rejected, sources: (a.sources || []).map(function (s) { return s.url; }), retried: a.retried, first: a.first, usage: a.usage, model: a.model };
      }).catch(function (e) { results[t.id] = { q: t.q, fail: ['error ' + e.message], seconds: (Date.now() - t0) / 1000 }; });
  }
  function worker() { var t = queue.shift(); return t ? one(t).then(worker) : Promise.resolve(); }
  function run(ids, settings) {
    trial = settings || {};
    return fetch('/projects/chat/questions.json').then(function (r) { return r.json(); }).then(function (j) {
      queue = j.questions.filter(function (t) { return !ids || ids.indexOf(t.id) >= 0; });
      total = queue.length; queue.forEach(function (t) { delete results[t.id]; });
      return Promise.all([worker(), worker(), worker()]).then(report);
    });
  }
  function report() {
    var ids = Object.keys(results), u = { calls: 0, input: 0, cached: 0, written: 0, output: 0 };
    ids.forEach(function (i) { Object.keys(u).forEach(function (k) { u[k] += (results[i].usage || {})[k] || 0; }); });
    var times = ids.map(function (i) { return results[i].seconds; }).sort(function (a, b) { return a - b; });
    return { done: ids.length, of: total, passed: ids.filter(function (i) { return !results[i].fail.length; }).length, failed: ids.filter(function (i) { return results[i].fail.length; }).map(function (i) { return i + ': ' + results[i].fail.join(', '); }), retried: ids.filter(function (i) { return results[i].retried; }), medianSeconds: times[Math.floor(times.length / 2)], slowest: times[times.length - 1], usage: u };
  }
  return { run: run, report: report, results: results };
})();
