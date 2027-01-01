// Optimiser section of portfolio.html: objectives, efficient frontier, allocation, risk, Monte Carlo,
// backtest and rebalancing. Uses the holdings chosen above (analyzer.js) as the menu and their weights
// as the starting portfolio. All maths lives in optimizer.js; this file only draws.
(function () {
  'use strict';
  var O = window.PortfolioOptimizer, D = window.PA_DATA;
  if (typeof document === 'undefined' || !O) return;

  var $ = function (id) { return document.getElementById(id); };
  var pct = function (x, d) { return isFinite(x) ? (x * 100).toFixed(d === undefined ? 1 : d) + '%' : 'n/a'; };
  var money = function (x) { return (x < 0 ? '-$' : '$') + Math.round(Math.abs(x)).toLocaleString('en-US'); };
  var shortMoney = function (x) { var a = Math.abs(x); return (x < 0 ? '-$' : '$') + (a >= 1e6 ? (a / 1e6).toFixed(a >= 1e7 ? 0 : 1) + 'M' : a >= 1e3 ? Math.round(a / 1e3) + 'k' : Math.round(a)); };
  var esc = function (s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); };
  var width = function (el) { return Math.max(300, Math.min(1100, el.clientWidth || 700)); };

  var opt = { objective: 'maxSharpe', tv: 0.10, cap: 0.25, floor: 0, shrink: 0, value: 100000, bps: 10, sims: 5000, years: 10, lookback: 60, tab: 'frontier' };
  var OBJ = ['maxSharpe', 'minVol', 'target', 'limited'];
  var ORDER = ['current', 'equal', 'minVol', 'maxSharpe', 'target', 'limited'];
  var capUsed = opt.cap; // opt.cap, raised when too few holdings could not reach 100% under it
  var last = null, ctx = null, model = null, btCache = {}, mcCache = {};

  function name(id) {
    return {
      current: 'Your portfolio', equal: 'Equal weight', minVol: 'Lowest volatility', maxSharpe: 'Best risk adjusted',
      target: 'Target ' + pct(opt.tv, 0) + ' volatility', limited: 'Best within ' + limitText()
    }[id];
  }
  // The same names for weights already in use, which may come from earlier settings.
  function fitName(f) {
    return { minVol: 'Lowest volatility', maxSharpe: 'Best risk adjusted', target: 'Target ' + f.tv + '% volatility', limited: 'Best within ' + (f.floor > 0 ? f.floor + '% to ' : '') + f.cap + '% limits' }[f.obj];
  }
  function shortName(id) { return { current: 'Yours', equal: 'Equal', minVol: 'Min vol', maxSharpe: 'Max Sharpe', target: 'Target ' + pct(opt.tv, 0), limited: 'Limits ' + pct(capUsed, 0) }[id]; }
  function limitText() { return (opt.floor > 0 ? pct(opt.floor, 0) + ' to ' : '') + pct(capUsed, 0) + ' limits'; }

  // ---------- Model ----------
  function build() {
    var res = last, keys = res.holdings.map(function (h) { return h.key; });
    var exclude = keys.map(function (k) { return k === 'cash'; });
    var buyable = exclude.filter(function (x) { return !x; }).length;
    if (buyable < 2) return { error: 'Add at least two holdings other than cash to optimise. Cash is the risk free asset that the Sharpe ratio is measured against, so it is never bought.' };
    var R = keys.map(function (k) { var s = ctx.series(k); return res.months.map(function (t) { return s[t] / 100; }); });
    var m = O.moments(R, res.rf, opt.shrink, exclude);
    capUsed = O.fitCap(opt.cap, buyable);
    if (opt.floor * buyable > 1 + 1e-9) return { error: 'The minimum per holding times ' + buyable + ' holdings is over 100%. Lower the minimum.' };
    var o = O.optimise(m, { targetVol: opt.tv, cap: capUsed, floor: opt.floor, exclude: exclude });
    var P = { current: { w: res.weights.slice() }, equal: o.equal, minVol: o.minVol, maxSharpe: o.maxSharpe, target: o.target, limited: o.limited };
    ORDER.forEach(function (id) {
      var p = P[id], w = p.w, meas = O.measures(w, m), r = O.portSeries(R, w);
      P[id] = Object.assign({}, meas, { id: id, note: p.note || null, series: r, path: O.pathStats(r, res.rf), tail95: O.tailRisk(r, 0.95), tail99: O.tailRisk(r, 0.99) });
    });
    return { keys: keys, labels: keys.map(ctx.label), R: R, m: m, o: o, P: P, exclude: exclude, months: res.months };
  }

  // ---------- Headline and key figures ----------
  function topHoldings(p, n) {
    return model.labels.map(function (l, i) { return { l: l, w: p.w[i] }; })
      .filter(function (x) { return x.w > 0.005; }).sort(function (a, b) { return b.w - a.w; }).slice(0, n || 3)
      .map(function (x) { return pct(x.w, 0) + ' ' + x.l; });
  }
  function joinList(a) { return a.length < 2 ? a.join('') : a.slice(0, -1).join(', ') + ' and ' + a[a.length - 1]; }

  function headline() {
    var P = model.P, s = P[opt.objective], c = P.current, txt;
    var lead = { maxSharpe: 'The best risk adjusted mix', minVol: 'The lowest volatility mix', target: 'The highest expected return at ' + pct(opt.tv, 0) + ' volatility', limited: 'The best risk adjusted mix within ' + limitText() }[opt.objective];
    txt = lead + ' holds ' + joinList(topHoldings(s, 3)) + '. It expects ' + pct(s.ret) + ' a year at ' + pct(s.vol) + ' volatility, a Sharpe ratio of ' + s.sharpe.toFixed(2) + ' against ' + c.sharpe.toFixed(2) + ' for your mix.';
    var note = '';
    if (s.note === 'below') note = 'No mix of these holdings is that calm: the lowest volatility possible is ' + pct(s.vol) + ', so this is the lowest volatility mix.';
    else if (s.note === 'above') note = 'Even the highest return mix only reaches ' + pct(s.vol) + ' volatility, so this is it.';
    else if (opt.objective === 'maxSharpe' && s.vol < c.vol * 0.6) note = 'It is the tangency portfolio: the best return per unit of risk, but at ' + pct(s.vol) + ' volatility it earns less than your mix. To keep your level of risk, use the target volatility objective.';
    else if (opt.objective === 'limited') {
      var bind = model.labels.filter(function (l, i) { return !model.exclude[i] && s.w[i] >= capUsed - 1e-6; });
      note = bind.length ? 'The ' + pct(capUsed, 0) + ' cap binds on ' + joinList(bind) + ', giving up ' + (P.maxSharpe.sharpe - s.sharpe).toFixed(2) + ' of Sharpe ratio on paper. ' + (capUsed > opt.cap ? '' : 'In the backtest, limits like these held up better out of sample.') : 'No limit binds, so this equals the unconstrained best mix.';
    }
    $('op-head').textContent = txt;
    $('op-note').textContent = note;
    var rows = [
      ['Expected return', pct(c.ret), pct(s.ret)],
      ['Volatility', pct(c.vol), pct(s.vol)],
      ['Sharpe ratio', c.sharpe.toFixed(2), s.sharpe.toFixed(2)],
      ['Monthly VaR 95%', pct(c.tail95.hVaR), pct(s.tail95.hVaR)],
      ['Monthly CVaR 95%', pct(c.tail95.hCVaR), pct(s.tail95.hCVaR)],
      ['Worst fall (history)', pct(-c.path.maxdd, 0), pct(-s.path.maxdd, 0)]
    ];
    $('op-kpis').innerHTML = rows.map(function (r) {
      return '<div><dt>' + r[0] + '</dt><dd>' + r[2] + '</dd><dd class="pa-vs">Yours ' + r[1] + '</dd></div>';
    }).join('');
  }

  // ---------- Use these weights ----------
  function same(a, b) { return !!a && a.length === b.length && a.every(function (x, i) { return Math.abs(x - b[i]) < 0.051; }); }
  // Say so, beside the slider and below it, when the limit in force is not the one chosen.
  function drawCap() {
    var n = model.exclude.filter(function (x) { return !x; }).length, raised = capUsed > opt.cap;
    $('op-cap-out').textContent = pct(capUsed, 0) + (raised ? ', raised from ' + pct(opt.cap, 0) : '');
    $('op-cap-note').textContent = raised ? n + ' holdings at ' + pct(opt.cap, 0) + ' each cannot add to 100%, so the limit is raised to ' + pct(capUsed, 0) + ' for this portfolio.' : '';
  }
  function drawApply() {
    var A = window.PortfolioAnalyzer, w = A.roundWeights(model.P[opt.objective].w), b = $('op-apply');
    var using = same(A.appliedWeights(), w), already = !using && !A.appliedWeights() && same(model.P.current.w.map(function (x) { return x * 100; }), w);
    b.textContent = using ? 'Restore my weights' : 'Use these weights';
    b.dataset.act = using ? 'restore' : 'apply';
    b.classList.toggle('primary', !using);
    b.disabled = already;
    $('op-apply-t').textContent = using ? 'These weights are in your portfolio above.' : already ? 'Your portfolio already holds these weights.' : 'Puts them in your portfolio above. You can restore yours at any time.';
  }
  function apply() {
    var A = window.PortfolioAnalyzer;
    if (!model || model.error) return;
    if ($('op-apply').dataset.act === 'restore') { A.restoreWeights(); return; }
    var pc = function (x) { return Math.round(x * 100); };
    A.applyWeights(model.P[opt.objective].w, { obj: opt.objective, tv: pc(opt.tv), cap: pc(capUsed), floor: pc(opt.floor), a: model.months[0], b: model.months[model.months.length - 1] });
    if (window.pvTrack) window.pvTrack('Optimised weights used', { objective: opt.objective });
    // The change happens further up the page, so go and show it.
    var calm = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
    $('pa-applied').focus({ preventScroll: true });
    $('pa-applied').scrollIntoView({ behavior: calm ? 'auto' : 'smooth', block: 'start' });
  }

  // ---------- Frontier ----------
  function cloud(n) {
    var rand = O.mulberry32(7), m = model.m, k = m.mu.length, out = [];
    for (var s = 0; s < n; s++) {
      var w = [], t = 0;
      for (var i = 0; i < k; i++) { var g = model.exclude[i] ? 0 : -Math.log(1 - rand()) * (rand() < 0.3 ? 0.15 : 1); w.push(g); t += g; }
      w = w.map(function (x) { return x / t; });
      var me = O.measures(w, m); out.push([me.vol, me.ret]);
    }
    return out;
  }
  function drawFrontier() {
    var el = $('op-frontier'), W = width(el), H = Math.round(Math.min(440, Math.max(300, W * 0.55)));
    var m = model.m, P = model.P, fr = model.o.frontier, lf = model.o.limitedFrontier || [];
    var assets = m.mu.map(function (r, i) { return { v: Math.sqrt(m.S[i][i]), r: r, l: model.labels[i], ex: model.exclude[i] }; });
    var cl = cloud(W < 500 ? 600 : 1200);
    var xs = assets.map(function (a) { return a.v; }).concat(fr.map(function (p) { return p.vol; }));
    var ys = assets.map(function (a) { return a.r; }).concat(fr.map(function (p) { return p.ret; }), [m.rf]);
    var xmax = Math.max.apply(null, xs) * 1.08, ymin = Math.min(0, Math.min.apply(null, ys)), ymax = Math.max.apply(null, ys) * 1.1;
    var L = 48, Rm = 16, T = 14, B = 36;
    var x = function (v) { return L + (W - L - Rm) * v / xmax; };
    var y = function (r) { return T + (H - T - B) * (1 - (r - ymin) / (ymax - ymin)); };
    var g = '', step;
    step = xmax > 0.3 ? 0.1 : xmax > 0.12 ? 0.05 : 0.02;
    for (var v = 0; v <= xmax + 1e-9; v += step) g += '<line class="ci-grid" x1="' + x(v) + '" x2="' + x(v) + '" y1="' + T + '" y2="' + (H - B) + '"/><text class="ci-tick" x="' + x(v) + '" y="' + (H - B + 16) + '" text-anchor="middle">' + Math.round(v * 100) + '%</text>';
    var ystep = ymax - ymin > 0.2 ? 0.05 : 0.02;
    for (var r = Math.ceil(ymin / ystep) * ystep; r <= ymax + 1e-9; r += ystep) g += '<line class="ci-grid" x1="' + L + '" x2="' + (W - Rm) + '" y1="' + y(r) + '" y2="' + y(r) + '"/><text class="ci-tick" x="' + (L - 6) + '" y="' + (y(r) + 4) + '" text-anchor="end">' + Math.round(r * 100) + '%</text>';
    g += '<text class="ci-tick" x="' + (W - Rm) + '" y="' + (H - 4) + '" text-anchor="end">Volatility (a year) →</text>';
    g += '<text class="ci-tick" x="' + L + '" y="' + (T - 2) + '">↑ Expected return (a year)</text>';
    g += '<g class="op-cloud">' + cl.map(function (p) { return '<circle cx="' + x(p[0]).toFixed(1) + '" cy="' + y(p[1]).toFixed(1) + '" r="1.6"/>'; }).join('') + '</g>';
    // capital market line: from the risk free rate through the tangency portfolio
    var ms = P.maxSharpe, slope = (ms.ret - m.rf) / ms.vol, xe = Math.min(xmax, (ymax - m.rf) / slope);
    g += '<line class="op-cml" x1="' + x(0) + '" y1="' + y(m.rf) + '" x2="' + x(xe) + '" y2="' + y(m.rf + slope * xe) + '"/>';
    g += '<circle class="op-rf" cx="' + x(0) + '" cy="' + y(m.rf) + '" r="3.5"/><text class="ci-tick" x="' + (x(0) + 7) + '" y="' + (y(m.rf) + 14) + '">T bills ' + pct(m.rf) + '</text>';
    if (lf.length > 1) g += '<path class="op-lfront" d="' + lf.map(function (p, i) { return (i ? 'L' : 'M') + x(p.vol).toFixed(1) + ',' + y(p.ret).toFixed(1); }).join('') + '"/>';
    g += '<path class="op-front" d="' + fr.map(function (p, i) { return (i ? 'L' : 'M') + x(p.vol).toFixed(1) + ',' + y(p.ret).toFixed(1); }).join('') + '"/>';
    assets.forEach(function (a) {
      if (a.ex) return;
      g += '<g class="op-asset"><rect x="' + (x(a.v) - 3) + '" y="' + (y(a.r) - 3) + '" width="6" height="6"><title>' + esc(a.l) + ': ' + pct(a.r) + ' return, ' + pct(a.v) + ' volatility</title></rect>' +
        (W >= 560 ? '<text x="' + (x(a.v) + 6) + '" y="' + (y(a.r) + 4) + '">' + esc(a.l) + '</text>' : '') + '</g>';
    });
    var marks = [['current', 'op-m-you'], ['equal', 'op-m-eq'], ['minVol', 'op-m'], ['maxSharpe', 'op-m'], ['target', 'op-m'], ['limited', 'op-m']];
    // Labels: try a few spots around each marker and keep the first that clears the other
    // markers and the labels already placed (matters on phones, where the markers crowd).
    var pts = marks.filter(function (mk) { return P[mk[0]]; }).map(function (mk) {
      var p = P[mk[0]]; return { id: mk[0], cls: mk[1], p: p, cx: x(p.vol), cy: y(p.ret), sel: mk[0] === opt.objective };
    });
    var boxes = [], labels = '';
    function hits(bx) {
      if (bx.x0 < 2 || bx.x1 > W - 2 || bx.y0 < 2) return true;
      for (var i = 0; i < boxes.length; i++) { var o = boxes[i]; if (bx.x0 < o.x1 && bx.x1 > o.x0 && bx.y0 < o.y1 && bx.y1 > o.y0) return true; }
      for (var j = 0; j < pts.length; j++) { var m = pts[j], r = m.sel ? 8 : 6; if (m.cx + r > bx.x0 && m.cx - r < bx.x1 && m.cy + r > bx.y0 && m.cy - r < bx.y1) return true; }
      return false;
    }
    pts.forEach(function (m) {
      g += '<circle class="' + m.cls + (m.sel ? ' sel' : '') + '" cx="' + m.cx.toFixed(1) + '" cy="' + m.cy.toFixed(1) + '" r="' + (m.sel ? 7 : 5) + '"><title>' + esc(name(m.id)) + ': ' + pct(m.p.ret) + ' return, ' + pct(m.p.vol) + ' volatility, Sharpe ' + m.p.sharpe.toFixed(2) + '</title></circle>';
    });
    pts.forEach(function (m) {
      var lbl = { current: 'Yours', equal: 'Equal', minVol: 'Min vol', maxSharpe: 'Max Sharpe', target: 'Target', limited: 'Limits' }[m.id];
      var w = lbl.length * 7 + 2, d = m.sel ? 10 : 8;
      // [dx, dy of baseline, anchor]; "Yours" prefers below left, the rest above right.
      var spots = m.id === 'current'
        ? [[-d, 17, 'end'], [d, 17, 'start'], [-d, -9, 'end'], [d, -9, 'start'], [-d - 2, 4, 'end'], [d + 2, 4, 'start']]
        : [[d, -9, 'start'], [d + 2, 4, 'start'], [d, 17, 'start'], [-d, -9, 'end'], [-d - 2, 4, 'end'], [-d, 17, 'end'], [d, -22, 'start'], [-d, -22, 'end'], [d, 30, 'start'], [-d, 30, 'end']];
      var pick = null;
      for (var k = 0; k < spots.length && !pick; k++) {
        var s = spots[k], lx = m.cx + s[0], ly = m.cy + s[1];
        var bx = s[2] === 'end' ? { x0: lx - w, x1: lx } : { x0: lx, x1: lx + w };
        bx.y0 = ly - 11; bx.y1 = ly + 2;
        if (!hits(bx)) pick = [lx, ly, s[2], bx];
      }
      if (!pick) { var f = spots[0], fx = m.cx + f[0]; pick = [fx, m.cy + f[1], f[2], { x0: fx, x1: fx, y0: 0, y1: 0 }]; }
      boxes.push(pick[3]);
      labels += '<text class="op-mlabel' + (m.id === 'current' ? ' you' : (m.sel ? ' sel' : '')) + '" x="' + pick[0].toFixed(1) + '" y="' + pick[1].toFixed(1) + '"' + (pick[2] === 'end' ? ' text-anchor="end"' : '') + '>' + lbl + '</text>';
    });
    g += labels;
    el.innerHTML = '<svg viewBox="0 0 ' + W + ' ' + H + '" width="' + W + '" height="' + H + '" role="img" aria-label="Efficient frontier: expected return against volatility for every possible mix of the holdings, with the optimal portfolios marked">' + g + '</svg>';
    $('op-frontier-title').textContent = 'Max Sharpe sits where the line from T bills touches the frontier: ' + pct(ms.ret) + ' at ' + pct(ms.vol) + ' volatility';
  }

  // ---------- Allocation ----------
  // Ten holdings at most: five site colours, each at a full and a light strength (no red, which means loss).
  var BAND = ['var(--blue)', 'var(--accent)', 'var(--ink-soft)', 'var(--good)', 'var(--ink)'];
  function bandOpacity(i) { return i < 5 ? 0.85 : 0.4; }
  function bandStyle(i) { return 'fill:' + BAND[i % 5] + ';fill-opacity:' + bandOpacity(i); }
  function drawAllocation() {
    var P = model.P, ids = ORDER;
    var head = '<tr><th>Holding</th>' + ids.map(function (id) { return '<th class="num' + (id === opt.objective ? ' op-selcol' : '') + '">' + esc(name(id)) + '</th>'; }).join('') + '</tr>';
    var body = model.labels.map(function (l, i) {
      return '<tr><td><span class="op-key" style="background:' + BAND[i % 5] + ';opacity:' + bandOpacity(i) + '"></span>' + esc(l) + '</td>' + ids.map(function (id) {
        var w = P[id].w[i];
        return '<td class="num' + (id === opt.objective ? ' op-selcol' : '') + '"><span class="op-wbar" style="width:' + Math.round(w * 100) + '%"></span><span>' + (w < 0.0005 ? '–' : pct(w, 0)) + '</span></td>';
      }).join('') + '</tr>';
    }).join('');
    var foot = [['Expected return', 'ret', pct], ['Volatility', 'vol', pct], ['Sharpe ratio', 'sharpe', function (v) { return v.toFixed(2); }]].map(function (r) {
      return '<tr class="op-foot"><td>' + r[0] + '</td>' + ids.map(function (id) { return '<td class="num' + (id === opt.objective ? ' op-selcol' : '') + '">' + r[2](P[id][r[1]]) + '</td>'; }).join('') + '</tr>';
    }).join('');
    $('op-weights').innerHTML = '<table class="op-table"><thead>' + head + '</thead><tbody>' + body + foot + '</tbody></table>';

    // Transition map: how the weights change as you move up the frontier.
    var el = $('op-map'), W = width(el), H = Math.round(Math.min(300, Math.max(220, W * 0.36)));
    var fr = model.o.frontier, L = 40, Rm = 12, T = 10, B = 34, n = fr.length, k = model.labels.length;
    var v0 = fr[0].vol, v1 = fr[n - 1].vol;
    var x = function (v) { return L + (W - L - Rm) * (v - v0) / (v1 - v0 || 1); };
    var y = function (f) { return T + (H - T - B) * (1 - f); };
    var g = '';
    [0, 0.25, 0.5, 0.75, 1].forEach(function (f) { g += '<text class="ci-tick" x="' + (L - 6) + '" y="' + (y(f) + 4) + '" text-anchor="end">' + f * 100 + '%</text>'; });
    var lo = fr.map(function () { return 0; });
    for (var i = 0; i < k; i++) {
      if (model.exclude[i]) continue;
      var hi = fr.map(function (p, j) { return lo[j] + p.w[i]; });
      if (Math.max.apply(null, fr.map(function (p) { return p.w[i]; })) < 0.002) { lo = hi; continue; }
      var d = 'M' + fr.map(function (p, j) { return x(p.vol).toFixed(1) + ',' + y(hi[j]).toFixed(1); }).join('L') +
        'L' + fr.slice().reverse().map(function (p, j) { return x(p.vol).toFixed(1) + ',' + y(lo[n - 1 - j]).toFixed(1); }).join('L') + 'Z';
      g += '<path style="' + bandStyle(i) + '" d="' + d + '"><title>' + esc(model.labels[i]) + '</title></path>';
      var best = 0;
      fr.forEach(function (p, j) { if (hi[j] - lo[j] > hi[best] - lo[best]) best = j; });
      if ((hi[best] - lo[best]) * (H - T - B) > 15) {
        var half = model.labels[i].length * 3.4 + 6, lx = Math.min(Math.max(x(fr[best].vol), L + half), W - Rm - half);
        g += '<text class="op-band" x="' + lx + '" y="' + (y((hi[best] + lo[best]) / 2) + 4) + '" text-anchor="middle">' + esc(model.labels[i]) + '</text>';
      }
      lo = hi;
    }
    var step = v1 - v0 > 0.12 ? 0.05 : v1 - v0 > 0.05 ? 0.02 : 0.01;
    for (var v = Math.ceil(v0 / step) * step; v <= v1 + 1e-9; v += step) g += '<text class="ci-tick" x="' + x(v) + '" y="' + (H - B + 16) + '" text-anchor="middle">' + Math.round(v * 100) + '%</text>';
    g += '<text class="ci-tick" x="' + (W - Rm) + '" y="' + (H - 3) + '" text-anchor="end">Volatility along the frontier →</text>';
    var s = model.P[opt.objective];
    if (opt.objective !== 'limited' && s.vol >= v0 - 1e-9 && s.vol <= v1 + 1e-9) {
      g += '<line class="op-now" x1="' + x(s.vol) + '" x2="' + x(s.vol) + '" y1="' + (T - 4) + '" y2="' + (H - B) + '"/>';
    }
    el.innerHTML = '<svg viewBox="0 0 ' + W + ' ' + H + '" width="' + W + '" height="' + H + '" role="img" aria-label="Weights of each holding along the efficient frontier, from the lowest volatility mix on the left to the highest return mix on the right">' + g + '</svg>';
  }

  // ---------- Risk ----------
  function drawRisk() {
    var P = model.P, c = P.current, s = P[opt.objective], V = opt.value;
    var cell = function (v) { return '<td class="num">' + pct(v) + ' <small>' + shortMoney(v * V) + '</small></td>'; };
    var rows = [
      ['VaR 95%, historical', 'tail95', 'hVaR'], ['CVaR 95%, historical', 'tail95', 'hCVaR'],
      ['VaR 95%, normal', 'tail95', 'pVaR'], ['CVaR 95%, normal', 'tail95', 'pCVaR'],
      ['VaR 99%, historical', 'tail99', 'hVaR'], ['CVaR 99%, historical', 'tail99', 'hCVaR'], ['Worst month', 'tail95', 'worst']
    ];
    $('op-var').innerHTML = '<table class="op-table"><thead><tr><th>One month loss on ' + money(V) + '</th><th class="num">Your portfolio</th><th class="num op-selcol">' + esc(name(opt.objective)) + '</th></tr></thead><tbody>' +
      rows.map(function (r) { return '<tr><td>' + r[0] + '</td>' + cell(c[r[1]][r[2]]) + cell(s[r[1]][r[2]]).replace('class="num"', 'class="num op-selcol"') + '</tr>'; }).join('') + '</tbody></table>';
    var gap = s.tail95.hCVaR / s.tail95.pCVaR - 1, who = opt.objective === 'minVol' ? 'the lowest volatility mix' : name(opt.objective).replace(/^Best/, 'the best').replace(/^Target/, 'the target');
    $('op-risk-title').textContent = 'In its worst 5% of months ' + who + ' lost ' + pct(s.tail95.hCVaR) + ' on average (yours ' + pct(c.tail95.hCVaR) + ')' +
      (gap > 0.05 ? ', ' + pct(gap, 0) + ' more than a bell curve predicts' : gap < -0.05 ? ', less than a bell curve predicts' : ', close to what a bell curve predicts');
    drawHist(s);
    // stress tests on actual crisis windows (all data, whatever period is chosen above)
    var st = O.stress(ctx.series, model.keys, ORDER.map(function (id) { return P[id].w; }), function (ym) { return ctx.indexOf(Number(ym.slice(0, 4)), Number(ym.slice(5, 7)) - 1); });
    $('op-stress').innerHTML = '<table class="op-table"><thead><tr><th>Crisis window</th>' + ORDER.map(function (id) { return '<th class="num' + (id === opt.objective ? ' op-selcol' : '') + '">' + esc(shortName(id)) + '</th>'; }).join('') + '</tr></thead><tbody>' +
      st.map(function (row) {
        return '<tr><td>' + esc(row.label) + ' <small>' + row.from + ' to ' + row.to + '</small></td>' + row.r.map(function (v, j) {
          return '<td class="num' + (v !== null && v < 0 ? ' neg' : '') + (ORDER[j] === opt.objective ? ' op-selcol' : '') + '">' + (v === null ? 'n/a' : pct(v)) + '</td>';
        }).join('') + '</tr>';
      }).join('') + '</tbody></table>';
  }
  function drawHist(s) {
    var el = $('op-hist'), W = width(el), H = Math.round(Math.min(240, Math.max(180, W * 0.3)));
    var r = s.series, lo = Math.min.apply(null, r), hi = Math.max.apply(null, r);
    var bw = Math.max(0.0025, (hi - lo) / 40), nb = Math.ceil((hi - lo) / bw) + 1, bins = new Array(nb).fill(0);
    r.forEach(function (v) { bins[Math.floor((v - lo) / bw)]++; });
    var L = 34, Rm = 12, T = 22, B = 28, top = Math.max.apply(null, bins);
    var x = function (v) { return L + (W - L - Rm) * (v - lo) / (nb * bw); };
    var y = function (c) { return T + (H - T - B) * (1 - c / top); };
    var g = '', VaR = -s.tail95.hVaR, CVaR = -s.tail95.hCVaR;
    bins.forEach(function (c, i) {
      var a = lo + i * bw;
      g += '<rect class="' + (a + bw <= VaR + 1e-12 ? 'op-tail' : 'op-bin') + '" x="' + x(a).toFixed(1) + '" y="' + y(c).toFixed(1) + '" width="' + Math.max(1, x(a + bw) - x(a) - 1).toFixed(1) + '" height="' + (y(0) - y(c)).toFixed(1) + '"/>';
    });
    var step = hi - lo > 0.2 ? 0.05 : hi - lo > 0.08 ? 0.02 : 0.01;
    for (var v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) g += '<text class="ci-tick" x="' + x(v) + '" y="' + (H - 8) + '" text-anchor="middle">' + Math.round(v * 100) + '%</text>';
    g += '<line class="op-vline" x1="' + x(VaR) + '" x2="' + x(VaR) + '" y1="' + (T - 6) + '" y2="' + y(0) + '"/><text class="op-vtext" x="' + (x(VaR) + 4) + '" y="' + (T + 4) + '">VaR ' + pct(-VaR) + '</text>';
    g += '<line class="op-vline cvar" x1="' + x(CVaR) + '" x2="' + x(CVaR) + '" y1="' + (T - 6) + '" y2="' + y(0) + '"/><text class="op-vtext" x="' + (x(CVaR) - 4) + '" y="' + (T - 8 + 4) + '" text-anchor="end">CVaR ' + pct(-CVaR) + '</text>';
    el.innerHTML = '<svg viewBox="0 0 ' + W + ' ' + H + '" width="' + W + '" height="' + H + '" role="img" aria-label="Histogram of monthly returns of the selected portfolio with the 95% VaR and CVaR marked">' + g + '</svg>';
  }

  // ---------- Monte Carlo ----------
  function drawMC() {
    var key = sig() + '|' + opt.objective + '|' + opt.sims + '|' + opt.years;
    var ids = [opt.objective, 'current'];
    if (!mcCache[key]) { mcCache = {}; mcCache[key] = O.monteCarlo(ids.map(function (id) { return model.P[id].series; }), { sims: opt.sims, years: opt.years }); }
    var mc = mcCache[key], s = mc[0], c = mc[1], V = opt.value, Y = opt.years;
    var el = $('op-fan'), W = width(el), H = Math.round(Math.min(340, Math.max(240, W * 0.42)));
    var L = 54, Rm = W < 500 ? 64 : 86, T = 12, B = 28;
    var hiV = Math.max(s.bands[Y][4], c.bands[Y][4]) * V, loV = Math.min(s.bands[Y][0], c.bands[Y][0], 1) * V;
    var lmin = Math.log(loV * 0.9), lmax = Math.log(hiV * 1.05);
    var x = function (yr) { return L + (W - L - Rm) * yr / Y; };
    var y = function (v) { return T + (H - T - B) * (1 - (Math.log(v) - lmin) / (lmax - lmin)); };
    var g = '';
    var ticks = [];
    for (var e = Math.floor(Math.log10(loV * 0.9)); e <= Math.ceil(Math.log10(hiV)); e++) [1, 2, 5].forEach(function (m) { var v = m * Math.pow(10, e); if (v >= loV * 0.9 && v <= hiV * 1.05) ticks.push(v); });
    ticks.forEach(function (v) { g += '<line class="ci-grid" x1="' + L + '" x2="' + (W - Rm) + '" y1="' + y(v) + '" y2="' + y(v) + '"/><text class="ci-tick" x="' + (L - 6) + '" y="' + (y(v) + 4) + '" text-anchor="end">' + shortMoney(v) + '</text>'; });
    var stepY = Y > 20 ? 5 : Y > 10 ? 2 : 1;
    for (var t = 0; t <= Y; t += stepY) g += '<text class="ci-tick" x="' + x(t) + '" y="' + (H - 8) + '" text-anchor="middle">' + (t === 0 ? 'Now' : 'Yr ' + t) + '</text>';
    var area = function (a, b) {
      return 'M' + s.bands.map(function (q, t) { return x(t).toFixed(1) + ',' + y(q[a] * V).toFixed(1); }).join('L') + 'L' +
        s.bands.slice().reverse().map(function (q, t) { return x(Y - t).toFixed(1) + ',' + y(q[b] * V).toFixed(1); }).join('L') + 'Z';
    };
    g += '<path class="op-fan90" d="' + area(0, 4) + '"/><path class="op-fan50" d="' + area(1, 3) + '"/>';
    g += '<path class="op-med" d="M' + s.bands.map(function (q, t) { return x(t).toFixed(1) + ',' + y(q[2] * V).toFixed(1); }).join('L') + '"/>';
    g += '<path class="op-med you" d="M' + c.bands.map(function (q, t) { return x(t).toFixed(1) + ',' + y(q[2] * V).toFixed(1); }).join('L') + '"/>';
    g += '<line class="ci-grid op-start" x1="' + L + '" x2="' + (W - Rm) + '" y1="' + y(V) + '" y2="' + y(V) + '"/>';
    var ends = [[s.bands[Y][2] * V, 'op-end-sel', 'Median'], [c.bands[Y][2] * V, 'op-end-you', 'Yours']];
    var ey = ends.map(function (e) { return y(e[0]); });
    if (Math.abs(ey[0] - ey[1]) < 28) { var mid = (ey[0] + ey[1]) / 2, up = ey[0] <= ey[1] ? -1 : 1; ey = [mid + up * 14, mid - up * 14]; }
    ends.forEach(function (e, i) { g += '<text class="' + e[1] + '" x="' + (W - Rm + 6) + '" y="' + ey[i] + '"><tspan x="' + (W - Rm + 6) + '">' + shortMoney(e[0]) + '</tspan><tspan x="' + (W - Rm + 6) + '" dy="13" class="ci-tick">' + e[2] + '</tspan></text>'; });
    g += '<text class="ci-tick" x="' + (W - Rm - 4) + '" y="' + (y(s.bands[Y][4] * V) - 6) + '" text-anchor="end">Best 5%: ' + shortMoney(s.bands[Y][4] * V) + '</text>';
    g += '<text class="ci-tick" x="' + (W - Rm - 4) + '" y="' + (y(s.bands[Y][0] * V) + 14) + '" text-anchor="end">Worst 5%: ' + shortMoney(s.bands[Y][0] * V) + '</text>';
    el.innerHTML = '<svg viewBox="0 0 ' + W + ' ' + H + '" width="' + W + '" height="' + H + '" role="img" aria-label="Monte Carlo fan chart of portfolio value over the horizon, with 50% and 90% ranges">' + g + '</svg>';
    $('op-mc-title').textContent = 'In 90% of ' + opt.sims.toLocaleString('en-US') + ' simulated paths, ' + money(V) + ' ends between ' + shortMoney(s.bands[Y][0] * V) + ' and ' + shortMoney(s.bands[Y][4] * V) + ' after ' + Y + ' year' + (Y > 1 ? 's' : '');
    var row = function (lbl, f) { return '<tr><td>' + lbl + '</td><td class="num">' + f(c) + '</td><td class="num op-selcol">' + f(s) + '</td></tr>'; };
    $('op-mc-table').innerHTML = '<table class="op-table"><thead><tr><th>' + money(V) + ' over ' + Y + ' year' + (Y > 1 ? 's' : '') + '</th><th class="num">Your portfolio</th><th class="num op-selcol">' + esc(name(opt.objective)) + '</th></tr></thead><tbody>' +
      row('Median ending value', function (q) { return money(q.bands[Y][2] * V); }) +
      row('Worst 5% of paths end below', function (q) { return money(q.bands[Y][0] * V); }) +
      row('Best 5% of paths end above', function (q) { return money(q.bands[Y][4] * V); }) +
      row('Chance of ending below ' + money(V), function (q) { return pct(q.lossProb); }) +
      row('One year VaR 95%', function (q) { return money(q.var95 * V) + ' <small>' + pct(q.var95) + '</small>'; }) +
      row('One year CVaR 95%', function (q) { return money(q.cvar95 * V) + ' <small>' + pct(q.cvar95) + '</small>'; }) +
      row('One year CVaR 99%', function (q) { return money(q.cvar99 * V) + ' <small>' + pct(q.cvar99) + '</small>'; }) +
      '</tbody></table>';
  }

  // ---------- Backtest ----------
  function runBacktest(done) {
    var key = sig() + '|' + opt.lookback + '|' + opt.bps;
    if (btCache[key]) return done(btCache[key]);
    $('op-bt-status').textContent = 'Running the backtest: reoptimising every January…';
    setTimeout(function () {
      var bt = O.backtest(model.R, last.rf, model.months, ctx.monthOf, {
        lookback: opt.lookback, costBps: opt.bps, targetVol: opt.tv, cap: capUsed, floor: opt.floor, shrink: opt.shrink,
        exclude: model.exclude, current: model.P.current.w, strategies: ORDER
      });
      btCache = {}; btCache[key] = bt || { error: true };
      $('op-bt-status').textContent = '';
      done(btCache[key]);
    }, 30);
  }
  function drawBacktest() {
    runBacktest(function (bt) {
      if (bt.error) {
        $('op-bt-title').textContent = 'The period is too short for a walk forward test';
        $('op-bt-chart').innerHTML = ''; $('op-bt-table').innerHTML = '<p class="ci-sub">The backtest needs the ' + opt.lookback + ' month estimation window plus at least two more years. Choose an earlier start year or a shorter window.</p>';
        return;
      }
      var out = bt.out, months = model.months.slice(bt.first);
      var el = $('op-bt-chart'), W = width(el), H = Math.round(Math.min(340, Math.max(240, W * 0.42)));
      var L = 54, Rm = W < 500 ? 84 : 140, T = 12, B = 26, n = months.length;
      var paths = out.map(function (s) { var v = 1; return [1].concat(s.r.map(function (r) { v *= 1 + r; return v; })); });
      var all = [].concat.apply([], paths), lo = Math.min.apply(null, all), hi = Math.max.apply(null, all);
      var lmin = Math.log(lo * 0.95), lmax = Math.log(hi * 1.05);
      var x = function (i) { return L + (W - L - Rm) * i / n; };
      var y = function (v) { return T + (H - T - B) * (1 - (Math.log(v) - lmin) / (lmax - lmin)); };
      var g = '';
      [0.5, 1, 2, 3, 5, 10, 20].forEach(function (v) { if (v >= lo * 0.95 && v <= hi * 1.05) g += '<line class="ci-grid" x1="' + L + '" x2="' + (W - Rm) + '" y1="' + y(v) + '" y2="' + y(v) + '"/><text class="ci-tick" x="' + (L - 6) + '" y="' + (y(v) + 4) + '" text-anchor="end">' + shortMoney(v * 10000) + '</text>'; });
      var step = n / 12 > 20 ? 5 : n / 12 > 8 ? 2 : 1;
      months.forEach(function (t, i) { var yr = Math.floor(ctx.monthLabel(t).slice(4)); if (ctx.monthOf(t) === 0 && yr % step === 0) g += '<text class="ci-tick" x="' + x(i) + '" y="' + (H - 6) + '" text-anchor="middle">' + yr + '</text>'; });
      var cls = { current: 'op-l-you', equal: 'op-l-dim', minVol: 'op-l-dim', maxSharpe: 'op-l-ms', target: 'op-l-dim', limited: 'op-l-lim' };
      if (cls[opt.objective] === 'op-l-dim') cls[opt.objective] = 'op-l-sel';
      var order = ORDER.slice().sort(function (a, b) { return (cls[a] === 'op-l-dim') - (cls[b] === 'op-l-dim'); }).reverse();
      order.forEach(function (id) { var k = ORDER.indexOf(id); g += '<path class="' + cls[id] + '" d="M' + paths[k].map(function (v, i) { return x(i).toFixed(1) + ',' + y(v).toFixed(1); }).join('L') + '"><title>' + esc(name(id)) + '</title></path>'; });
      var kms = ORDER.indexOf('maxSharpe'), pk = 0, tr = 0, dd = 0;
      paths[kms].forEach(function (v, i) { if (v > paths[kms][pk]) pk = i; if (v / paths[kms][pk] - 1 < dd) { dd = v / paths[kms][pk] - 1; tr = i; } });
      if (dd < -0.15) g += '<circle class="op-dd" cx="' + x(tr) + '" cy="' + y(paths[kms][tr]) + '" r="4"/><text class="op-ddt" x="' + (x(tr) + 6) + '" y="' + (y(paths[kms][tr]) + 16) + '">Max Sharpe ' + pct(dd, 0) + ' by ' + ctx.monthLabel(months[Math.max(0, tr - 1)]) + '</text>';
      var ends = ORDER.map(function (id, k) { return { id: id, y: y(paths[k][n]), v: paths[k][n] }; }).sort(function (a, b) { return a.y - b.y; });
      for (var i = 1; i < ends.length; i++) if (ends[i].y - ends[i - 1].y < 13) ends[i].y = ends[i - 1].y + 13;
      ends.forEach(function (e) { g += '<text class="op-endl ' + cls[e.id] + 't" x="' + (W - Rm + 6) + '" y="' + (e.y + 4) + '">' + shortMoney(e.v * 10000) + ' ' + esc({ current: 'Yours', equal: 'Equal', minVol: 'Min vol', maxSharpe: 'Max Sharpe', target: 'Target', limited: 'Limits' }[e.id]) + '</text>'; });
      el.innerHTML = '<svg viewBox="0 0 ' + W + ' ' + H + '" width="' + W + '" height="' + H + '" role="img" aria-label="Growth of $10,000 for each strategy in the walk forward backtest, after trading costs">' + g + '</svg>';
      var by = {}; out.forEach(function (s) { by[s.key] = s; });
      var ms = by.maxSharpe;
      $('op-bt-title').textContent = 'Max Sharpe promised a Sharpe ratio of ' + ms.promised.toFixed(2) + ' each January and delivered ' + ms.sharpe.toFixed(2) + ' (' + ctx.monthLabel(months[0]) + ' to ' + ctx.monthLabel(months[n - 1]) + ')';
      $('op-bt-table').innerHTML = '<table class="op-table"><thead><tr><th>Strategy</th><th class="num">Promised Sharpe</th><th class="num">Delivered Sharpe</th><th class="num">Return a year</th><th class="num">Volatility</th><th class="num">Worst fall</th><th class="num">Traded a year</th><th class="num">Cost a year</th></tr></thead><tbody>' +
        ORDER.map(function (id) {
          var s = by[id];
          return '<tr' + (id === opt.objective ? ' class="op-selrow"' : '') + '><td>' + esc(name(id)) + '</td><td class="num">' + s.promised.toFixed(2) + '</td><td class="num"><b>' + s.sharpe.toFixed(2) + '</b></td><td class="num">' + pct(s.cagr) + '</td><td class="num">' + pct(s.vol) + '</td><td class="num">' + pct(-s.maxdd, 0) + '</td><td class="num">' + pct(s.turnover, 0) + '</td><td class="num">' + pct(s.costDrag, 2) + '</td></tr>';
        }).join('') + '</tbody></table>';
    });
  }

  // ---------- Rebalancing ----------
  function drawTrades() {
    var s = model.P[opt.objective], c = model.P.current, tr = O.trades(c.w, s.w, opt.value, opt.bps, model.m);
    var rows = tr.rows.filter(function (r) { return Math.abs(r.amount) >= 0.5; }).sort(function (a, b) { return a.amount - b.amount; });
    $('op-trades').innerHTML = '<table class="op-table"><thead><tr><th>Holding</th><th class="num">Now</th><th class="num">Target</th><th>Action</th><th class="num">Amount</th><th class="num">Cost</th></tr></thead><tbody>' +
      (rows.length ? rows.map(function (r) {
        var small = Math.abs(r.to - r.from) < 0.02;
        return '<tr' + (small ? ' class="op-small"' : '') + '><td>' + esc(model.labels[r.i]) + '</td><td class="num">' + pct(r.from, 1) + '</td><td class="num">' + pct(r.to, 1) + '</td><td>' + (r.amount > 0 ? 'Buy' : 'Sell') + (small ? ' <small>(optional, under 2 points)</small>' : '') + '</td><td class="num">' + money(Math.abs(r.amount)) + '</td><td class="num">' + money(Math.abs(r.amount) * opt.bps / 1e4) + '</td></tr>';
      }).join('') : '<tr><td colspan="6">Your portfolio already matches this objective.</td></tr>') + '</tbody></table>';
    var gain = tr.gainPerYear;
    var txt = 'Moving ' + money(opt.value) + ' to ' + name(opt.objective).toLowerCase() + ' trades ' + money(tr.traded) + ' (' + pct(tr.turnover, 0) + ' of the portfolio) and costs about ' + money(tr.cost) + ' at ' + opt.bps + ' basis points a trade. ';
    if (gain > 0) txt += 'On historical averages it adds ' + money(gain) + ' a year of expected return, so it pays for itself in ' + (tr.paybackMonths < 1 ? 'under a month' : Math.round(tr.paybackMonths) + ' month' + (Math.round(tr.paybackMonths) === 1 ? '' : 's')) + ' on paper.';
    else if (gain !== null) txt += 'It lowers expected return by ' + money(-gain) + ' a year; the case for it is lower risk: volatility goes from ' + pct(c.vol) + ' to ' + pct(s.vol) + '.';
    $('op-trade-sum').textContent = txt;
    $('op-trade-warn').textContent = 'The backtest tab is the honest check: expected returns are estimates, and the optimal mix delivered far less than it promised out of sample. Trading costs were small by comparison.';
  }

  // ---------- Glue ----------
  function sig() { return JSON.stringify([last.holdings, last.months[0], last.months.length, opt.shrink, opt.tv, capUsed, opt.floor]); }
  function render() {
    if (!last || last.error) return;
    model = build();
    $('op-error').textContent = model.error || '';
    $('op-body').hidden = !!model.error;
    if (model.error) { $('op-cap-note').textContent = ''; return; }
    $('op-tv-out').textContent = pct(opt.tv, 0);
    drawCap();
    $('op-floor-out').textContent = pct(opt.floor, 0);
    Array.prototype.forEach.call(document.querySelectorAll('[data-obj]'), function (b) { b.setAttribute('aria-pressed', String(b.dataset.obj === opt.objective)); });
    headline();
    drawApply();
    drawTab();
  }
  function drawTab() {
    Array.prototype.forEach.call(document.querySelectorAll('[data-optab]'), function (b) {
      var on = b.dataset.optab === opt.tab;
      b.setAttribute('aria-selected', String(on)); b.tabIndex = on ? 0 : -1;
      $('op-p-' + b.dataset.optab).hidden = !on;
    });
    ({ frontier: drawFrontier, allocation: drawAllocation, risk: drawRisk, mc: drawMC, backtest: drawBacktest, rebalance: drawTrades })[opt.tab]();
  }
  function num(id, lo, hi, d) { var v = Number($(id).value); return isFinite(v) ? Math.min(hi, Math.max(lo, v)) : d; }

  function init() {
    if (!$('op-body')) return;
    $('op-tv').value = Math.round(opt.tv * 100); $('op-cap').value = Math.round(opt.cap * 100); $('op-floor').value = Math.round(opt.floor * 100);
    $('op-shrink').value = String(opt.shrink); $('op-value').value = opt.value; $('op-bps').value = opt.bps;
    $('op-sims').value = String(opt.sims); $('op-years').value = opt.years; $('op-lookback').value = String(opt.lookback);
    Array.prototype.forEach.call(document.querySelectorAll('[data-obj]'), function (b) {
      b.addEventListener('click', function () { opt.objective = b.dataset.obj; render(); notify(); });
    });
    var tabs = Array.prototype.slice.call(document.querySelectorAll('[data-optab]'));
    tabs.forEach(function (b, i) {
      b.addEventListener('click', function () { opt.tab = b.dataset.optab; drawTab(); });
      b.addEventListener('keydown', function (e) {
        var j = e.key === 'ArrowRight' ? i + 1 : e.key === 'ArrowLeft' ? i - 1 : null;
        if (j === null) return;
        e.preventDefault(); var nb = tabs[(j + tabs.length) % tabs.length]; nb.focus(); nb.click();
      });
    });
    $('op-apply').addEventListener('click', apply);
    var timer;
    var onInput = function () {
      opt.tv = num('op-tv', 1, 40, 10) / 100; opt.cap = num('op-cap', 5, 100, 25) / 100; opt.floor = num('op-floor', 0, 20, 0) / 100;
      opt.shrink = Number($('op-shrink').value) || 0; opt.value = num('op-value', 1000, 1e9, 100000); opt.bps = num('op-bps', 0, 200, 10);
      opt.sims = Number($('op-sims').value) || 5000; opt.years = Math.round(num('op-years', 1, 30, 10)); opt.lookback = Number($('op-lookback').value) || 60;
      $('op-tv-out').textContent = pct(opt.tv, 0); $('op-floor-out').textContent = pct(opt.floor, 0);
      clearTimeout(timer); timer = setTimeout(function () { render(); notify(); }, 120);
    };
    ['op-tv', 'op-cap', 'op-floor', 'op-shrink', 'op-value', 'op-bps', 'op-sims', 'op-years', 'op-lookback'].forEach(function (id) { $(id).addEventListener('input', onInput); $(id).addEventListener('change', onInput); });
    $('op-tv').addEventListener('focus', function () { if (opt.objective !== 'target') { opt.objective = 'target'; render(); } });
    ['op-cap', 'op-floor'].forEach(function (id) { $(id).addEventListener('focus', function () { if (opt.objective !== 'limited') { opt.objective = 'limited'; render(); } }); });
    var rt; window.addEventListener('resize', function () { clearTimeout(rt); rt = setTimeout(function () { if (model && !model.error) drawTab(); }, 150); });
    if (last) render();
  }
  function notify() { if (last) window.PortfolioAnalyzer.writeUrl(); }
  function hash() { return '&op=' + [opt.objective, Math.round(opt.tv * 100), Math.round(opt.cap * 100), Math.round(opt.floor * 100), opt.shrink].join('~'); }
  function readHash(q) {
    if (!q.op) return;
    var p = q.op.split('~');
    if (OBJ.indexOf(p[0]) >= 0) opt.objective = p[0];
    var n = function (v, lo, hi) { v = Number(v); return isFinite(v) && v >= lo && v <= hi ? v : null; };
    if (n(p[1], 1, 40) !== null) opt.tv = n(p[1], 1, 40) / 100;
    if (n(p[2], 5, 100) !== null) opt.cap = n(p[2], 5, 100) / 100;
    if (n(p[3], 0, 20) !== null) opt.floor = n(p[3], 0, 20) / 100;
    if (p[4] === '0.5' || p[4] === '0') opt.shrink = Number(p[4]);
  }

  window.PAOptimizerUI = {
    update: function (res, c) { last = res; ctx = c; if ($('op-body')) render(); },
    fitName: fitName, isObjective: function (id) { return OBJ.indexOf(id) >= 0; },
    hash: hash, readHash: function (q) { readHash(q); if ($('op-tv')) { $('op-tv').value = Math.round(opt.tv * 100); $('op-cap').value = Math.round(opt.cap * 100); $('op-floor').value = Math.round(opt.floor * 100); $('op-shrink').value = String(opt.shrink); } }
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
