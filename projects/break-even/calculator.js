// Break even and leverage calculator for break-even.html. Plain JavaScript, no libraries.
// Cost volume profit model: one product, a constant price and variable cost per unit, fixed costs
// that do not change with volume. projects/break-even/checks.py recomputes the examples in Python.
(function () {
  'use strict';

  var FIELDS = [
    { key: 'p', id: 'be-price', min: 0.01, max: 1e7, def: 5 },
    { key: 'v', id: 'be-variable', min: 0, max: 1e7, def: 2 },
    { key: 'f', id: 'be-fixed', min: 0, max: 1e10, def: 150000 },
    { key: 'q', id: 'be-units', min: 0, max: 1e9, def: 70000 },
    { key: 'i', id: 'be-interest', min: 0, max: 1e10, def: 20000 },
    { key: 't', id: 'be-target', min: 0, max: 1e10, def: 60000 },
    { key: 'c', id: 'be-change', min: -50, max: 100, def: 10 }
  ];
  var SCENARIOS = {
    cafe: { p: 5, v: 2, f: 150000, q: 70000, i: 20000, t: 60000, c: 10 },
    software: { p: 1200, v: 150, f: 4000000, q: 4500, i: 300000, t: 1000000, c: 10 },
    factory: { p: 80, v: 62, f: 900000, q: 60000, i: 50000, t: 200000, c: 10 },
    edge: { p: 5, v: 2, f: 150000, q: 55000, i: 0, t: 60000, c: 10 }
  };

  var $ = function (id) { return document.getElementById(id); };
  var money = function (x) {
    if (!isFinite(x)) return 'n/a';
    var s = Math.round(Math.abs(x)).toLocaleString('en-US');
    return (x < 0 ? '-$' : '$') + s;
  };
  var num = function (x, d) {
    return isFinite(x) ? x.toLocaleString('en-US', { minimumFractionDigits: d || 0, maximumFractionDigits: d || 0 }) : 'n/a';
  };
  var pct = function (x, d) { return isFinite(x) ? (x * 100).toFixed(d === undefined ? 1 : d) + '%' : 'n/a'; };
  var times = function (x) { return isFinite(x) ? x.toFixed(2) + 'x' : 'n/a'; };

  function clamp(v, f) {
    v = Number(v);
    if (!isFinite(v)) v = f.def;
    return Math.min(f.max, Math.max(f.min, v));
  }

  // The model.
  function compute(p) {
    var cmu = p.p - p.v;                       // contribution margin per unit
    var cmr = cmu / p.p;                       // contribution margin ratio
    var sales = p.q * p.p;
    var cm = p.q * cmu;                        // total contribution margin
    var ebit = cm - p.f;                       // operating income
    var ebt = ebit - p.i;                      // profit before tax
    var beUnits = cmu > 0 ? p.f / cmu : Infinity;
    var beSales = cmu > 0 ? p.f / cmr : Infinity;
    var dol = ebit !== 0 ? cm / ebit : Infinity;
    var dfl = ebt !== 0 ? ebit / ebt : Infinity;
    var dtl = ebt !== 0 ? cm / ebt : Infinity;
    // What the leverage numbers predict for a change in sales volume, and what actually happens.
    var q2 = p.q * (1 + p.c / 100);
    var ebit2 = q2 * cmu - p.f, ebt2 = ebit2 - p.i;
    return {
      cmu: cmu, cmr: cmr, sales: sales, cm: cm, ebit: ebit, ebt: ebt,
      beUnits: beUnits, beSales: beSales, mos: sales > 0 ? (sales - beSales) / sales : NaN,
      dol: dol, dfl: dfl, dtl: dtl,
      targetUnits: cmu > 0 ? (p.f + p.t) / cmu : Infinity,
      cashBeUnits: cmu > 0 ? (p.f + p.i) / cmu : Infinity,
      ebitChange: ebit !== 0 ? ebit2 / ebit - 1 : NaN,
      ebtChange: ebt !== 0 ? ebt2 / ebt - 1 : NaN
    };
  }

  function read() {
    var p = {};
    FIELDS.forEach(function (f) { p[f.key] = clamp($(f.id).value, f); });
    return p;
  }
  function write(p) { FIELDS.forEach(function (f) { $(f.id).value = p[f.key]; }); }
  function fromUrl() {
    var q = new URLSearchParams(location.search), p = {};
    FIELDS.forEach(function (f) { p[f.key] = q.has(f.key) ? clamp(q.get(f.key), f) : f.def; });
    return p;
  }
  function toQuery(p) { return '?' + FIELDS.map(function (f) { return f.key + '=' + p[f.key]; }).join('&'); }

  function niceTop(max) {
    var mag = Math.pow(10, Math.floor(Math.log10(max || 1)));
    var step = [1, 2, 2.5, 5, 10].map(function (k) { return k * mag; })
      .find(function (s) { return max / s <= 5; });
    return { step: step, top: Math.ceil(max / step) * step };
  }
  function short(x) {
    var a = Math.abs(x);
    if (a >= 1e9) return '$' + (x / 1e9).toFixed(1) + 'B';
    if (a >= 1e6) return '$' + (x / 1e6).toFixed(a >= 1e7 ? 0 : 1) + 'M';
    if (a >= 1e3) return '$' + Math.round(x / 1e3) + 'k';
    return '$' + Math.round(x);
  }
  function shortN(x) {
    var a = Math.abs(x);
    if (a >= 1e6) return (x / 1e6).toFixed(1) + 'M';
    if (a >= 1e3) return Math.round(x / 1e3) + 'k';
    return String(Math.round(x));
  }

  // Chart 1: revenue and total cost against units, with the break even point and current volume.
  function cvpChart(p, r) {
    var W = 720, H = 300, L = 64, R = 16, T = 16, B = 40;
    var qmax = Math.max(p.q * 1.4, isFinite(r.beUnits) ? r.beUnits * 1.6 : p.q * 1.4, 1);
    var ymax = Math.max(qmax * p.p, p.f + qmax * p.v);
    var yn = niceTop(ymax), xn = niceTop(qmax);
    var x = function (u) { return L + (W - L - R) * u / xn.top; };
    var y = function (v) { return T + (H - T - B) * (1 - v / yn.top); };
    var g = '';
    for (var v = 0; v <= yn.top + 1e-9; v += yn.step) {
      g += '<line class="ci-grid" x1="' + L + '" x2="' + (W - R) + '" y1="' + y(v) + '" y2="' + y(v) + '"/>' +
        '<text class="ci-tick" x="' + (L - 8) + '" y="' + (y(v) + 4) + '" text-anchor="end">' + short(v) + '</text>';
    }
    for (var u = 0; u <= xn.top + 1e-9; u += xn.step) {
      g += '<text class="ci-tick" x="' + x(u) + '" y="' + (H - 20) + '" text-anchor="middle">' + shortN(u) + '</text>';
    }
    var X1 = xn.top;
    var rev = [x(0) + ',' + y(0), x(X1) + ',' + y(X1 * p.p)];
    var cost = [x(0) + ',' + y(p.f), x(X1) + ',' + y(p.f + X1 * p.v)];
    var out = g;
    if (isFinite(r.beUnits) && r.beUnits <= X1) {
      var bx = x(r.beUnits), by = y(r.beSales);
      // Profit area right of break even, loss area left of it.
      out += '<polygon class="be-loss" points="' + x(0) + ',' + y(0) + ' ' + x(0) + ',' + y(p.f) + ' ' + bx + ',' + by + '"/>';
      out += '<polygon class="be-profit" points="' + bx + ',' + by + ' ' + x(X1) + ',' + y(X1 * p.p) + ' ' + x(X1) + ',' + y(p.f + X1 * p.v) + '"/>';
      out += '<circle class="be-point" cx="' + bx + '" cy="' + by + '" r="5"/>' +
        '<text class="ci-tick be-label" x="' + (bx + 8) + '" y="' + (by + 18) + '">Break even ' + shortN(r.beUnits) + ' units</text>';
    }
    out += '<line class="be-fixed" x1="' + x(0) + '" x2="' + x(X1) + '" y1="' + y(p.f) + '" y2="' + y(p.f) + '"/>';
    out += '<polyline class="be-rev" points="' + rev.join(' ') + '"/><polyline class="be-cost" points="' + cost.join(' ') + '"/>';
    if (p.q <= X1) {
      out += '<line class="be-now" x1="' + x(p.q) + '" x2="' + x(p.q) + '" y1="' + T + '" y2="' + (H - B) + '"/>' +
        '<text class="ci-tick" x="' + (x(p.q) - 6) + '" y="' + (T + 12) + '" text-anchor="end">Expected volume</text>';
    }
    out += '<text class="ci-tick" x="' + ((L + W - R) / 2) + '" y="' + (H - 2) + '" text-anchor="middle">Units sold</text>';
    return '<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="Revenue and total cost by units sold, with the break even point">' + out + '</svg>';
  }

  // Chart 2: degree of operating leverage by volume. It shoots up near break even and falls away above it.
  function dolChart(p, r) {
    var W = 720, H = 220, L = 64, R = 16, T = 16, B = 40;
    if (!isFinite(r.beUnits) || r.beUnits <= 0) {
      return '<p class="ci-sub">Operating leverage needs fixed costs and a positive margin per unit.</p>';
    }
    var q0 = r.beUnits * 1.05, q1 = Math.max(p.q * 1.6, r.beUnits * 3);
    var cap = 20;
    var dolAt = function (u) { return Math.min(cap, u * r.cmu / (u * r.cmu - p.f)); };
    var x = function (u) { return L + (W - L - R) * (u - q0) / (q1 - q0); };
    var y = function (v) { return T + (H - T - B) * (1 - v / cap); };
    var pts = [];
    for (var k = 0; k <= 80; k++) { var u = q0 + (q1 - q0) * k / 80; pts.push(x(u) + ',' + y(dolAt(u))); }
    var g = '';
    [0, 5, 10, 15, 20].forEach(function (v) {
      g += '<line class="ci-grid" x1="' + L + '" x2="' + (W - R) + '" y1="' + y(v) + '" y2="' + y(v) + '"/>' +
        '<text class="ci-tick" x="' + (L - 8) + '" y="' + (y(v) + 4) + '" text-anchor="end">' + v + 'x</text>';
    });
    var xn = niceTop(q1 - q0);
    for (var t = Math.ceil(q0 / xn.step) * xn.step; t <= q1; t += xn.step) {
      g += '<text class="ci-tick" x="' + x(t) + '" y="' + (H - 20) + '" text-anchor="middle">' + shortN(t) + '</text>';
    }
    var cur = '';
    if (p.q > q0 && p.q < q1) {
      cur = '<circle class="be-point" cx="' + x(p.q) + '" cy="' + y(dolAt(p.q)) + '" r="5"/>' +
        '<text class="ci-tick be-label" x="' + (x(p.q) + 8) + '" y="' + (y(dolAt(p.q)) - 8) + '">' + times(r.dol) + ' at expected volume</text>';
    }
    return '<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="Degree of operating leverage by units sold">' + g +
      '<polyline class="be-dol" points="' + pts.join(' ') + '"/>' + cur +
      '<text class="ci-tick" x="' + ((L + W - R) / 2) + '" y="' + (H - 2) + '" text-anchor="middle">Units sold (capped at 20x near break even)</text></svg>';
  }

  var current = null;
  function render(push) {
    var p = read(), r = compute(p);
    current = { p: p, r: r };
    var above = p.q - r.beUnits;
    if (r.cmu <= 0) {
      $('be-headline').textContent = 'Each unit loses money before fixed costs, so there is no break even point.';
      $('be-sub').textContent = 'Raise the price or cut the variable cost per unit.';
    } else {
      $('be-headline').textContent = 'You break even at ' + num(Math.ceil(r.beUnits)) + ' units (' + money(r.beSales) + ' of sales). ' +
        (above >= 0 ? 'Sales could fall ' + pct(r.mos) + ' before you reach it.' : 'Expected volume is ' + num(-above) + ' units short of it.');
      $('be-sub').textContent = isFinite(r.dol) && r.ebit > 0 ?
        'At expected volume, a 1% change in sales moves operating profit by ' + num(r.dol, 1) + '% and profit before tax by ' +
        num(r.dtl, 1) + '%.' : 'At expected volume the business makes an operating loss, so the leverage ratios do not apply.';
    }
    $('be-k-be').textContent = num(Math.ceil(r.beUnits)) + ' units';
    $('be-k-mos').textContent = pct(r.mos);
    $('be-k-ebit').textContent = money(r.ebit);
    $('be-k-dol').textContent = times(r.dol);
    $('be-k-dfl').textContent = times(r.dfl);
    $('be-k-dtl').textContent = times(r.dtl);
    $('be-cvp').innerHTML = cvpChart(p, r);
    $('be-dol').innerHTML = dolChart(p, r);
    var rows = [
      ['Contribution margin per unit', money(r.cmu) + ' (' + pct(r.cmr) + ' of price)'],
      ['Sales at expected volume', money(r.sales)],
      ['Contribution margin', money(r.cm)],
      ['Operating income (EBIT)', money(r.ebit)],
      ['Profit before tax (after interest)', money(r.ebt)],
      ['Break even units (covers fixed costs)', num(Math.ceil(r.beUnits))],
      ['Units to also cover interest', num(Math.ceil(r.cashBeUnits))],
      ['Units for target operating profit of ' + money(p.t), num(Math.ceil(r.targetUnits))]
    ];
    $('be-rows').innerHTML = rows.map(function (x) { return '<tr><td>' + x[0] + '</td><td class="num">' + x[1] + '</td></tr>'; }).join('');
    var c = p.c;
    var ok = Math.abs(r.ebitChange - r.dol * c / 100) < 1e-9 && Math.abs(r.ebtChange - r.dtl * c / 100) < 1e-9;
    $('be-test').innerHTML = isFinite(r.dol) && isFinite(r.dtl) ?
      'If sales volume changes by <strong>' + (c >= 0 ? '+' : '') + c + '%</strong>: operating leverage predicts EBIT ' +
      (c >= 0 ? '+' : '') + num(r.dol * c, 1) + '%, total leverage predicts profit before tax ' + (c >= 0 ? '+' : '') +
      num(r.dtl * c, 1) + '%. Recomputing the income statement gives EBIT ' + (r.ebitChange >= 0 ? '+' : '') +
      num(r.ebitChange * 100, 1) + '% and profit before tax ' + (r.ebtChange >= 0 ? '+' : '') + num(r.ebtChange * 100, 1) + '%. ' +
      '<span class="' + (ok ? 'ok' : 'bad') + '">' + (ok ? 'Ties.' : 'Does not tie.') + '</span>' : '';
    document.querySelectorAll('[data-scenario]').forEach(function (b) {
      var s = SCENARIOS[b.getAttribute('data-scenario')];
      b.setAttribute('aria-pressed', FIELDS.every(function (f) { return Number(s[f.key]) === Number(p[f.key]); }) ? 'true' : 'false');
    });
    if (push) history.replaceState(null, '', location.pathname + toQuery(p));
  }

  function init() {
    if (!$('be-form')) return;
    write(fromUrl());
    $('be-form').addEventListener('input', function () { render(true); });
    $('be-form').addEventListener('submit', function (e) { e.preventDefault(); });
    document.querySelectorAll('[data-scenario]').forEach(function (b) {
      b.addEventListener('click', function () { write(SCENARIOS[b.getAttribute('data-scenario')]); render(true); });
    });
    $('be-link').addEventListener('click', function () {
      var btn = $('be-link'), old = btn.textContent;
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(location.href).then(function () {
          btn.textContent = 'Link copied';
          setTimeout(function () { btn.textContent = old; }, 1600);
        }, function () {});
      }
    });
    render(false);
  }

  window.BreakEven = { compute: compute, SCENARIOS: SCENARIOS };
  init();
})();
