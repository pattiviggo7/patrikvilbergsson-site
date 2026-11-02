// Compound interest calculator for compound-interest.html. Plain JavaScript, no libraries.
// Model: monthly compounding at the net annual return (after fees on the balance), contributions paid
// at the end of each month and raised once a year by the step up. Real values deflate by inflation.
// projects/compound-interest/checks.py recomputes the same scenarios independently in Python.
(function () {
  'use strict';

  var FIELDS = [
    { key: 'i', id: 'ci-initial', min: 0, max: 10000000, def: 10000 },
    { key: 'm', id: 'ci-monthly', min: 0, max: 1000000, def: 500 },
    { key: 'r', id: 'ci-return', min: -10, max: 30, def: 7 },
    { key: 'y', id: 'ci-years', min: 1, max: 60, def: 30 },
    { key: 'f', id: 'ci-fees', min: 0, max: 5, def: 0.5 },
    { key: 'inf', id: 'ci-inflation', min: -5, max: 20, def: 2.5 },
    { key: 's', id: 'ci-stepup', min: 0, max: 20, def: 0 }
  ];
  var SCENARIOS = {
    saver: { i: 10000, m: 500, r: 7, y: 30, f: 0.5, inf: 2.5, s: 0 },
    lump: { i: 100000, m: 0, r: 7, y: 30, f: 0.5, inf: 2.5, s: 0 },
    fees: { i: 10000, m: 500, r: 7, y: 30, f: 1.5, inf: 2.5, s: 0 },
    late: { i: 10000, m: 1000, r: 7, y: 15, f: 0.5, inf: 2.5, s: 0 }
  };

  var $ = function (id) { return document.getElementById(id); };
  var money = function (v) {
    var sign = v < 0 ? '-' : '';
    return sign + '$' + Math.round(Math.abs(v)).toLocaleString('en-US');
  };
  var short = function (v) {
    var a = Math.abs(v);
    if (a >= 1e6) return '$' + (v / 1e6).toFixed(a >= 1e7 ? 0 : 1) + 'M';
    if (a >= 1e3) return '$' + Math.round(v / 1e3) + 'k';
    return '$' + Math.round(v);
  };

  function clamp(v, f) {
    v = Number(v);
    if (!isFinite(v)) v = f.def;
    return Math.min(f.max, Math.max(f.min, v));
  }

  // The model. Returns one row per year plus totals.
  function simulate(p) {
    var years = Math.round(p.y);
    // Fees are charged on the balance, so a year's growth factor is (1 + return) x (1 - fee),
    // the convention in the SEC's investor bulletin on fees. Spread evenly over 12 months.
    var netRate = Math.pow((1 + p.r / 100) * (1 - p.f / 100), 1 / 12) - 1;
    var grossRate = Math.pow(1 + p.r / 100, 1 / 12) - 1;
    var bal = p.i, gross = p.i, paid = p.i, monthly = p.m, rows = [];
    for (var yr = 1; yr <= years; yr++) {
      var open = bal, contrib = 0;
      for (var mo = 0; mo < 12; mo++) {
        bal = bal * (1 + netRate) + monthly;
        gross = gross * (1 + grossRate) + monthly;
        contrib += monthly;
      }
      paid += contrib;
      var growth = bal - open - contrib;
      rows.push({
        year: yr, open: open, contrib: contrib, growth: growth, close: bal,
        check: Math.abs(open + contrib + growth - bal) < 0.005,
        paid: paid, real: bal / Math.pow(1 + p.inf / 100, yr), grossClose: gross
      });
      monthly = monthly * (1 + p.s / 100);
    }
    var last = rows[rows.length - 1];
    return {
      rows: rows, final: last.close, paid: last.paid, growth: last.close - last.paid,
      real: last.real, feeCost: last.grossClose - last.close
    };
  }

  function read() {
    var p = {};
    FIELDS.forEach(function (f) { p[f.key] = clamp($(f.id).value, f); });
    return p;
  }

  function write(p) {
    FIELDS.forEach(function (f) { $(f.id).value = p[f.key]; });
  }

  function fromUrl() {
    var q = new URLSearchParams(location.search), p = {};
    FIELDS.forEach(function (f) { p[f.key] = q.has(f.key) ? clamp(q.get(f.key), f) : f.def; });
    return p;
  }

  function toQuery(p) {
    return '?' + FIELDS.map(function (f) { return f.key + '=' + p[f.key]; }).join('&');
  }

  // Stacked area chart: money paid in (bottom) and growth (top), with a dashed line for the
  // closing balance in today's money. Drawn as SVG so it scales with the page.
  function chart(res) {
    var W = 720, H = 300, L = 64, R = 16, T = 16, B = 36;
    var rows = res.rows, n = rows.length;
    var max = Math.max.apply(null, rows.map(function (r) { return Math.max(r.close, r.paid); })) || 1;
    var mag = Math.pow(10, Math.floor(Math.log10(max)));
    var step = [1, 2, 2.5, 5, 10].map(function (k) { return k * mag; }).find(function (s) { return max / s <= 5; });
    var top = Math.ceil(max / step) * step;
    var x = function (k) { return L + (W - L - R) * k / n; };
    var y = function (v) { return T + (H - T - B) * (1 - Math.max(0, v) / top); };
    var pts = function (fn) {
      var out = [x(0) + ',' + y(fn(null))];
      rows.forEach(function (r, k) { out.push(x(k + 1) + ',' + y(fn(r))); });
      return out;
    };
    var start = res.rows[0].open;
    var paidPts = pts(function (r) { return r ? r.paid : start; });
    var closePts = pts(function (r) { return r ? r.close : start; });
    var realPts = pts(function (r) { return r ? r.real : start; });
    var base = x(n) + ',' + y(0) + ' ' + x(0) + ',' + y(0);
    var g = '';
    for (var v = 0; v <= top + 1e-9; v += step) {
      g += '<line x1="' + L + '" x2="' + (W - R) + '" y1="' + y(v) + '" y2="' + y(v) + '" class="ci-grid"/>' +
        '<text x="' + (L - 8) + '" y="' + (y(v) + 4) + '" text-anchor="end" class="ci-tick">' + short(v) + '</text>';
    }
    var every = n <= 10 ? 1 : n <= 30 ? 5 : 10;
    for (var k = 0; k <= n; k += every) {
      g += '<text x="' + x(k) + '" y="' + (H - 12) + '" text-anchor="middle" class="ci-tick">' + k + '</text>';
    }
    return '<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="Balance by year: money paid in and investment growth">' +
      g +
      '<polygon class="ci-growth" points="' + closePts.join(' ') + ' ' + base + '"/>' +
      '<polygon class="ci-paid" points="' + paidPts.join(' ') + ' ' + base + '"/>' +
      '<polyline class="ci-real" points="' + realPts.join(' ') + '"/>' +
      '<text x="' + ((L + W - R) / 2) + '" y="' + (H - 0) + '" text-anchor="middle" class="ci-tick">Years</text>' +
      '</svg>';
  }

  var current = null;

  function render(push) {
    var p = read();
    var res = simulate(p);
    current = { p: p, res: res };
    var share = res.final > 0 ? res.growth / res.final : 0;
    $('ci-headline').textContent = 'After ' + p.y + ' years you would have ' + money(res.final) +
      ', ' + money(res.real) + ' in today’s money.';
    $('ci-sub').textContent = 'You pay in ' + money(res.paid) + '; growth adds ' + money(res.growth) +
      ' (' + Math.round(share * 100) + '% of the final balance). Fees of ' + p.f + '% a year cost ' +
      money(res.feeCost) + ' by the end.';
    $('ci-k-final').textContent = money(res.final);
    $('ci-k-paid').textContent = money(res.paid);
    $('ci-k-growth').textContent = money(res.growth);
    $('ci-k-real').textContent = money(res.real);
    $('ci-k-fees').textContent = money(res.feeCost);
    $('ci-chart').innerHTML = chart(res);
    var ok = res.rows.every(function (r) { return r.check; });
    $('ci-check').textContent = ok ? 'Every year checks: opening + contributions + growth = closing.' :
      'A year does not reconcile.';
    $('ci-check').className = ok ? 'ok' : 'bad';
    $('ci-rows').innerHTML = res.rows.map(function (r) {
      return '<tr><td class="num">' + r.year + '</td><td class="num">' + money(r.open) + '</td><td class="num">' +
        money(r.contrib) + '</td><td class="num">' + money(r.growth) + '</td><td class="num">' + money(r.close) +
        '</td><td class="num">' + money(r.real) + '</td><td class="' + (r.check ? 'ok' : 'bad') + '">' +
        (r.check ? 'Ties' : 'Check') + '</td></tr>';
    }).join('');
    document.querySelectorAll('[data-scenario]').forEach(function (b) {
      var s = SCENARIOS[b.getAttribute('data-scenario')];
      var same = FIELDS.every(function (f) { return Number(s[f.key]) === Number(p[f.key]); });
      b.setAttribute('aria-pressed', same ? 'true' : 'false');
    });
    var url = location.pathname + toQuery(p);
    if (push) history.replaceState(null, '', url);
  }

  function csv() {
    var lines = ['year,opening_balance,contributions,growth,closing_balance,closing_in_todays_money,check'];
    current.res.rows.forEach(function (r) {
      lines.push([r.year, r.open.toFixed(2), r.contrib.toFixed(2), r.growth.toFixed(2), r.close.toFixed(2),
        r.real.toFixed(2), r.check ? 'ties' : 'does not tie'].join(','));
    });
    var blob = new Blob([lines.join('\n') + '\n'], { type: 'text/csv' });
    var a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'compound-interest' + toQuery(current.p).replace(/[?&=]/g, '_') + '.csv';
    document.body.appendChild(a);
    a.click();
    setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 0);
  }

  function init() {
    if (!$('ci-form')) return;
    write(fromUrl());
    $('ci-form').addEventListener('input', function () { render(true); });
    $('ci-form').addEventListener('submit', function (e) { e.preventDefault(); });
    document.querySelectorAll('[data-scenario]').forEach(function (b) {
      b.addEventListener('click', function () { write(SCENARIOS[b.getAttribute('data-scenario')]); render(true); });
    });
    $('ci-csv').addEventListener('click', csv);
    $('ci-link').addEventListener('click', function () {
      var btn = $('ci-link'), old = btn.textContent;
      var done = function () { btn.textContent = 'Link copied'; setTimeout(function () { btn.textContent = old; }, 1600); };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(location.href).then(done, function () {});
      }
    });
    render(false);
  }

  window.CompoundInterest = { simulate: simulate };
  init();
})();
