// DCF valuation tool for dcf.html. Plain JavaScript, no libraries.
// Five year forecast of unlevered free cash flow, discounted at the WACC, plus a terminal value
// from either a growing perpetuity or an exit multiple of EBITDA. All money is in $ millions.
// projects/dcf/checks.py recomputes the examples in Python without sharing code with the page.
(function () {
  'use strict';

  var YEARS = 5;
  var FIRST_YEAR = 2026;

  // HubSpot, Inc. Form 10-K for fiscal 2025 (filed February 2026). Base year figures, $ millions.
  var HUBSPOT_2025 = {
    revenue: 3131.266,        // statement of operations
    ebit: 7.379,              // income from operations (after stock based compensation)
    da: 136.295,              // depreciation and amortization, cash flow statement
    capex: 53.165 + 130.624,  // purchases of property and equipment + capitalized software
    nwcInflow: 95.520,        // sum of the changes in operating assets and liabilities
    cash: 882.242,
    shortTermInvestments: 821.552,
    longTermInvestments: 136.7, // available for sale securities due after one year (note)
    debt: 0,                  // 2025 convertible notes repaid at maturity in June 2025
    shares: 52.740536         // shares outstanding on the cover page, 6 February 2026 (millions)
  };
  var NET_DEBT = HUBSPOT_2025.debt - HUBSPOT_2025.cash - HUBSPOT_2025.shortTermInvestments - HUBSPOT_2025.longTermInvestments;

  // Inputs: single values, plus growth and EBIT margin for each forecast year.
  var FIELDS = [
    { key: 'rev', id: 'dcf-rev', min: 0.001, max: 1e7, def: 3131.266 },
    { key: 'tax', id: 'dcf-tax', min: 0, max: 60, def: 21 },
    { key: 'da', id: 'dcf-da', min: 0, max: 50, def: 4.4 },
    { key: 'capex', id: 'dcf-capex', min: 0, max: 50, def: 5.9 },
    { key: 'nwc', id: 'dcf-nwc', min: -30, max: 30, def: -3.1 },
    { key: 'wacc', id: 'dcf-wacc', min: 1, max: 30, def: 9.5 },
    { key: 'tg', id: 'dcf-tg', min: -5, max: 10, def: 3.5 },
    { key: 'mult', id: 'dcf-mult', min: 0, max: 100, def: 15 },
    { key: 'debt', id: 'dcf-debt', min: -1e7, max: 1e7, def: Math.round(NET_DEBT * 10) / 10 },
    { key: 'sh', id: 'dcf-shares', min: 0.001, max: 1e6, def: 52.74 }
  ];
  var BASE = {
    rev: 3131.266, g: [18, 16, 14, 12, 10], m: [4, 7, 10, 13, 16],
    tax: 21, da: 4.4, capex: 5.9, nwc: -3.1, wacc: 9.5, method: 'growth', tg: 3.5, mult: 15,
    debt: Math.round(NET_DEBT * 10) / 10, sh: 52.74
  };
  function variant(changes) {
    var o = JSON.parse(JSON.stringify(BASE));
    Object.keys(changes).forEach(function (k) { o[k] = changes[k]; });
    return o;
  }
  var SCENARIOS = {
    base: BASE,
    slower: variant({ g: [14, 12, 10, 8, 7], m: [3, 5, 7, 9, 11] }),
    exit: variant({ method: 'multiple' }),
    margin: variant({ m: [8, 13, 18, 22, 25] })
  };

  // The model.
  function compute(p) {
    var w = p.wacc / 100, t = p.tax / 100, tg = p.tg / 100;
    var rows = [], rev = p.rev, pvSum = 0;
    for (var i = 0; i < YEARS; i++) {
      rev = rev * (1 + p.g[i] / 100);
      var ebit = rev * p.m[i] / 100;
      var tax = Math.max(ebit, 0) * t;           // no tax credit on an operating loss
      var nopat = ebit - tax;
      var da = rev * p.da / 100, capex = rev * p.capex / 100, dnwc = rev * p.nwc / 100;
      var fcf = nopat + da - capex - dnwc;
      var df = 1 / Math.pow(1 + w, i + 1);       // cash flows at the end of each year
      pvSum += fcf * df;
      rows.push({ year: FIRST_YEAR + i, rev: rev, growth: p.g[i] / 100, ebit: ebit, margin: p.m[i] / 100, tax: tax,
        nopat: nopat, da: da, capex: capex, dnwc: dnwc, fcf: fcf, ebitda: ebit + da, df: df, pv: fcf * df });
    }
    var last = rows[YEARS - 1];
    var tv, valid = true;
    if (p.method === 'multiple') {
      tv = p.mult * last.ebitda;
    } else {
      valid = w > tg;
      tv = valid ? last.fcf * (1 + tg) / (w - tg) : NaN;
    }
    var pvTv = tv * last.df;
    var ev = pvSum + pvTv;
    var equity = ev - p.debt;
    return {
      rows: rows, valid: valid, pvFcf: pvSum, tv: tv, pvTv: pvTv, ev: ev, equity: equity,
      perShare: equity / p.sh, tvShare: pvTv / ev,
      impliedMultiple: tv / last.ebitda,                         // EV / EBITDA at the end of year 5
      impliedGrowth: (tv * w - last.fcf) / (tv + last.fcf)       // perpetual growth the terminal value implies
    };
  }

  // Value per share across WACC (rows) and terminal growth or exit multiple (columns).
  function sensitivity(p) {
    var ws = [-1, -0.5, 0, 0.5, 1].map(function (d) { return p.wacc + d; });
    var cols = p.method === 'multiple'
      ? [-4, -2, 0, 2, 4].map(function (d) { return p.mult + d; })
      : [-1, -0.5, 0, 0.5, 1].map(function (d) { return p.tg + d; });
    var grid = ws.map(function (w) {
      return cols.map(function (c) {
        var q = JSON.parse(JSON.stringify(p));
        q.wacc = w;
        if (p.method === 'multiple') q.mult = c; else q.tg = c;
        var r = compute(q);
        return r.valid ? r.perShare : NaN;
      });
    });
    return { waccs: ws, cols: cols, grid: grid };
  }

  var api = { compute: compute, sensitivity: sensitivity, SCENARIOS: SCENARIOS, HUBSPOT_2025: HUBSPOT_2025, NET_DEBT: NET_DEBT, YEARS: YEARS, FIRST_YEAR: FIRST_YEAR };
  if (typeof window !== 'undefined') window.Dcf = api;
  if (typeof document === 'undefined' || !document.getElementById || !document.getElementById('dcf-form')) return;

  // Page wiring.
  var $ = function (id) { return document.getElementById(id); };
  var m$ = function (x, d) {
    if (!isFinite(x)) return 'n/a';
    var s = Math.abs(x).toLocaleString('en-US', { minimumFractionDigits: d || 0, maximumFractionDigits: d || 0 });
    return (x < 0 ? '-$' : '$') + s;
  };
  var bn = function (x) { return isFinite(x) ? (x < 0 ? '-$' : '$') + (Math.abs(x) / 1000).toFixed(1) + 'B' : 'n/a'; };
  var mm = function (x) { return isFinite(x) ? Math.round(x).toLocaleString('en-US') : 'n/a'; };
  var pct = function (x, d) { return isFinite(x) ? (x * 100).toFixed(d === undefined ? 1 : d) + '%' : 'n/a'; };

  function clamp(v, min, max, def) {
    v = Number(v);
    if (!isFinite(v)) v = def;
    return Math.min(max, Math.max(min, v));
  }

  function yearInputs() {
    var tb = $('dcf-years');
    var html = '<tr><th>Year</th>';
    for (var i = 0; i < YEARS; i++) html += '<th class="num">' + (FIRST_YEAR + i) + '</th>';
    html += '</tr><tr><th scope="row">Revenue growth (%)</th>';
    for (i = 0; i < YEARS; i++) html += '<td><input type="number" inputmode="decimal" step="0.5" id="dcf-g' + i + '" aria-label="Revenue growth ' + (FIRST_YEAR + i) + ' (%)"></td>';
    html += '</tr><tr><th scope="row">EBIT margin (%)</th>';
    for (i = 0; i < YEARS; i++) html += '<td><input type="number" inputmode="decimal" step="0.5" id="dcf-m' + i + '" aria-label="EBIT margin ' + (FIRST_YEAR + i) + ' (%)"></td>';
    tb.innerHTML = html + '</tr>';
  }

  function read() {
    var p = { g: [], m: [] };
    FIELDS.forEach(function (f) { p[f.key] = clamp($(f.id).value, f.min, f.max, f.def); });
    for (var i = 0; i < YEARS; i++) {
      p.g.push(clamp($('dcf-g' + i).value, -50, 200, BASE.g[i]));
      p.m.push(clamp($('dcf-m' + i).value, -100, 80, BASE.m[i]));
    }
    p.method = $('dcf-method-mult').checked ? 'multiple' : 'growth';
    return p;
  }

  function write(p) {
    FIELDS.forEach(function (f) { $(f.id).value = p[f.key]; });
    for (var i = 0; i < YEARS; i++) { $('dcf-g' + i).value = p.g[i]; $('dcf-m' + i).value = p.m[i]; }
    $('dcf-method-mult').checked = p.method === 'multiple';
    $('dcf-method-growth').checked = p.method !== 'multiple';
  }

  function toQuery(p) {
    var q = new URLSearchParams();
    FIELDS.forEach(function (f) { q.set(f.key, p[f.key]); });
    q.set('g', p.g.join('_')); q.set('m', p.m.join('_')); q.set('tv', p.method === 'multiple' ? 'x' : 'g');
    return '?' + q.toString();
  }

  function fromQuery() {
    var q = new URLSearchParams(location.search);
    if (!q.has('wacc')) return null;
    var p = JSON.parse(JSON.stringify(BASE));
    FIELDS.forEach(function (f) { if (q.has(f.key)) p[f.key] = clamp(q.get(f.key), f.min, f.max, f.def); });
    ['g', 'm'].forEach(function (k) {
      var parts = (q.get(k) || '').split('_').map(Number);
      if (parts.length === YEARS && parts.every(isFinite)) p[k] = parts;
    });
    p.method = q.get('tv') === 'x' ? 'multiple' : 'growth';
    return p;
  }

  function render(push) {
    var p = read(), r = compute(p), s = sensitivity(p);
    $('dcf-tg').closest('label').hidden = p.method === 'multiple';
    $('dcf-mult').closest('label').hidden = p.method !== 'multiple';

    if (!r.valid) {
      $('dcf-headline').textContent = 'The WACC must be above the terminal growth rate, or the perpetuity has no finite value.';
      $('dcf-sub').textContent = '';
    } else {
      $('dcf-headline').textContent = 'On these assumptions the equity is worth ' + bn(r.equity) + ', or ' + m$(r.perShare, 2) +
        ' a share. ' + pct(r.tvShare, 0) + ' of the enterprise value comes from the terminal value.';
      $('dcf-sub').textContent = p.method === 'multiple'
        ? 'An exit at ' + p.mult + 'x EBITDA implies the free cash flow grows ' + pct(r.impliedGrowth) + ' a year forever after ' + (FIRST_YEAR + YEARS - 1) + '.'
        : 'A terminal growth of ' + p.tg + '% implies an exit at ' + r.impliedMultiple.toFixed(1) + 'x EBITDA in ' + (FIRST_YEAR + YEARS - 1) + '.';
    }
    $('dcf-k-ev').textContent = bn(r.ev);
    $('dcf-k-debt').textContent = (p.debt < 0 ? 'Net cash ' : 'Net debt ') + bn(Math.abs(p.debt));
    $('dcf-k-eq').textContent = bn(r.equity);
    $('dcf-k-ps').textContent = m$(r.perShare, 2);
    $('dcf-k-tv').textContent = pct(r.tvShare, 1);
    $('dcf-k-impl').textContent = p.method === 'multiple' ? pct(r.impliedGrowth) + ' growth' : r.impliedMultiple.toFixed(1) + 'x EBITDA';

    // Forecast table, every line from revenue to present value.
    var lines = [
      ['Revenue', 'rev'], ['EBIT', 'ebit'], ['Tax on EBIT', 'tax', -1], ['NOPAT', 'nopat'], ['Plus D&amp;A', 'da'],
      ['Less capex', 'capex', -1], ['Less increase in working capital', 'dnwc', -1], ['Free cash flow', 'fcf'],
      ['Discount factor', 'df'], ['Present value', 'pv']
    ];
    var html = '<tr><th>$ millions</th>';
    r.rows.forEach(function (row) { html += '<th class="num">' + row.year + '</th>'; });
    html += '</tr>';
    lines.forEach(function (l) {
      var strong = l[1] === 'fcf' || l[1] === 'pv';
      html += '<tr' + (strong ? ' class="dcf-total"' : '') + '><td>' + l[0] + '</td>';
      r.rows.forEach(function (row) {
        var v = row[l[1]] * (l[2] || 1);
        html += '<td class="num">' + (l[1] === 'df' ? v.toFixed(4) : mm(v)) + '</td>';
      });
      html += '</tr>';
    });
    $('dcf-rows').innerHTML = html;

    // Bridge from enterprise value to value per share.
    $('dcf-bridge').innerHTML = [
      ['Present value of free cash flow, ' + FIRST_YEAR + ' to ' + (FIRST_YEAR + YEARS - 1), mm(r.pvFcf)],
      ['Terminal value in ' + (FIRST_YEAR + YEARS - 1), mm(r.tv)],
      ['Present value of the terminal value', mm(r.pvTv)],
      ['Enterprise value', mm(r.ev)],
      [p.debt < 0 ? 'Plus net cash' : 'Less net debt', mm(Math.abs(p.debt))],
      ['Equity value', mm(r.equity)],
      ['Shares (millions)', p.sh.toFixed(2)],
      ['Value per share ($)', isFinite(r.perShare) ? r.perShare.toFixed(2) : 'n/a']
    ].map(function (b, i) {
      var strong = i === 3 || i === 5 || i === 7;
      return '<tr' + (strong ? ' class="dcf-total"' : '') + '><td>' + b[0] + '</td><td class="num">' + b[1] + '</td></tr>';
    }).join('');

    // Sensitivity table.
    var colLabel = p.method === 'multiple' ? 'Exit multiple' : 'Terminal growth';
    $('dcf-sens-title').textContent = 'Value per share by WACC and ' + colLabel.toLowerCase();
    var sh = '<tr><th>WACC</th>';
    s.cols.forEach(function (c) { sh += '<th class="num">' + (p.method === 'multiple' ? c + 'x' : c.toFixed(1) + '%') + '</th>'; });
    sh += '</tr>';
    s.grid.forEach(function (row, i) {
      sh += '<tr><th scope="row">' + s.waccs[i].toFixed(1) + '%</th>';
      row.forEach(function (v, j) {
        var mid = i === 2 && j === 2;
        sh += '<td class="num' + (mid ? ' dcf-mid' : '') + '">' + (isFinite(v) ? '$' + v.toFixed(0) : 'n/a') + '</td>';
      });
      sh += '</tr>';
    });
    $('dcf-sens').innerHTML = sh;

    if (push) history.replaceState(null, '', location.pathname + toQuery(p));
  }

  function setScenario(name) {
    write(SCENARIOS[name]);
    document.querySelectorAll('[data-scenario]').forEach(function (b) {
      b.setAttribute('aria-pressed', b.getAttribute('data-scenario') === name ? 'true' : 'false');
    });
    render(true);
  }

  yearInputs();
  var start = fromQuery();
  write(start || BASE);
  if (!start) document.querySelector('[data-scenario="base"]').setAttribute('aria-pressed', 'true');
  render(false);

  $('dcf-form').addEventListener('input', function () {
    document.querySelectorAll('[data-scenario]').forEach(function (b) { b.setAttribute('aria-pressed', 'false'); });
    render(true);
  });
  document.querySelectorAll('[data-scenario]').forEach(function (b) {
    b.addEventListener('click', function () { setScenario(b.getAttribute('data-scenario')); });
  });
  $('dcf-link').addEventListener('click', function () {
    var btn = this, old = btn.textContent;
    render(true);
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(location.href).then(function () {
        btn.textContent = 'Link copied';
        setTimeout(function () { btn.textContent = old; }, 1600);
      }, function () {});
    }
  });
})();
