// Financial Statement Explainer page. Asks /api/financials for the computed figures (fast,
// no model), shows them with the rule-based read at once, then asks /api/explain for the
// read Claude writes and swaps it in if it passed the number check on the server.
(function () {
  'use strict';
  var form = document.getElementById('fx-form');
  if (!form) return;
  var input = document.getElementById('fx-ticker');
  var go = document.getElementById('fx-go');
  var status = document.getElementById('fx-status');
  var out = document.getElementById('fx-out');
  var $ = function (id) { return document.getElementById(id); };
  var current = null;
  var seq = 0;

  var KPIS = {
    general: ['revenue', 'operatingMargin', 'fcf', 'netDebt', 'netDebtToEbitda'],
    bank: ['revenue', 'efficiency', 'roe', 'equityToAssets', 'loansToDeposits']
  };
  var REASONS = {
    ai_off: 'The AI read is switched off, so this read is written by rules from the same figures.',
    ip_limit: 'You have asked for several reads in a few minutes, so this one is written by rules from the same figures.',
    daily_cap: 'The daily allowance for AI reads is used up, so this read is written by rules from the same figures.',
    check_failed: 'The AI read used a number that is not in the figures, so it was discarded for a read written by rules.',
    model_error: 'The AI read could not be reached, so this read is written by rules from the same figures.'
  };

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function minus(s) { return String(s).replace(/ - /g, ' − '); }
  function usd(v) {
    var a = Math.abs(v), s = v < 0 ? '-$' : '$';
    if (a >= 1e9) return s + (a / 1e9).toFixed(a >= 1e10 ? 1 : 2) + 'B';
    if (a >= 1e6) return s + (a / 1e6).toFixed(a >= 1e8 ? 0 : 1) + 'M';
    return s + Math.round(a).toLocaleString('en-US');
  }
  function allMetrics(r) {
    var m = {};
    r.sections.forEach(function (s) { s.metrics.forEach(function (x) { m[x.key] = x; }); });
    return m;
  }
  function shown(m) { return m.status === 'ok' ? (m.short || m.display) : (m.status === 'nm' ? 'n/m' : 'n/a'); }

  function setBusy(b) { go.disabled = b; form.setAttribute('aria-busy', b ? 'true' : 'false'); }

  function renderKpis(r) {
    var dl = $('fx-kpis'); dl.textContent = '';
    var m = allMetrics(r);
    (KPIS[r.company.sector === 'bank' ? 'bank' : 'general']).forEach(function (k, i) {
      var x = m[k]; if (!x) return;
      if (k === 'operatingMargin' && x.status !== 'ok' && m.pretaxMargin) x = m.pretaxMargin;
      var d = el('div', i === 0 ? 'fx-key' : null);
      d.appendChild(el('dt', null, x.label));
      d.appendChild(el('dd', null, shown(x)));
      dl.appendChild(d);
    });
  }

  // Five year trend: one small bar chart per measure. The latest year is gold; earlier
  // years are muted. Titles state what changed, computed from the same figures.
  function pct(v) { return (Math.round(v * 1000) / 10).toFixed(1) + '%'; }
  function svgEl(tag, attrs, text) {
    var e = document.createElementNS('http://www.w3.org/2000/svg', tag);
    Object.keys(attrs || {}).forEach(function (k) { e.setAttribute(k, attrs[k]); });
    if (text != null) e.textContent = text;
    return e;
  }
  function barChart(title, years, key, fmt) {
    var pts = years.filter(function (y) { return y[key] != null; });
    var fig = el('figure', 'fx-chart');
    fig.appendChild(el('figcaption', null, title));
    var W = 300, H = 150, top = 22, bottom = 22, n = years.length;
    var vals = pts.map(function (y) { return y[key]; });
    var max = Math.max.apply(null, vals.concat([0])), min = Math.min.apply(null, vals.concat([0]));
    if (max === min) max = min + 1;
    var room = min < 0 ? 16 : 0; // space under negative bars for their labels
    var y0 = function (v) { return top + (max - v) / (max - min) * (H - top - bottom - room); };
    var svg = svgEl('svg', { viewBox: '0 0 ' + W + ' ' + H, role: 'img', 'aria-label': title + ': ' + pts.map(function (y) { return y.label + ' ' + fmt(y[key]); }).join(', ') });
    var slot = W / n, bw = Math.min(40, slot * 0.56);
    svg.appendChild(svgEl('line', { x1: 0, x2: W, y1: y0(0), y2: y0(0), class: 'fx-zero' }));
    years.forEach(function (y, i) {
      var cx = slot * i + slot / 2, last = i === n - 1;
      svg.appendChild(svgEl('text', { x: cx, y: H - 6, 'text-anchor': 'middle', class: 'fx-tick' }, y.label.replace(/^FY(\d\d)(\d\d)$/, 'FY$2')));
      if (y[key] == null) { svg.appendChild(svgEl('text', { x: cx, y: y0(0) - 6, 'text-anchor': 'middle', class: 'fx-tick' }, 'n/a')); return; }
      var v = y[key], yt = y0(Math.max(v, 0)), hgt = Math.max(1, Math.abs(y0(v) - y0(0)));
      svg.appendChild(svgEl('rect', { x: cx - bw / 2, y: yt, width: bw, height: hgt, rx: 1, class: last ? 'fx-bar now' : 'fx-bar' }));
      if (last || i === 0 || pts.length <= 3) svg.appendChild(svgEl('text', { x: cx, y: v >= 0 ? yt - 5 : yt + hgt + 13, 'text-anchor': 'middle', class: last ? 'fx-val now' : 'fx-val' }, fmt(v)));
    });
    fig.appendChild(svg);
    return fig;
  }
  function renderTrend(r) {
    var h = r.history, box = $('fx-trend'), charts = $('fx-charts');
    charts.textContent = '';
    if (!h || !h.years || h.years.length < 3) { box.hidden = true; return; }
    var Y = h.years, first = Y[0], last = Y[Y.length - 1];
    $('fx-trend-h').textContent = 'The last ' + Y.length + ' fiscal years';
    var t1 = h.cagr != null ? 'Revenue ' + (h.cagr >= 0 ? 'grew ' : 'shrank ') + pct(Math.abs(h.cagr)) + ' a year' : 'Revenue';
    charts.appendChild(barChart(t1, Y, 'revenue', usd));
    if (r.company.sector === 'bank') {
      var nm = Y.filter(function (y) { return y.netMargin != null; });
      var na = nm.length ? nm[0].netMargin : null, nb = nm.length ? nm[nm.length - 1].netMargin : null;
      charts.appendChild(barChart(nm.length < 2 ? 'Net margin' : Math.abs(nb - na) < 0.005 ? 'Net margin held near ' + pct(nb) : 'Net margin ' + (nb > na ? 'rose' : 'fell') + ' from ' + pct(na) + ' to ' + pct(nb), Y, 'netMargin', pct));
    } else {
      var mk = Y.filter(function (y) { return y.operatingMargin != null; }).length >= 2 ? 'operatingMargin' : 'pretaxMargin';
      var mName = mk === 'operatingMargin' ? 'Operating margin' : 'Pre-tax margin';
      var om = Y.filter(function (y) { return y[mk] != null; });
      if (om.length >= 2) {
        var a = om[0][mk], b = om[om.length - 1][mk], d = (b - a) * 100;
        var t2 = Math.abs(d) < 0.5 ? mName + ' held near ' + pct(b) : mName + ' ' + (d > 0 ? 'rose' : 'fell') + ' from ' + pct(a) + ' to ' + pct(b);
        charts.appendChild(barChart(t2, Y, mk, pct));
      }
      var f = Y.filter(function (y) { return y.fcf != null; });
      if (f.length >= 2) {
        var neg = f.filter(function (y) { return y.fcf < 0; }).length;
        var t3 = neg === 0 ? 'Free cash flow positive in all ' + f.length + ' years' : neg === f.length ? 'Free cash flow negative in all ' + f.length + ' years' : 'Free cash flow negative in ' + neg + ' of ' + f.length + ' years';
        charts.appendChild(barChart(t3, Y, 'fcf', usd));
      }
    }
    $('fx-trend-note').textContent = 'Fiscal years as each company defines them, ' + first.label + ' to ' + last.label + '. Past years use the latest figures the company reported for them, including restatements.';
    box.hidden = false;
  }

  function renderSections(r, n) {
    var wrap = $('fx-sections'); wrap.textContent = '';
    var textFor = { profitability: n.profitability, cash: n.cash_flow, returns: n.cash_flow, balance: n.balance_sheet };
    r.sections.forEach(function (s) {
      var g = el('div', 'grid-2');
      g.appendChild(el('div', 'label', s.title));
      var body = el('div', 'body');
      var p = el('p', 'fx-read', textFor[s.key] || '');
      p.setAttribute('data-sec', s.key);
      body.appendChild(p);
      var figs = el('details', 'fx-figs');
      figs.appendChild(el('summary', null, 'Show the figures'));
      var tw = el('div', 'table-wrap fx-table');
      var t = el('table');
      var head = el('tr');
      ['Measure', fyLabel(r.filing.periodEnd), fyLabel(r.filing.priorEnd), 'Change'].forEach(function (h, i) { head.appendChild(el('th', i ? 'num' : null, h)); });
      var tb = el('tbody'); tb.appendChild(head);
      s.metrics.forEach(function (x) {
        var tr = el('tr');
        var td = el('td', null, x.label);
        if (x.status !== 'ok' && x.why) td.appendChild(el('small', 'fx-why', x.why));
        tr.appendChild(td);
        tr.appendChild(el('td', 'num', shown(x)));
        tr.appendChild(el('td', 'num', x.status === 'ok' && x.priorShort ? x.priorShort : (x.status === 'ok' && x.priorDisplay ? x.priorDisplay : '')));
        tr.appendChild(el('td', 'num', x.status === 'ok' && x.changeDisplay ? x.changeDisplay : ''));
        tb.appendChild(tr);
      });
      t.appendChild(tb); tw.appendChild(t); figs.appendChild(tw);

      var det = el('details', 'fx-src');
      det.appendChild(el('summary', null, 'How each figure is calculated, with its SEC tag'));
      var ul = el('ul');
      s.metrics.forEach(function (x) {
        var li = el('li');
        li.appendChild(el('strong', null, x.label + '. '));
        li.appendChild(document.createTextNode(minus(x.formula) + '.'));
        var src = (x.parts && x.parts.length ? x.parts : x.sources || []).filter(function (q) { return q.tag && q.tag !== 'derived'; });
        if (src.length) {
          var c = el('span', 'fx-tags');
          src.forEach(function (q) {
            var code = el('code', null, q.tag);
            c.appendChild(code);
            c.appendChild(document.createTextNode(' ' + usd(q.val) + '  '));
          });
          li.appendChild(c);
        }
        ul.appendChild(li);
      });
      det.appendChild(ul);
      figs.appendChild(det);
      body.appendChild(figs);
      g.appendChild(body);
      wrap.appendChild(g);
    });
  }

  // At a glance: three small visuals that carry the main points, built only from the
  // computed figures above (no new data). Each title states the finding.
  function val(m, k) { return m[k] && m[k].status === 'ok' && m[k].value != null ? m[k].value : null; }
  function revenueSplit(r, m) {
    var n = val(m, 'netMargin'), segs;
    if (n === null || n < 0) return null;
    if (r.company.sector === 'bank') {
      var e = val(m, 'efficiency'), p = val(m, 'provisionShare') || 0;
      if (e === null) return null;
      segs = [['Running costs (noninterest expense)', e], ['Provisions for loan losses', p], ['Tax and other items', 1 - e - p - n]];
    } else {
      var om = val(m, 'operatingMargin'), pt = val(m, 'pretaxMargin'), gm = val(m, 'grossMargin');
      if (om !== null && gm !== null) segs = [['Cost of sales', 1 - gm], ['Running costs (sales, admin, R&D)', gm - om], ['Interest, tax and other', om - n]];
      else if (om !== null) segs = [['Operating costs', 1 - om], ['Interest, tax and other', om - n]];
      else if (pt !== null) segs = [['Costs before tax', 1 - pt], ['Tax', pt - n]];
      else return null;
    }
    segs.push(['Profit', n]);
    if (segs.some(function (s) { return s[1] < -0.005; })) return null; // e.g. one off gains above operating profit
    // Whole dollars of each $100 that add up to exactly $100 (largest remainder).
    var raw = segs.map(function (s) { return Math.max(0, s[1]) * 100; });
    var tot = raw.reduce(function (a, b) { return a + b; }, 0) || 1;
    raw = raw.map(function (x) { return x * 100 / tot; });
    var fl = raw.map(Math.floor), left = 100 - fl.reduce(function (a, b) { return a + b; }, 0);
    raw.map(function (x, i) { return [x - fl[i], i]; }).sort(function (a, b) { return b[0] - a[0]; }).slice(0, left).forEach(function (x) { fl[x[1]]++; });
    return segs.map(function (s, i) { return { label: s[0], share: raw[i], dollars: fl[i], profit: i === segs.length - 1 }; });
  }
  function card(title, sub) {
    var c = el('figure', 'fx-card');
    c.appendChild(el('figcaption', null, title));
    if (sub) c.appendChild(el('p', 'fx-card-sub', sub));
    return c;
  }
  function hbars(rows) {
    var max = Math.max.apply(null, rows.map(function (x) { return Math.abs(x.v); }).concat([1]));
    var box = el('div', 'fx-hbars');
    rows.forEach(function (x) {
      var row = el('div', 'fx-hrow' + (x.cls ? ' ' + x.cls : '') + (x.v < 0 && x.cls ? ' negv' : ''));
      row.appendChild(el('span', 'fx-hlab', x.label));
      var track = el('span', 'fx-htrack');
      var bar = el('span', 'fx-hbar' + (x.v < 0 ? ' neg' : ''));
      bar.style.width = Math.max(1, Math.abs(x.v) / max * 100) + '%';
      track.appendChild(bar);
      row.appendChild(track);
      row.appendChild(el('span', 'fx-hval', x.text || usd(x.v)));
      row.title = x.label + ': ' + (x.text || usd(x.v));
      box.appendChild(row);
    });
    return box;
  }
  function renderGlance(r) {
    var box = $('fx-glance'); box.textContent = '';
    var m = allMetrics(r), bank = r.company.sector === 'bank';
    // 1. Where each $100 of revenue went.
    var sp = revenueSplit(r, m);
    if (sp) {
      var profit = sp[sp.length - 1];
      var c1 = card('Of every $100 of revenue, ' + (profit.dollars ? '$' + profit.dollars : 'under $1') + ' was left as profit', 'Where each $100 of sales went in the year');
      var bar = el('div', 'fx-split');
      var leg = el('ul', 'fx-legend');
      sp.forEach(function (s, i) {
        var seg = el('span', 'fx-seg s' + i + (s.profit ? ' profit' : ''));
        seg.style.width = s.share + '%';
        seg.title = s.label + ': $' + s.dollars + ' of every $100';
        if (s.dollars >= 9) seg.textContent = '$' + s.dollars;
        bar.appendChild(seg);
        var li = el('li', s.profit ? 'profit' : null);
        var sw = el('span', 'fx-sw s' + i + (s.profit ? ' profit' : ''));
        li.appendChild(sw);
        li.appendChild(el('span', null, s.label));
        li.appendChild(el('b', null, s.dollars ? '$' + s.dollars : 'under $1'));
        li.addEventListener('mouseenter', function () { bar.children[i].classList.add('hi'); });
        li.addEventListener('mouseleave', function () { bar.children[i].classList.remove('hi'); });
        leg.appendChild(li);
      });
      c1.appendChild(bar); c1.appendChild(leg);
      box.appendChild(c1);
    }
    // 2. Profit to cash (or, for a bank, cash returned to shareholders).
    var ni = val(m, 'netIncome');
    if (bank) {
      var po = val(m, 'payout');
      if (ni !== null && po !== null) {
        var pr = m.payoutRatio && m.payoutRatio.status === 'ok' ? m.payoutRatio.display : null;
        var c2 = card(pr ? 'It paid out ' + pr + ' of its profit to shareholders' : 'Profit and cash paid to shareholders', 'Dividends and buybacks against net income');
        c2.appendChild(hbars([{ label: 'Net income', v: ni }, { label: 'Dividends and buybacks', v: po, cls: 'gold' }]));
        box.appendChild(c2);
      }
    } else {
      var cfo = val(m, 'cfo'), capex = val(m, 'capex'), fcf = val(m, 'fcf');
      if (ni !== null && cfo !== null) {
        var conv = m.fcfConversion && m.fcfConversion.status === 'ok' ? m.fcfConversion.display : null;
        var t2 = fcf === null ? 'Cash from operations against profit'
          : fcf < 0 ? 'Investment spending was more than the cash the business made'
          : conv ? 'Free cash flow was ' + conv + ' of net income' : 'It turned profit into ' + usd(fcf) + ' of free cash flow';
        var c2b = card(t2, 'From profit to the cash left after investment');
        var rows = [{ label: 'Net income', v: ni }, { label: 'Cash from operations', v: cfo }];
        if (capex !== null) rows.push({ label: 'Capital spending', v: -Math.abs(capex) });
        if (fcf !== null) rows.push({ label: 'Free cash flow', v: fcf, cls: 'gold' });
        c2b.appendChild(hbars(rows));
        box.appendChild(c2b);
      }
    }
    // 3. Debt (or, for a bank, the capital cushion).
    if (bank) {
      var eta = val(m, 'equityToAssets');
      if (eta !== null) {
        var c3 = card('Shareholders fund ' + m.equityToAssets.display + ' of the balance sheet', 'Equity as a share of total assets; deposits and other borrowing fund the rest');
        var b3 = el('div', 'fx-split');
        var s1 = el('span', 'fx-seg profit'); s1.style.width = eta * 100 + '%'; s1.title = 'Equity: ' + m.equityToAssets.display;
        var s2 = el('span', 'fx-seg s0'); s2.style.width = (100 - eta * 100) + '%'; s2.title = 'Deposits and other liabilities';
        b3.appendChild(s1); b3.appendChild(s2); c3.appendChild(b3);
        var ld = m.loansToDeposits && m.loansToDeposits.status === 'ok' ? m.loansToDeposits.display : null;
        if (ld) c3.appendChild(el('p', 'fx-card-note', 'It has lent out ' + ld + ' of its deposits.'));
        box.appendChild(c3);
      }
    } else {
      var nd = m.netDebt, lev = m.netDebtToEbitda, debt = val(m, 'debt'), liq = val(m, 'liquid');
      var cov = m.interestCoverage && m.interestCoverage.status === 'ok' ? m.interestCoverage.display : null;
      if (nd && nd.netCash && debt !== null && liq !== null) {
        var c3b = card('More cash than debt: ' + usd(liq - debt) + ' of net cash', 'Borrowings against cash and short-term investments');
        c3b.appendChild(hbars([{ label: 'Debt', v: debt }, { label: 'Cash and investments', v: liq, cls: 'gold' }]));
        box.appendChild(c3b);
      } else if (lev && lev.status === 'ok') {
        var x = lev.value, top = Math.max(5, Math.ceil(x * 1.15));
        var c3c = card('Net debt is ' + lev.display + ' a year of EBITDA', 'Years of operating earnings (before depreciation) it would take to repay net debt');
        var g = el('div', 'fx-gauge');
        [[0, 1, 'Low'], [1, 3, 'Moderate'], [3, top, 'High']].forEach(function (z, i) {
          var b = el('span', 'fx-zone z' + i, z[2]);
          b.style.left = z[0] / top * 100 + '%'; b.style.width = (z[1] - z[0]) / top * 100 + '%';
          g.appendChild(b);
        });
        var mk = el('span', 'fx-mark'); mk.style.left = Math.min(x, top) / top * 100 + '%';
        mk.appendChild(el('span', null, lev.display));
        g.appendChild(mk);
        c3c.appendChild(g);
        var sc = el('div', 'fx-scale');
        [0, 1, 3, top].forEach(function (t) { var s = el('span', null, t + 'x'); s.style.left = t / top * 100 + '%'; sc.appendChild(s); });
        c3c.appendChild(sc);
        var note = 'Bands are a common rule of thumb' + (r.company.sector === 'utility' || r.company.sector === 'reit' ? '; utilities and REITs normally run higher.' : '.');
        if (cov) note += ' Operating profit covers interest ' + cov + '.';
        c3c.appendChild(el('p', 'fx-card-note', note));
        box.appendChild(c3c);
      } else if (debt !== null && liq !== null) {
        var c3d = card('Debt against cash', 'Borrowings against cash and short-term investments');
        c3d.appendChild(hbars([{ label: 'Debt', v: debt }, { label: 'Cash and investments', v: liq, cls: 'gold' }]));
        if (lev && lev.why) c3d.appendChild(el('p', 'fx-card-note', lev.why));
        box.appendChild(c3d);
      }
    }
    box.hidden = !box.children.length;
  }

  // Search: popular companies match instantly on this page; the full SEC list (about
  // 10,000 companies) is searched by /api/search as you type.
  var LOCAL = [];
  (window.FX_SECTORS || []).forEach(function (s) { s.companies.forEach(function (c) { LOCAL.push({ t: c[0], n: c[1] }); }); });
  function nameFor(t) { for (var i = 0; i < LOCAL.length; i++) if (LOCAL[i].t === t) return LOCAL[i].n; return null; }
  function normName(s) { return String(s || '').toLowerCase().replace(/&/g, ' and ').replace(/[.,'’()\/-]/g, ' ').replace(/\s+/g, ' ').trim(); }
  function matchLocal(q) {
    var qt = q.trim().toUpperCase().replace(/\./g, '-'), qn = normName(q);
    if (!qn) return [];
    var hits = [];
    LOCAL.forEach(function (c, i) {
      var n = normName(c.n), sc = null;
      if (c.t === qt) sc = 0;
      else if (n.indexOf(qn) === 0) sc = 1;
      else if (c.t.indexOf(qt) === 0) sc = 2;
      else if ((' ' + n).indexOf(' ' + qn) >= 0) sc = 3;
      if (sc !== null) hits.push([sc, i, c]);
    });
    hits.sort(function (a, b) { return a[0] - b[0] || a[1] - b[1]; });
    return hits.map(function (h) { return h[2]; });
  }
  var sugg = [], active = -1, qseq = 0, timer = null;
  var list = $('fx-suggest');
  function closeSuggest() { list.hidden = true; input.setAttribute('aria-expanded', 'false'); input.removeAttribute('aria-activedescendant'); active = -1; }
  function showSuggest(items, q) {
    sugg = items.slice(0, 8); active = -1; list.textContent = '';
    if (!sugg.length) { closeSuggest(); return; }
    sugg.forEach(function (c, i) {
      var li = el('li', 'fx-opt'); li.id = 'fx-opt-' + i; li.setAttribute('role', 'option');
      li.appendChild(el('span', 'fx-opt-n', c.n));
      li.appendChild(el('span', 'fx-opt-t', c.t));
      li.addEventListener('mousedown', function (e) { e.preventDefault(); explain(c.t, c.n); });
      list.appendChild(li);
    });
    list.hidden = false; input.setAttribute('aria-expanded', 'true');
  }
  function setActive(i) {
    if (!sugg.length) return;
    active = (i + sugg.length) % sugg.length;
    Array.prototype.forEach.call(list.children, function (li, j) { li.setAttribute('aria-selected', j === active ? 'true' : 'false'); });
    input.setAttribute('aria-activedescendant', 'fx-opt-' + active);
  }
  function merge(a, b) {
    var seen = {}, out = [];
    a.concat(b).forEach(function (c) { if (!seen[c.t]) { seen[c.t] = 1; out.push(c); } });
    return out;
  }
  function remote(q) {
    return fetch('/api/search?q=' + encodeURIComponent(q)).then(function (r) { return r.json(); }).then(function (j) { return j.results || []; }).catch(function () { return []; });
  }
  function onType() {
    var q = input.value, my = ++qseq;
    clearTimeout(timer);
    if (!q.trim()) { closeSuggest(); return; }
    var local = matchLocal(q);
    showSuggest(local, q);
    timer = setTimeout(function () {
      remote(q).then(function (rs) { if (my === qseq && input.value === q) { var a = active; showSuggest(merge(local, rs), q); if (a >= 0) setActive(a); } });
    }, 160);
  }
  function submitSearch() {
    if (active >= 0 && sugg[active]) { explain(sugg[active].t, sugg[active].n); return; }
    var v = input.value.trim();
    var paren = v.match(/\(([A-Za-z0-9.\-]{1,10})\)$/);
    if (paren) { explain(paren[1], v.replace(/\s*\([^)]*\)$/, '')); return; }
    if (!v) { status.textContent = 'Type a company name or ticker.'; input.focus(); return; }
    var local = matchLocal(v);
    if (local.length && (local[0].t === v.toUpperCase() || local.length === 1 || normName(local[0].n).indexOf(normName(v)) === 0)) { explain(local[0].t, local[0].n); return; }
    status.textContent = 'Searching…';
    remote(v).then(function (rs) {
      status.textContent = '';
      var best = merge(local, rs)[0];
      if (best) explain(best.t, best.n);
      else if (/^[A-Za-z][A-Za-z0-9.\-]{0,9}$/.test(v)) explain(v);
      else { status.textContent = 'No US listed company matches “' + v + '”. Try a shorter name or the ticker.'; }
    });
  }
  function setupSearch() {
    input.addEventListener('input', onType);
    input.addEventListener('focus', function () { if (input.value.trim() && !/\)$/.test(input.value)) onType(); else if (/\)$/.test(input.value)) input.select(); });
    input.addEventListener('blur', function () { setTimeout(closeSuggest, 120); });
    input.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowDown') { e.preventDefault(); if (list.hidden) onType(); else setActive(active + 1); }
      else if (e.key === 'ArrowUp') { e.preventDefault(); setActive(active - 1); }
      else if (e.key === 'Escape') { closeSuggest(); }
    });
  }

  // Browse by sector.
  var SECTORS = [{ key: 'pop', name: 'Popular', companies: (window.FX_POPULAR || []).map(function (t) { return [t, nameFor(t) || t]; }) }].concat(window.FX_SECTORS || []);
  function showSector(key) {
    var tabs = $('fx-sectors'), cos = $('fx-cos');
    Array.prototype.forEach.call(tabs.children, function (b) { b.setAttribute('aria-selected', b.getAttribute('data-s') === key ? 'true' : 'false'); });
    var s = SECTORS.filter(function (x) { return x.key === key; })[0];
    cos.textContent = '';
    s.companies.forEach(function (c) {
      var b = el('button', 'fx-co-btn'); b.type = 'button'; b.setAttribute('data-t', c[0]);
      b.appendChild(el('span', null, c[1]));
      b.appendChild(el('small', null, c[0]));
      b.addEventListener('click', function () { explain(c[0], c[1]); });
      cos.appendChild(b);
    });
    markSector(current && current.company ? current.company.ticker : null);
  }
  function markSector(t) {
    Array.prototype.forEach.call($('fx-cos').children, function (b) { b.setAttribute('aria-pressed', b.getAttribute('data-t') === t ? 'true' : 'false'); });
  }
  function setupSectors() {
    var tabs = $('fx-sectors');
    SECTORS.forEach(function (s) {
      var b = el('button', 'fx-sector', s.name); b.type = 'button'; b.setAttribute('role', 'tab'); b.setAttribute('data-s', s.key);
      b.addEventListener('click', function () { showSector(s.key); });
      tabs.appendChild(b);
    });
    showSector('pop');
  }

  function fyLabel(iso) {
    if (!iso) return '';
    var d = new Date(iso + 'T00:00:00Z');
    var months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
    return months[d.getUTCMonth()] + ' ' + d.getUTCFullYear();
  }

  function renderNarrative(r, n) {
    $('fx-headline').textContent = n.headline;
    var src = $('fx-source');
    if (n.source === 'claude') src.textContent = 'Read written by Claude from the figures below and checked number by number against them.';
    else if (n.pending) src.textContent = 'Read written by rules from the figures below. Asking Claude for a fuller read…';
    else src.textContent = REASONS[n.reason] || 'Read written by rules from the figures below.';
    document.querySelectorAll('.fx-read').forEach(function (p) {
      var k = p.getAttribute('data-sec');
      p.textContent = k === 'profitability' ? n.profitability : k === 'balance' ? n.balance_sheet : n.cash_flow;
    });
    var w = $('fx-watch'); w.textContent = '';
    (n.watch || []).forEach(function (t) { w.appendChild(el('li', null, t)); });
  }

  function render(r) {
    var c = r.company, f = r.filing;
    $('fx-co-meta').textContent = [c.ticker, c.sicDescription, c.sector !== 'general' ? sectorName(c.sector) + ' measures' : null].filter(Boolean).join(' · ');
    $('fx-co').textContent = c.displayName || c.name;
    var fl = $('fx-filing'); fl.textContent = '';
    fl.appendChild(document.createTextNode('Annual report (Form ' + f.form + ') for the ' + f.periodLabel + ', filed ' + f.filedLabel + '. '));
    var a = el('a', null, 'Open the filing on SEC EDGAR'); a.href = f.url; a.rel = 'noopener'; a.target = '_blank';
    fl.appendChild(a);
    var wb = $('fx-warn'); wb.textContent = '';
    (r.warnings || []).forEach(function (t) { var p = el('p', 'note fx-warning'); p.appendChild(el('strong', null, 'Check this. ')); p.appendChild(document.createTextNode(t)); wb.appendChild(p); });
    renderKpis(r);
    renderGlance(r);
    renderTrend(r);
    renderSections(r, r.narrative);
    renderNarrative(r, r.narrative);
    var nl = $('fx-notes'); nl.textContent = '';
    (r.notes || []).forEach(function (t) { nl.appendChild(el('li', null, t)); });
    $('fx-notes-wrap').hidden = !(r.notes && r.notes.length);
    $('fx-json').href = '/api/financials?ticker=' + encodeURIComponent(c.ticker);
    out.hidden = false;
  }
  function sectorName(s) { return { bank: 'Bank', reit: 'REIT', utility: 'Utility', insurance: 'Insurer' }[s] || s; }

  function getJson(url) {
    return fetch(url, { headers: { accept: 'application/json' } }).then(function (res) {
      return res.json().catch(function () { return { ok: false, error: 'The service returned an unexpected answer.' }; }).then(function (j) { j.httpStatus = res.status; return j; });
    });
  }

  function explain(raw, label) {
    var t = String(raw || '').trim().toUpperCase().replace(/\./g, '-');
    if (!/^[A-Z][A-Z0-9-]{0,9}$/.test(t)) { status.textContent = 'Pick a company from the suggestions, or type its ticker, such as AAPL.'; input.focus(); return; }
    closeSuggest();
    label = label || nameFor(t);
    input.value = label ? label + ' (' + t + ')' : t;
    markSector(t);
    var my = ++seq;
    setBusy(true);
    status.textContent = 'Reading ' + t + '’s latest annual report from SEC EDGAR…';
    try { history.replaceState(null, '', '?t=' + encodeURIComponent(t)); } catch (e) {}
    getJson('/api/financials?ticker=' + encodeURIComponent(t)).then(function (r) {
      if (my !== seq) return;
      if (!r.ok) { setBusy(false); status.textContent = r.error || 'Something went wrong while reading the filing.'; out.hidden = true; return; }
      r.narrative.pending = true;
      current = r;
      render(r);
      status.textContent = '';
      return getJson('/api/explain?ticker=' + encodeURIComponent(t)).then(function (x) {
        if (my !== seq) return;
        setBusy(false);
        if (!x.ok || !x.narrative) { r.narrative.pending = false; r.narrative.reason = 'model_error'; renderNarrative(r, r.narrative); return; }
        current.narrative = x.narrative;
        renderNarrative(r, x.narrative);
      });
    }).catch(function () {
      if (my !== seq) return;
      setBusy(false);
      if (current && !out.hidden && current.narrative.pending) { current.narrative.pending = false; current.narrative.reason = 'model_error'; renderNarrative(current, current.narrative); }
      else status.textContent = 'The service could not be reached. Check your connection and try again.';
    });
  }

  form.addEventListener('submit', function (e) { e.preventDefault(); submitSearch(); });
  setupSearch();
  setupSectors();
  $('fx-link').addEventListener('click', function () {
    var b = this, old = b.textContent;
    if (navigator.clipboard) navigator.clipboard.writeText(location.href).then(function () { b.textContent = 'Link copied'; setTimeout(function () { b.textContent = old; }, 1600); }, function () {});
  });
  var q = new URLSearchParams(location.search).get('t');
  if (q) explain(q);
})();
