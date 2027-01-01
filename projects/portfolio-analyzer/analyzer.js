// Portfolio analyzer for portfolio.html. Plain JavaScript, no libraries, nothing leaves the browser.
// Data: window.PA_DATA from data.js (monthly total returns in percent, built by build.py).
// projects/portfolio-analyzer/checks.py recomputes every statistic in Python and compares.
(function () {
  'use strict';

  var D = window.PA_DATA;
  var BENCH = 'us_market', RF = 'cash';
  var MAX_HOLDINGS = 10;
  var MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  var Y0 = Number(D.first.slice(0, 4)), M0 = Number(D.first.slice(5, 7)) - 1;

  var PRESETS = {
    multi: { label: 'Eight asset mix', h: [['us_large', 30], ['us_small', 10], ['dev_ex_us', 15], ['emerging', 5], ['bonds_10y', 20], ['bonds_2y', 10], ['utilities', 5], ['energy', 5]] },
    sixty: { label: '60/40', h: [['us_market', 60], ['bonds_10y', 40]] },
    global: { label: 'Global stocks', h: [['us_market', 60], ['dev_ex_us', 30], ['emerging', 10]] },
    three: { label: 'Three fund', h: [['us_market', 50], ['dev_ex_us', 20], ['bonds_10y', 30]] },
    tech: { label: 'Tech heavy', h: [['tech', 50], ['us_growth', 30], ['us_market', 20]] },
    defensive: { label: 'Defensive', h: [['staples', 25], ['utilities', 25], ['health', 25], ['bonds_10y', 25]] }
  };

  // ---------- Pure calculations (also run by checks.py through Node) ----------

  function yearOf(i) { return Y0 + Math.floor((M0 + i) / 12); }
  function monthOf(i) { return (M0 + i) % 12; }
  function label(i) { return MONTHS[monthOf(i)] + ' ' + yearOf(i); }
  function indexOf(year, month) { return (year - Y0) * 12 + month - M0; }

  function mean(a) { var s = 0; for (var i = 0; i < a.length; i++) s += a[i]; return s / a.length; }
  function cov(a, b) {
    var ma = mean(a), mb = mean(b), s = 0;
    for (var i = 0; i < a.length; i++) s += (a[i] - ma) * (b[i] - mb);
    return s / (a.length - 1);
  }
  function sd(a) { return Math.sqrt(cov(a, a)); }

  // Simulate the portfolio. w: weights summing to 1. R: one array of decimal returns per holding.
  // rebalance: 'm' every month, 'y' every December, 'n' never (buy and hold).
  function portfolioReturns(w, R, rebalance) {
    var n = R[0].length, k = w.length, v = w.slice(), out = [];
    for (var t = 0; t < n; t++) {
      var before = 0, after = 0;
      for (var j = 0; j < k; j++) { before += v[j]; v[j] *= 1 + R[j][t]; after += v[j]; }
      out.push(after / before - 1);
      if (rebalance === 'm' || (rebalance === 'y' && R.months && monthOf(R.months[t]) === 11)) {
        for (j = 0; j < k; j++) v[j] = w[j] * after;
      }
    }
    return out;
  }

  function stats(r, rf, mkt, months) {
    var n = r.length, wealth = 1, peak = 1, peakAt = -1, dd = 0, ddPeak = -1, ddTrough = -1;
    var path = [], under = [], neg = 0;
    for (var t = 0; t < n; t++) {
      wealth *= 1 + r[t];
      if (r[t] < 0) neg++;
      if (wealth > peak) { peak = wealth; peakAt = t; }
      var d = wealth / peak - 1;
      if (d < dd) { dd = d; ddPeak = peakAt; ddTrough = t; }
      path.push(wealth); under.push(d);
    }
    var recovered = -1;
    if (ddTrough >= 0) {
      var level = ddPeak < 0 ? 1 : path[ddPeak];
      for (t = ddTrough + 1; t < n; t++) if (path[t] >= level) { recovered = t; break; }
    }
    var ex = r.map(function (x, i) { return x - rf[i]; });
    var years = {};
    for (t = 0; t < n; t++) {
      var y = yearOf(months[t]);
      if (!years[y]) years[y] = { g: 1, m: 0 };
      years[y].g *= 1 + r[t]; years[y].m++;
    }
    var full = Object.keys(years).filter(function (y) { return years[y].m === 12; })
      .map(function (y) { return { year: Number(y), r: years[y].g - 1 }; });
    var worst = null, best = null;
    full.forEach(function (o) {
      if (!worst || o.r < worst.r) worst = o;
      if (!best || o.r > best.r) best = o;
    });
    return {
      months: n,
      growth: wealth,
      cagr: Math.pow(wealth, 12 / n) - 1,
      vol: sd(r) * Math.sqrt(12),
      sharpe: mean(ex) * 12 / (sd(ex) * Math.sqrt(12)),
      beta: cov(r, mkt) / cov(mkt, mkt),
      maxdd: dd,
      ddPeak: ddPeak, ddTrough: ddTrough, ddRecovered: recovered,
      worst: worst, best: best,
      negShare: neg / n,
      path: path, under: under, years: full
    };
  }

  // holdings: [{key, weight}] with weights in percent. opts: {start, end, rebalance, series}
  // series: optional extra {key: array of percent returns, NaN where missing}.
  function compute(holdings, opts) {
    var series = function (k) { return (opts.series && opts.series[k]) || D.r[k]; };
    var hs = holdings.filter(function (h) { return h.weight > 0 && series(h.key); });
    if (!hs.length) return { error: 'Add at least one holding with a weight above zero.' };
    var total = hs.reduce(function (s, h) { return s + h.weight; }, 0);
    var w = hs.map(function (h) { return h.weight / total; });
    var months = [];
    for (var t = Math.max(0, opts.start); t <= Math.min(D.n - 1, opts.end); t++) {
      var ok = hs.every(function (h) { var v = series(h.key)[t]; return v !== null && isFinite(v); });
      if (ok) months.push(t);
    }
    // Keep the longest unbroken run of months where every holding has data.
    var runStart = 0, bestStart = 0, bestLen = 0;
    for (var i = 0; i <= months.length; i++) {
      if (i === months.length || (i > runStart && months[i] !== months[i - 1] + 1)) {
        if (i - runStart > bestLen) { bestLen = i - runStart; bestStart = runStart; }
        runStart = i;
      }
    }
    months = months.slice(bestStart, bestStart + bestLen);
    if (months.length < 24) return { error: 'The holdings share fewer than 24 months of data in this period, too few for reliable statistics.' };
    var pick = function (k) { return months.map(function (t) { return series(k)[t] / 100; }); };
    var R = hs.map(function (h) { return pick(h.key); });
    R.months = months;
    var rf = pick(RF), mkt = pick(BENCH);
    var port = portfolioReturns(w, R, opts.rebalance || 'm');
    var ps = stats(port, rf, mkt, months), bs = stats(mkt, rf, mkt, months);
    // Covariance and correlation of the holdings, and each holding's share of portfolio variance
    // (weight times its covariance with the portfolio, divided by portfolio variance).
    var k = R.length, C = [], corr = [];
    for (i = 0; i < k; i++) { C.push([]); corr.push([]); for (var j = 0; j < k; j++) C[i].push(cov(R[i], R[j])); }
    for (i = 0; i < k; i++) for (j = 0; j < k; j++) corr[i].push(C[i][j] / Math.sqrt(C[i][i] * C[j][j]));
    var Cw = C.map(function (row) { return row.reduce(function (s, c, j) { return s + c * w[j]; }, 0); });
    var pv = Cw.reduce(function (s, c, i) { return s + w[i] * c; }, 0);
    var risk = hs.map(function (h, i) {
      return { key: h.key, weight: w[i], riskShare: w[i] * Cw[i] / pv, vol: Math.sqrt(C[i][i] * 12) };
    });
    return {
      months: months, holdings: hs, weights: w, weightTotal: total,
      port: port, mkt: mkt, rf: rf, p: ps, b: bs, corr: corr, risk: risk,
      exAnteVol: Math.sqrt(pv * 12)
    };
  }

  // Optimiser weights (decimals adding to 1) as percents with one decimal that add to exactly 100.
  // The largest remainders are rounded up, so no weight passes a whole percent cap or floor.
  function roundWeights(w) {
    var raw = w.map(function (x) { return Math.max(0, x) * 1000; });
    var out = raw.map(function (x) { return Math.floor(x + 1e-6); });
    var left = 1000 - out.reduce(function (s, x) { return s + x; }, 0);
    raw.map(function (x, i) { return [x - out[i], i]; }).sort(function (a, b) { return b[0] - a[0]; })
      .slice(0, Math.max(0, left)).forEach(function (p) { out[p[1]]++; });
    return out.map(function (x) { return x / 10; });
  }

  var api = { compute: compute, stats: stats, roundWeights: roundWeights, PRESETS: PRESETS, label: label, indexOf: indexOf, refresh: function () { if (typeof update === 'function') update(); } };
  window.PortfolioAnalyzer = api;
  if (typeof document === 'undefined') return;

  // ---------- Page ----------

  var $ = function (id) { return document.getElementById(id); };
  var pct = function (x, d) { return isFinite(x) ? (x * 100).toFixed(d === undefined ? 1 : d) + '%' : 'n/a'; };
  var money = function (x) { return '$' + Math.round(x).toLocaleString('en-US'); };
  var esc = function (s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); };

  var custom = {};       // key -> percent returns aligned to D (NaN where missing)
  var customAssets = []; // {key, label, group}
  var assets = function () { return D.assets.concat(customAssets); };
  var assetLabel = function (k) { var a = assets().filter(function (x) { return x.key === k; })[0]; return a ? a.label : k; };
  var state = { holdings: PRESETS.multi.h.map(function (h) { return { key: h[0], weight: h[1] }; }), start: Y0, end: yearOf(D.n - 1), rebalance: 'm' };
  var last = null;

  // Optimised weights in use. applied = {fit, edited, from}: fit says which objective and months the
  // weights came from, from is what to go back to ({holdings, applied}). Until the visitor edits them,
  // the optimiser keeps measuring from the original weights, so dropped holdings stay on its menu.
  var applied = null, restored = false;
  function copy(hs) { return hs.map(function (h) { return { key: h.key, weight: h.weight }; }); }
  function inUse() { return applied && !applied.edited; }
  function markWas() {
    var total = applied.from.holdings.reduce(function (s, h) { return s + h.weight; }, 0);
    state.holdings.forEach(function (h, i) { h.was = applied.from.holdings[i].weight / total; });
  }
  // w: decimals, one per holding with a weight above zero in the original mix.
  function applyWeights(w, fit) {
    var from = inUse() ? applied.from : { holdings: copy(state.holdings), applied: applied };
    var pcts = roundWeights(w), j = 0;
    state.holdings = from.holdings.map(function (h) { return { key: h.key, weight: h.weight > 0 ? pcts[j++] : 0 }; });
    applied = { fit: fit, edited: false, from: from }; restored = false;
    markWas(); renderHoldings(); update();
  }
  function restoreWeights() {
    if (!applied) return;
    var from = applied.from;
    state.holdings = copy(from.holdings); applied = from.applied; restored = true;
    renderHoldings(); update();
  }
  function forgetApplied() { applied = null; restored = false; }
  function edited() { if (applied) applied.edited = true; restored = false; }
  api.applyWeights = applyWeights; api.restoreWeights = restoreWeights; api.writeUrl = writeUrl;
  // The weights in use, in the order applyWeights takes them, or null.
  api.appliedWeights = function () {
    return inUse() ? state.holdings.filter(function (h, i) { return applied.from.holdings[i].weight > 0; }).map(function (h) { return h.weight; }) : null;
  };
  function renderApplied() {
    var fit = applied && applied.fit;
    $('pa-applied').hidden = !applied && !restored;
    $('pa-restore').hidden = !applied;
    $('pa-rows').classList.toggle('compared', !!inUse());
    $('pa-applied-h').textContent = !applied ? 'Your weights are back' : applied.edited ? 'Optimised weights, edited by you' : 'Optimised weights in use';
    $('pa-applied-t').textContent = !applied ? '' : applied.edited ? 'The optimiser now starts from this mix.'
      : window.PAOptimizerUI.fitName(fit) + ', fitted to ' + label(fit.a) + ' to ' + label(fit.b) + '. Change the years below to see how they did outside the period they were fitted to.';
  }

  function assetOptions(sel) {
    var groups = {};
    assets().forEach(function (a) { (groups[a.group] = groups[a.group] || []).push(a); });
    return Object.keys(groups).map(function (g) {
      return '<optgroup label="' + esc(g) + '">' + groups[g].map(function (a) {
        return '<option value="' + esc(a.key) + '"' + (a.key === sel ? ' selected' : '') + '>' + esc(a.label) + '</option>';
      }).join('') + '</optgroup>';
    }).join('');
  }

  function renderHoldings() {
    $('pa-rows').innerHTML = state.holdings.map(function (h, i) {
      return '<div class="pa-row">' +
        '<select aria-label="Holding ' + (i + 1) + '" data-i="' + i + '" data-f="key">' + assetOptions(h.key) + '</select>' +
        '<label class="pa-w"><span class="sr-only">Weight of holding ' + (i + 1) + ' in percent</span><input type="number" inputmode="decimal" min="0" max="100" step="5" value="' + h.weight + '" data-i="' + i + '" data-f="weight"><span aria-hidden="true">%</span></label>' +
        '<button type="button" class="btn pa-x" data-del="' + i + '" aria-label="Remove ' + esc(assetLabel(h.key)) + '"' + (state.holdings.length === 1 ? ' disabled' : '') + '>×</button>' +
        '<span class="pa-wbar" aria-hidden="true"><i></i>' + (h.was === undefined ? '' : '<b style="left:' + (100 * h.was).toFixed(1) + '%"></b>') + '</span>' +
        (h.was === undefined ? '' : '<span class="pa-was">was ' + Math.round(1000 * h.was) / 10 + '%</span>') + '</div>';
    }).join('');
    $('pa-add').disabled = state.holdings.length >= MAX_HOLDINGS;
  }

  function renderYears() {
    var opts = function (sel) {
      var s = '';
      for (var y = Y0; y <= yearOf(D.n - 1); y++) s += '<option' + (y === sel ? ' selected' : '') + '>' + y + '</option>';
      return s;
    };
    $('pa-start').innerHTML = opts(state.start);
    $('pa-end').innerHTML = opts(state.end);
    $('pa-rebal').value = state.rebalance;
  }

  function markPreset() {
    var sig = JSON.stringify(state.holdings.map(function (h) { return [h.key, h.weight]; }));
    Array.prototype.forEach.call(document.querySelectorAll('[data-preset]'), function (b) {
      b.setAttribute('aria-pressed', String(JSON.stringify(PRESETS[b.dataset.preset].h) === sig));
    });
  }

  function update() {
    markPreset();
    var total = state.holdings.reduce(function (s, h) { return s + (h.weight > 0 ? h.weight : 0); }, 0);
    var tEl = $('pa-total');
    tEl.textContent = 'Total ' + (Math.round(total * 100) / 100) + '%' + (Math.abs(total - 100) > 0.01 && total > 0 ? ', scaled to 100%' : '');
    tEl.className = 'pa-total' + (Math.abs(total - 100) > 0.01 ? ' warn' : '');
    // Thin bar under each holding: its share of the portfolio after scaling to 100%.
    Array.prototype.forEach.call(document.querySelectorAll('#pa-rows .pa-wbar i'), function (bar, i) {
      var w = state.holdings[i] && state.holdings[i].weight > 0 && total > 0 ? state.holdings[i].weight / total : 0;
      bar.style.width = (100 * w).toFixed(1) + '%';
    });
    var s = Math.min(state.start, state.end), e = Math.max(state.start, state.end);
    var opts = {
      start: Math.max(0, indexOf(s, 0)), end: Math.min(D.n - 1, indexOf(e, 11)),
      rebalance: state.rebalance, series: custom
    };
    renderApplied();
    // With optimised weights in use, the original mix is the yardstick, over exactly the same months.
    var before = inUse() ? compute(applied.from.holdings, opts) : null;
    if (before && !before.error) { opts.start = before.months[0]; opts.end = before.months[before.months.length - 1]; }
    var res = before && before.error ? before : compute(state.holdings, opts);
    res.before = before;
    last = res;
    $('pa-error').textContent = res.error || '';
    $('pa-results').hidden = !!res.error;
    $('pa-more').hidden = !!res.error;
    if (res.error) return;
    var p = res.p, b = res.b, m = res.months;
    var period = label(m[0]) + ' to ' + label(m[m.length - 1]);
    $('pa-headline').textContent = headline(res);
    $('pa-sub').textContent = period + ', ' + m.length + ' months, ' +
      { m: 'rebalanced every month', y: 'rebalanced every December', n: 'bought and held, never rebalanced' }[state.rebalance] +
      '. Compared with ' + (before ? 'your original weights' : 'the whole US stock market') + '.';
    var rows = [
      ['$10,000 grew to', money(10000 * p.growth), money(10000 * b.growth)],
      ['Return a year', pct(p.cagr), pct(b.cagr)],
      ['Volatility (sigma)', pct(p.vol), pct(b.vol)],
      ['Sharpe ratio', p.sharpe.toFixed(2), b.sharpe.toFixed(2)],
      ['Beta to US market', p.beta.toFixed(2), '1.00'],
      ['Maximum drawdown', pct(p.maxdd), pct(b.maxdd)],
      ['Worst calendar year', p.worst ? pct(p.worst.r) + ' (' + p.worst.year + ')' : 'n/a', b.worst ? pct(b.worst.r) + ' (' + b.worst.year + ')' : 'n/a'],
      ['Best calendar year', p.best ? pct(p.best.r) + ' (' + p.best.year + ')' : 'n/a', b.best ? pct(b.best.r) + ' (' + b.best.year + ')' : 'n/a'],
      ['Months with a loss', pct(p.negShare, 0), pct(b.negShare, 0)]
    ];
    var o = before && before.p;
    var was = o && [money(10000 * o.growth), pct(o.cagr), pct(o.vol), o.sharpe.toFixed(2), o.beta.toFixed(2), pct(o.maxdd)];
    $('pa-kpis').innerHTML = rows.slice(0, 6).map(function (r, i) {
      return '<div><dt>' + r[0] + '</dt><dd>' + r[1] + '</dd><dd class="pa-vs">' + (was ? 'Your weights ' + was[i] : 'Market ' + r[2]) + '</dd></div>';
    }).join('');
    $('pa-leg-before').hidden = !was;
    $('pa-leg-port').textContent = was ? 'Optimised weights' : 'Your portfolio';
    $('pa-stats').innerHTML = rows.map(function (r) {
      return '<tr><td>' + r[0] + '</td><td class="num">' + r[1] + '</td><td class="num">' + r[2] + '</td></tr>';
    }).join('');
    $('pa-ddnote').textContent = ddText(p, m, 'This portfolio') + ' ' + ddText(b, m, 'The market');
    drawGrowth(res); drawDrawdown(res); drawRisk(res); drawCorr(res); drawYears(res);
    // The optimiser (optimizer-ui.js) uses these holdings as its menu and their weights as the start.
    if (window.PAOptimizerUI) window.PAOptimizerUI.update(before || res, { series: function (k) { return custom[k] || D.r[k]; }, label: assetLabel, monthLabel: label, monthOf: monthOf, indexOf: indexOf });
    writeUrl();
  }

  function ddText(s, m, who) {
    if (s.ddTrough < 0) return who + ' never fell below its starting value.';
    var from = s.ddPeak < 0 ? label(m[0]) : label(m[s.ddPeak]);
    var txt = who + ' fell ' + pct(-s.maxdd, 0) + ' from ' + from + ' to ' + label(m[s.ddTrough]);
    if (s.ddRecovered >= 0) {
      var n = s.ddRecovered - s.ddTrough;
      return txt + ' and needed ' + n + ' more month' + (n === 1 ? '' : 's') + ' to get back to its old high.';
    }
    return txt + ' and had not recovered by the end of the period.';
  }

  function headline(res) {
    var p = res.p, b = res.b;
    var s = 'This portfolio returned ' + pct(p.cagr) + ' a year with ' + pct(p.vol) + ' volatility, against ' +
      pct(b.cagr) + ' and ' + pct(b.vol) + ' for the US stock market. ';
    var top = res.risk.slice().sort(function (a, c) { return (c.riskShare - c.weight) - (a.riskShare - a.weight); })[0];
    if (res.risk.length > 1 && top.riskShare - top.weight > 0.05) {
      s += assetLabel(top.key) + ' is ' + pct(top.weight, 0) + ' of the money but ' + pct(top.riskShare, 0) + ' of the risk.';
    } else if (p.maxdd > b.maxdd + 0.05) {
      s += 'Its worst fall was ' + pct(-p.maxdd, 0) + ', against ' + pct(-b.maxdd, 0) + ' for the market.';
    } else {
      s += 'Its worst fall was ' + pct(-p.maxdd, 0) + '.';
    }
    return s;
  }

  // ---------- Charts (SVG drawn at the container's real width so text stays readable) ----------

  function width(el) { return Math.max(320, Math.min(1100, el.clientWidth || 700)); }
  function niceLogTicks(lo, hi) {
    var out = [], steps = [1, 2, 5];
    for (var e = Math.floor(Math.log10(lo)); e <= Math.ceil(Math.log10(hi)); e++) {
      steps.forEach(function (s) { var v = s * Math.pow(10, e); if (v >= lo * 0.999 && v <= hi * 1.001) out.push(v); });
    }
    return out;
  }
  function shortMoney(v) { return v >= 1e6 ? '$' + (v / 1e6) + 'M' : '$' + (v / 1e3) + 'k'; }
  function yearTicks(m, x) {
    // Pick the smallest step that keeps year labels at least 48 pixels apart.
    var pxPerYear = Math.abs(x(m.length - 1) - x(0)) / Math.max(1, m.length / 12), out = '';
    var step = [1, 2, 5, 10, 20].filter(function (s) { return s * pxPerYear >= 48; })[0] || 20;
    for (var i = 0; i < m.length; i++) {
      if (monthOf(m[i]) === 0 && yearOf(m[i]) % step === 0) out += '<text class="ci-tick" x="' + x(i) + '" y="__Y__" text-anchor="middle">' + yearOf(m[i]) + '</text>';
    }
    return out;
  }
  function line(vals, x, y) {
    return vals.map(function (v, i) { return (i ? 'L' : 'M') + x(i).toFixed(1) + ',' + y(v).toFixed(1); }).join('');
  }

  function drawGrowth(res) {
    var el = $('pa-growth'), W = width(el), H = Math.round(Math.min(360, Math.max(240, W * 0.45)));
    var L = 54, Rm = W < 500 ? 70 : 96, T = 14, B = 28, n = res.months.length;
    var pv = [10000].concat(res.p.path.map(function (v) { return v * 10000; }));
    var bv = [10000].concat(res.b.path.map(function (v) { return v * 10000; }));
    var ov = res.before ? [10000].concat(res.before.p.path.map(function (v) { return v * 10000; })) : null;
    var all = pv.concat(bv, ov || []), lo = Math.min.apply(null, all), hi = Math.max.apply(null, all);
    var lmin = Math.log(lo * 0.95), lmax = Math.log(hi * 1.05);
    var x = function (i) { return L + (W - L - Rm) * i / n; };
    var y = function (v) { return T + (H - T - B) * (1 - (Math.log(v) - lmin) / (lmax - lmin)); };
    var g = '';
    niceLogTicks(lo * 0.95, hi * 1.05).forEach(function (v) {
      g += '<line class="ci-grid" x1="' + L + '" x2="' + (W - Rm) + '" y1="' + y(v) + '" y2="' + y(v) + '"/>' +
        '<text class="ci-tick" x="' + (L - 6) + '" y="' + (y(v) + 4) + '" text-anchor="end">' + shortMoney(v) + '</text>';
    });
    g += yearTicks(res.months, function (i) { return x(i + 1); }).replace(/__Y__/g, H - 8);
    var pd = res.p.ddTrough;
    if (pd >= 0) {
      g += '<circle class="pa-dot" cx="' + x(pd + 1) + '" cy="' + y(pv[pd + 1]) + '" r="4"/>' +
        '<text class="pa-note" x="' + x(pd + 1) + '" y="' + (y(pv[pd + 1]) + 18) + '" text-anchor="middle">' + pct(res.p.maxdd, 0) + ' low</text>';
    }
    if (ov) g += '<path class="pa-before" d="' + line(ov, x, y) + '"/>';
    g += '<path class="pa-mkt" d="' + line(bv, x, y) + '"/><path class="pa-port" d="' + line(pv, x, y) + '"/>';
    var ends = [[pv[n], 'port', ov ? 'Optimised' : 'Portfolio'], [bv[n], 'mkt', 'US market']];
    if (ov) ends.push([ov[n], 'before', 'Your weights']);
    ends = ends.map(function (e) { return { y: y(e[0]), v: e[0], cls: e[1], t: e[2] }; }).sort(function (a, b) { return a.y - b.y; });
    // Push labels closer than 30 pixels apart, equally in both directions.
    for (var pass = 0; pass < 30; pass++) for (var i = 1; i < ends.length; i++) {
      var gap = 30 - (ends[i].y - ends[i - 1].y);
      if (gap > 0) { ends[i - 1].y -= gap / 2; ends[i].y += gap / 2; }
    }
    ends.forEach(function (e) {
      g += '<text class="pa-end ' + e.cls + '" x="' + (W - Rm + 6) + '" y="' + e.y + '"><tspan x="' + (W - Rm + 6) + '">' + shortMoneyRound(e.v) + '</tspan><tspan x="' + (W - Rm + 6) + '" dy="13" class="ci-tick">' + e.t + '</tspan></text>';
    });
    el.innerHTML = '<svg viewBox="0 0 ' + W + ' ' + H + '" width="' + W + '" height="' + H + '" role="img" aria-label="Growth of $10,000 in the portfolio and the US stock market, log scale">' + g + '</svg>';
  }
  function shortMoneyRound(v) { return v >= 1e6 ? '$' + (v / 1e6).toFixed(1) + 'M' : '$' + Math.round(v / 1e3) + 'k'; }

  function drawDrawdown(res) {
    var el = $('pa-dd'), W = width(el), H = Math.round(Math.min(220, Math.max(160, W * 0.26)));
    var L = 54, Rm = W < 500 ? 70 : 96, T = 10, B = 26, n = res.months.length;
    var lo = Math.min(res.p.maxdd, res.b.maxdd), floor = -Math.ceil(-lo * 10) / 10 || -0.1;
    var x = function (i) { return L + (W - L - Rm) * (i + 1) / n; };
    var y = function (v) { return T + (H - T - B) * (v / floor); };
    var g = '';
    for (var v = 0; v >= floor - 1e-9; v -= floor < -0.5 ? 0.2 : 0.1) {
      g += '<line class="ci-grid" x1="' + L + '" x2="' + (W - Rm) + '" y1="' + y(v) + '" y2="' + y(v) + '"/>' +
        '<text class="ci-tick" x="' + (L - 6) + '" y="' + (y(v) + 4) + '" text-anchor="end">' + Math.round(v * 100) + '%</text>';
    }
    g += yearTicks(res.months, x).replace(/__Y__/g, H - 6);
    g += '<path class="pa-ddarea" d="M' + x(-1) + ',' + y(0) + line(res.p.under, x, y).replace(/^M/, 'L') + 'L' + x(n - 1) + ',' + y(0) + 'Z"/>';
    g += '<path class="pa-mkt thin" d="' + line(res.b.under, x, y) + '"/>';
    el.innerHTML = '<svg viewBox="0 0 ' + W + ' ' + H + '" width="' + W + '" height="' + H + '" role="img" aria-label="Drawdown from the previous high, portfolio and US market">' + g + '</svg>';
  }

  function drawRisk(res) {
    var rows = res.risk.slice().sort(function (a, b) { return b.riskShare - a.riskShare; });
    var max = Math.max.apply(null, rows.map(function (r) { return Math.max(r.weight, r.riskShare); }));
    $('pa-risk').innerHTML = rows.map(function (r) {
      var bar = function (v, cls) {
        return '<span class="pa-bar ' + cls + '" style="width:' + Math.max(0, v / max * 100).toFixed(1) + '%"></span><span class="pa-bv">' + pct(v, 0) + '</span>';
      };
      return '<div class="pa-rrow"><div class="pa-rname">' + esc(assetLabel(r.key)) + ' <span class="pa-rvol">sigma ' + pct(r.vol, 0) + '</span></div>' +
        '<div class="pa-rbars"><div>' + bar(r.weight, 'w') + '</div><div>' + bar(Math.max(0, r.riskShare), 'r') + '</div></div></div>';
    }).join('');
    var top = rows[0];
    $('pa-risk-title').textContent = res.risk.length === 1
      ? 'One holding carries all of the risk'
      : assetLabel(top.key) + ' carries ' + pct(top.riskShare, 0) + ' of the risk on ' + pct(top.weight, 0) + ' of the money';
  }

  function corrColor(c) {
    // Green for positive, ochre for negative, faded toward zero.
    var a = Math.min(1, Math.abs(c));
    return c >= 0 ? 'rgba(47,107,80,' + (0.12 + 0.78 * a).toFixed(2) + ')' : 'rgba(196,150,60,' + (0.12 + 0.78 * a).toFixed(2) + ')';
  }
  function drawCorr(res) {
    var k = res.holdings.length, h = res.holdings;
    if (k < 2) { $('pa-corr').innerHTML = '<p class="ci-sub">Add a second holding to see how they move together.</p>'; $('pa-corr-title').textContent = 'How the holdings move together'; return; }
    var s = '<table class="pa-heat"><thead><tr><th></th>' + h.map(function (_, j) { return '<th scope="col">' + (j + 1) + '</th>'; }).join('') + '</tr></thead><tbody>';
    for (var i = 0; i < k; i++) {
      s += '<tr><th scope="row"><span>' + (i + 1) + '</span> ' + esc(assetLabel(h[i].key)) + '</th>';
      for (var j = 0; j < k; j++) {
        var c = res.corr[i][j];
        s += '<td style="background:' + corrColor(c) + '" class="' + (Math.abs(c) > 0.55 ? 'dark' : '') + '">' + c.toFixed(2) + '</td>';
      }
      s += '</tr>';
    }
    $('pa-corr').innerHTML = s + '</tbody></table>';
    var lo = { v: 2 }, hi = { v: -2 };
    for (i = 0; i < k; i++) for (j = i + 1; j < k; j++) {
      if (res.corr[i][j] < lo.v) lo = { v: res.corr[i][j], i: i, j: j };
      if (res.corr[i][j] > hi.v) hi = { v: res.corr[i][j], i: i, j: j };
    }
    $('pa-corr-title').textContent = lo.v < 0.5
      ? assetLabel(h[lo.i].key) + ' and ' + assetLabel(h[lo.j].key) + ' diversify each other best (correlation ' + lo.v.toFixed(2) + ')'
      : 'Every pair moves closely together (lowest correlation ' + lo.v.toFixed(2) + '), so diversification is limited';
  }

  function drawYears(res) {
    var bmap = {}; res.b.years.forEach(function (o) { bmap[o.year] = o.r; });
    $('pa-years').innerHTML = res.p.years.map(function (o) {
      var d = o.r - bmap[o.year];
      return '<tr><td class="num">' + o.year + '</td><td class="num' + (o.r < 0 ? ' neg' : '') + '">' + pct(o.r) + '</td><td class="num' + (bmap[o.year] < 0 ? ' neg' : '') + '">' + pct(bmap[o.year]) + '</td><td class="num">' + (d >= 0 ? '+' : '') + (d * 100).toFixed(1) + '</td></tr>';
    }).join('');
  }

  // ---------- Links, downloads and uploads ----------

  function writeUrl() {
    if (customAssets.length) return; // uploaded data cannot go in a link
    var list = function (hs) { return hs.map(function (h) { return h.key + ':' + h.weight; }).join(','); };
    var f = applied && applied.fit;
    var q = 'h=' + list(state.holdings) +
      (f ? '&was=' + list(applied.from.holdings) + '&fit=' + [f.obj, f.tv, f.cap, f.floor, f.a, f.b, applied.edited ? 1 : 0].join('~') : '') +
      '&s=' + state.start + '&e=' + state.end + '&rb=' + state.rebalance +
      (window.PAOptimizerUI ? window.PAOptimizerUI.hash() : '');
    history.replaceState(null, '', '#' + q);
  }
  function readUrl() {
    var q = {};
    location.hash.replace(/^#/, '').split('&').forEach(function (kv) { var p = kv.split('='); if (p[1]) q[p[0]] = decodeURIComponent(p[1]); });
    var parse = function (v) {
      return (v || '').split(',').map(function (s) { var p = s.split(':'); return { key: p[0], weight: Number(p[1]) }; })
        .filter(function (h) { return D.r[h.key] && isFinite(h.weight) && h.weight >= 0; }).slice(0, MAX_HOLDINGS);
    };
    var hs = parse(q.h), was = parse(q.was), f = (q.fit || '').split('~');
    if (hs.length) state.holdings = hs;
    // Optimised weights in the link: bring back the way to the original weights too.
    var nums = f.slice(1).map(Number), known = window.PAOptimizerUI && window.PAOptimizerUI.isObjective(f[0]);
    var valid = known && nums.length === 6 && nums.every(function (v) { return isFinite(v) && v >= 0; }) && nums[3] <= nums[4] && nums[4] < D.n;
    if (hs.length && valid && was.some(function (h) { return h.weight > 0; })) {
      var same = was.length === hs.length && was.every(function (h, i) { return h.key === hs[i].key; });
      applied = { fit: { obj: f[0], tv: nums[0], cap: nums[1], floor: nums[2], a: nums[3], b: nums[4] }, edited: nums[5] === 1 || !same, from: { holdings: was, applied: null } };
      if (!applied.edited) markWas();
    }
    var yr = function (v, d) { v = Number(v); return isFinite(v) && v >= Y0 && v <= yearOf(D.n - 1) ? v : d; };
    state.start = yr(q.s, state.start); state.end = yr(q.e, state.end);
    if (q.rb && /^[myn]$/.test(q.rb)) state.rebalance = q.rb;
    if (window.PAOptimizerUI) window.PAOptimizerUI.readHash(q);
  }

  function download(name, text) {
    var a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([text], { type: 'text/csv' }));
    a.download = name; document.body.appendChild(a); a.click(); a.remove();
    setTimeout(function () { URL.revokeObjectURL(a.href); }, 1000);
  }

  function parseDate(s) {
    s = s.trim().replace(/^"|"$/g, '');
    var m = s.match(/^(\d{4})[-\/.](\d{1,2})(?:[-\/.](\d{1,2}))?/);
    if (m) return { y: +m[1], m: +m[2] - 1 };
    m = s.match(/^(\d{1,2})\/(\d{1,2})\/(\d{4})/); // US style month/day/year
    if (m) return { y: +m[3], m: +m[1] - 1 };
    return null;
  }

  function loadCsv(text, kind) {
    var lines = text.replace(/\r/g, '').split('\n').filter(function (l) { return l.trim(); });
    if (lines.length < 3) throw new Error('The file needs a header row and at least two rows of data.');
    var delim = lines[0].indexOf(';') >= 0 ? ';' : lines[0].indexOf('\t') >= 0 ? '\t' : ',';
    var head = lines[0].split(delim).map(function (s) { return s.trim().replace(/^"|"$/g, ''); });
    if (head.length < 2) throw new Error('Expected a date column followed by one column per holding.');
    var cols = head.slice(1, 1 + MAX_HOLDINGS);
    var byMonth = cols.map(function () { return {}; }); // month index -> last value in that month
    var bad = 0;
    lines.slice(1).forEach(function (l) {
      var p = l.split(delim), d = parseDate(p[0] || '');
      if (!d || d.m < 0 || d.m > 11) { bad++; return; }
      var t = indexOf(d.y, d.m);
      cols.forEach(function (_, j) {
        var v = parseFloat(String(p[j + 1] || '').replace(/[$%\s"]/g, ''));
        if (isFinite(v)) byMonth[j][t] = v; // rows are read in order, so the last value in a month wins
      });
    });
    if (bad > lines.length / 2) throw new Error('Could not read the dates. Use 2024-01-31, 2024-01 or 01/31/2024.');
    customAssets = []; custom = {};
    var loaded = [];
    cols.forEach(function (name, j) {
      var arr = []; for (var t = 0; t < D.n; t++) arr.push(NaN);
      var ts = Object.keys(byMonth[j]).map(Number).sort(function (a, b) { return a - b; });
      if (kind === 'prices') {
        // Month end price, sorted by date, so rows can come newest first (as many exports do).
        ts.forEach(function (t) { if (t >= 1 && t < D.n && byMonth[j][t - 1] > 0) arr[t] = (byMonth[j][t] / byMonth[j][t - 1] - 1) * 100; });
      } else {
        ts.forEach(function (t) { if (t >= 0 && t < D.n) arr[t] = byMonth[j][t]; });
      }
      var count = arr.filter(isFinite).length;
      if (count >= 2) {
        var key = 'u' + j;
        custom[key] = arr;
        customAssets.push({ key: key, label: name || 'Column ' + (j + 2), group: 'Your file' });
        loaded.push(name + ' (' + count + ' months)');
      }
    });
    if (!loaded.length) throw new Error('No column had two or more months of usable data inside ' + label(0) + ' to ' + label(D.n - 1) + '.');
    state.holdings = customAssets.map(function (a) { return { key: a.key, weight: Math.round(10000 / customAssets.length) / 100 }; });
    history.replaceState(null, '', location.pathname);
    return 'Loaded ' + loaded.join(', ') + '. Your file stays in this browser and is never uploaded. Add index holdings below to mix them in.';
  }

  function template() {
    // Fictional month end prices for two made up funds, to show the expected layout.
    var out = ['date,Fund A,Fund B'], a = 100, b = 50;
    for (var t = indexOf(2019, 11); t < D.n; t++) {
      var y = yearOf(t), m = monthOf(t) + 1, last = new Date(Date.UTC(y, m, 0)).getUTCDate();
      out.push(y + '-' + (m < 10 ? '0' : '') + m + '-' + last + ',' + a.toFixed(2) + ',' + b.toFixed(2));
      a *= 1 + 0.008 + 0.04 * Math.sin(t * 1.7); b *= 1 + 0.004 + 0.02 * Math.cos(t * 0.9);
    }
    return out.join('\n') + '\n';
  }

  function init() {
    readUrl(); renderHoldings(); renderYears();
    $('pa-rows').addEventListener('input', function (e) {
      var i = Number(e.target.dataset.i), f = e.target.dataset.f;
      if (f === 'weight') { var v = Number(e.target.value); state.holdings[i].weight = isFinite(v) && v > 0 ? Math.min(v, 1000) : 0; }
      if (f === 'key') state.holdings[i].key = e.target.value;
      edited(); update();
    });
    $('pa-rows').addEventListener('click', function (e) {
      var d = e.target.closest('[data-del]'); if (!d) return;
      state.holdings.splice(Number(d.dataset.del), 1); edited(); renderHoldings(); update();
    });
    $('pa-add').addEventListener('click', function () {
      var used = state.holdings.map(function (h) { return h.key; });
      var next = assets().filter(function (a) { return used.indexOf(a.key) < 0; })[0];
      state.holdings.push({ key: next ? next.key : BENCH, weight: 10 }); edited(); renderHoldings(); update();
      var sel = document.querySelectorAll('#pa-rows select'); sel[sel.length - 1].focus();
    });
    Array.prototype.forEach.call(document.querySelectorAll('[data-preset]'), function (b) {
      b.addEventListener('click', function () {
        state.holdings = PRESETS[b.dataset.preset].h.map(function (h) { return { key: h[0], weight: h[1] }; });
        forgetApplied(); renderHoldings(); update();
      });
    });
    ['pa-start', 'pa-end', 'pa-rebal'].forEach(function (id) {
      $(id).addEventListener('change', function () {
        state.start = Number($('pa-start').value); state.end = Number($('pa-end').value); state.rebalance = $('pa-rebal').value; update();
      });
    });
    $('pa-link').addEventListener('click', function () {
      var b = $('pa-link'), t = b.textContent;
      var done = function (msg) { b.textContent = msg; setTimeout(function () { b.textContent = t; }, 1600); };
      if (customAssets.length) return done('Links cannot carry an uploaded file');
      navigator.clipboard ? navigator.clipboard.writeText(location.href).then(function () { done('Link copied'); }, function () { done('Copy the address bar'); }) : done('Copy the address bar');
    });
    $('pa-csv').addEventListener('click', function () {
      if (!last || last.error) return;
      var rows = ['month,portfolio_return_pct,us_market_return_pct,tbill_return_pct,portfolio_value,us_market_value'];
      last.months.forEach(function (t, i) {
        rows.push(yearOf(t) + '-' + ('0' + (monthOf(t) + 1)).slice(-2) + ',' + (last.port[i] * 100).toFixed(4) + ',' + (last.mkt[i] * 100).toFixed(4) + ',' +
          (last.rf[i] * 100).toFixed(4) + ',' + (10000 * last.p.path[i]).toFixed(2) + ',' + (10000 * last.b.path[i]).toFixed(2));
      });
      download('portfolio-monthly.csv', rows.join('\n') + '\n');
    });
    $('pa-template').addEventListener('click', function (e) { e.preventDefault(); download('portfolio-template.csv', template()); });
    $('pa-file').addEventListener('change', function () {
      var f = this.files && this.files[0]; if (!f) return;
      var msg = $('pa-upload-msg');
      if (f.size > 5e6) { msg.textContent = 'That file is over 5 MB. Monthly or daily prices for a few holdings are far smaller.'; return; }
      var rd = new FileReader();
      rd.onload = function () {
        try { msg.textContent = loadCsv(String(rd.result), $('pa-kind').value); msg.className = 'pa-msg ok'; forgetApplied(); renderHoldings(); update(); }
        catch (err) { msg.textContent = err.message; msg.className = 'pa-msg warn'; }
      };
      rd.readAsText(f);
    });
    $('pa-clear').addEventListener('click', function () {
      customAssets = []; custom = {}; $('pa-file').value = ''; $('pa-upload-msg').textContent = '';
      state.holdings = PRESETS.multi.h.map(function (h) { return { key: h[0], weight: h[1] }; }); forgetApplied(); renderHoldings(); update();
    });
    $('pa-restore').addEventListener('click', function () { restoreWeights(); $('pa-applied').focus({ preventScroll: true }); });
    var rt; window.addEventListener('resize', function () { clearTimeout(rt); rt = setTimeout(function () { if (last && !last.error) { drawGrowth(last); drawDrawdown(last); } }, 150); });
    update();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
