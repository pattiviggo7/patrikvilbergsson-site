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
      t.appendChild(tb); tw.appendChild(t); body.appendChild(tw);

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
      body.appendChild(det);
      g.appendChild(body);
      wrap.appendChild(g);
    });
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

  function explain(raw) {
    var t = String(raw || '').trim().toUpperCase().replace(/\./g, '-');
    if (!/^[A-Z][A-Z0-9-]{0,9}$/.test(t)) { status.textContent = 'Enter a US stock ticker, such as AAPL or JPM.'; input.focus(); return; }
    input.value = t;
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

  form.addEventListener('submit', function (e) { e.preventDefault(); explain(input.value); });
  form.querySelectorAll('[data-t]').forEach(function (b) { b.addEventListener('click', function () { explain(b.getAttribute('data-t')); }); });
  $('fx-link').addEventListener('click', function () {
    var b = this, old = b.textContent;
    if (navigator.clipboard) navigator.clipboard.writeText(location.href).then(function () { b.textContent = 'Link copied'; setTimeout(function () { b.textContent = old; }, 1600); }, function () {});
  });
  var q = new URLSearchParams(location.search).get('t');
  if (q) explain(q);
})();
