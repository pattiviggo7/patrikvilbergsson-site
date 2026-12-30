// Small helpers: current year, copy to clipboard, filters, theme, counts, charts, interactions,
// the Eversource live price check, the Cmd+K command palette, the chat button and anonymous
// visitor analytics.
document.querySelectorAll('[data-year]').forEach(function (el) {
  el.textContent = new Date().getFullYear();
});

// Visitor analytics, cookie free and anonymous. Two light services:
// 1. Vercel Web Analytics: visitors, page views, referrers, countries, devices.
//    Starts collecting once it is switched on in the Vercel project (Analytics tab).
// 2. Umami Cloud (free Hobby plan): named events for the clicks that matter and
//    time on page. UMAMI_ID below is the site's public website ID (not a secret).
// Both run only on the live domain, so previews and local tests are never counted.
// Visiting any page with ?notrack once switches counting off on that browser
// (for Patrik's own devices); ?track switches it back on.
(function () {
  var UMAMI_ID = 'a0ee9681-28d9-4070-bd49-8fc8825518b0';
  var live = /(^|\.)patrikvilbergsson\.com$/.test(location.hostname);
  var off = false;
  try {
    var qs = new URLSearchParams(location.search);
    if (qs.has('notrack')) localStorage.setItem('pv-notrack', '1');
    if (qs.has('track')) localStorage.removeItem('pv-notrack');
    off = localStorage.getItem('pv-notrack') === '1';
  } catch (e) {}

  var queue = [];
  window.pvTrack = function (name, data) {
    if (!live || off || !UMAMI_ID) return;
    try {
      if (window.umami && window.umami.track) window.umami.track(name, data);
      else queue.push([name, data]);
    } catch (e) {}
  };
  if (!live || off) return;

  window.va = window.va || function () { (window.vaq = window.vaq || []).push(arguments); };
  var va = document.createElement('script');
  va.defer = true; va.src = '/_vercel/insights/script.js';
  document.head.appendChild(va);

  if (!UMAMI_ID) return;
  var um = document.createElement('script');
  um.defer = true; um.src = 'https://cloud.umami.is/script.js';
  um.setAttribute('data-website-id', UMAMI_ID);
  um.onload = function () { queue.splice(0).forEach(function (q) { window.pvTrack(q[0], q[1]); }); };
  document.head.appendChild(um);

  var page = location.pathname.replace(/^\/|\.html$/g, '') || 'home';

  // Clicks: CV, other downloads, LinkedIn, email.
  document.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('a[href]');
    if (!a) return;
    var href = a.getAttribute('href');
    var file = href.split(/[?#]/)[0].split('/').pop();
    if (/Patrik-Vilbergsson-CV\.pdf$/.test(href)) window.pvTrack('CV download', { page: page });
    else if (a.hasAttribute('download') || /\.(pdf|xlsx|csv|pbix|twbx|zip)$/i.test(file)) window.pvTrack('File download', { file: file });
    else if (/linkedin\.com/.test(href)) window.pvTrack('LinkedIn click', { page: page });
    else if (/^mailto:/.test(href)) window.pvTrack('Email click', { page: page });
  }, true);

  // Dashboards: counted once per page when a Tableau or Power BI embed is mostly on screen.
  var embeds = document.querySelectorAll('.embed');
  if (embeds.length && 'IntersectionObserver' in window) {
    var seen = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (!en.isIntersecting) return;
        seen.unobserve(en.target);
        window.pvTrack('Dashboard view', { dashboard: page });
      });
    }, { threshold: 0.4 });
    embeds.forEach(function (f) { seen.observe(f); });
  }

  // Calculators and the explainer: the first time a visitor types into the page's form.
  var used = false;
  document.addEventListener('input', function (e) {
    if (used || !e.target.closest || !e.target.closest('main form') || e.target.closest('.palette')) return;
    used = true;
    window.pvTrack('Tool used', { tool: page });
  }, true);

  // Time on page: seconds the tab was visible, sent once as a range the first time the visitor
  // leaves or hides the tab (the moment browsers reliably allow a last message).
  var shown = 0, since = document.visibilityState === 'visible' ? Date.now() : 0, sent = false;
  function leave() {
    if (since) { shown += Date.now() - since; since = 0; }
    if (sent) return;
    sent = true;
    var s = shown / 1000;
    var range = s < 10 ? 'under 10s' : s < 30 ? '10 to 30s' : s < 60 ? '30 to 60s' : s < 180 ? '1 to 3 min' : s < 600 ? '3 to 10 min' : 'over 10 min';
    window.pvTrack('Time on page', { range: range, page: page });
  }
  document.addEventListener('visibilitychange', function () {
    if (document.visibilityState === 'visible') since = Date.now();
    else leave();
  });
  window.addEventListener('pagehide', leave);
})();

document.querySelectorAll('[data-copy]').forEach(function (btn) {
  btn.addEventListener('click', function () {
    var text = btn.getAttribute('data-copy');
    var done = function () {
      var old = btn.textContent;
      btn.textContent = 'Copied';
      setTimeout(function () { btn.textContent = old; }, 1600);
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done, function () {});
    }
  });
});

// Projects page: filter the cards by category. The buttons stay hidden without JavaScript,
// so the page then simply shows every project. The choice is kept in the address (#sports).
(function () {
  var bar = document.querySelector('[data-filter-bar]');
  if (!bar) return;
  var buttons = bar.querySelectorAll('[data-filter]');
  var cards = document.querySelectorAll('[data-category]');
  function apply(cat) {
    if (!bar.querySelector('[data-filter="' + cat + '"]')) cat = 'all';
    buttons.forEach(function (b) { b.setAttribute('aria-pressed', b.getAttribute('data-filter') === cat ? 'true' : 'false'); });
    cards.forEach(function (c) { c.hidden = cat !== 'all' && c.getAttribute('data-category') !== cat; });
  }
  buttons.forEach(function (b) {
    b.addEventListener('click', function () {
      var cat = b.getAttribute('data-filter');
      history.replaceState(null, '', cat === 'all' ? location.pathname : '#' + cat);
      apply(cat);
    });
  });
  bar.hidden = false;
  apply(location.hash.slice(1) || 'all');
})();

// Equity research hub: show the companies by sector, or in one list ordered by the gap between
// base case and share price. Rows move to their new place, so it is clear where each one went.
(function () {
  var views = document.querySelector('[data-pl-views]');
  var ranked = document.querySelector('[data-pl-ranked]');
  if (!views || !ranked) return;
  var list = ranked.querySelector('ul');
  var groups = Array.prototype.slice.call(document.querySelectorAll('.pl-group[id]'));
  var rows = Array.prototype.slice.call(document.querySelectorAll('.pl-row'));
  var homes = rows.map(function (r) { return r.parentNode; });
  var byGap = rows.slice().sort(function (a, b) { return b.getAttribute('data-gap') - a.getAttribute('data-gap'); });
  var still = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  function show(view) {
    var flat = view === 'gap';
    if (flat !== ranked.hidden) return;
    var from = rows.map(function (r) { return r.getBoundingClientRect().top; });
    if (flat) byGap.forEach(function (r) { list.appendChild(r); });
    else rows.forEach(function (r, i) { homes[i].appendChild(r); });
    groups.forEach(function (g) { g.hidden = flat; });
    ranked.hidden = !flat;
    views.querySelectorAll('button').forEach(function (b) { b.setAttribute('aria-pressed', b.getAttribute('data-view') === view ? 'true' : 'false'); });
    if (still || !rows[0].animate) return;
    rows.forEach(function (r, i) {
      r.animate([{ transform: 'translateY(' + (from[i] - r.getBoundingClientRect().top) + 'px)' }, { transform: 'none' }], { duration: 450, easing: 'cubic-bezier(0.2, 0.7, 0.2, 1)' });
    });
  }
  views.addEventListener('click', function (e) { var b = e.target.closest('button'); if (b) show(b.getAttribute('data-view')); });
  // A link to one sector needs the sectors on the page.
  document.querySelectorAll('.pl-jump a').forEach(function (a) { a.addEventListener('click', function () { show('sector'); }); });
  views.hidden = false;
})();

// Header: the Projects menu closes on Escape, on a click elsewhere and when focus leaves it.
// On phones a Menu button opens the links as one plain list.
(function () {
  var head = document.querySelector('.site-head');
  var btn = head && head.querySelector('[data-menu]');
  var group = head && head.querySelector('.nav-group');
  if (!btn || !group) return;
  var small = window.matchMedia('(max-width: 1020px)');
  function set(open) {
    head.classList.toggle('menu-is-open', open);
    btn.setAttribute('aria-expanded', open ? 'true' : 'false');
    btn.textContent = open ? 'Close' : 'Menu';
  }
  function layout() { set(false); group.open = small.matches; }
  btn.addEventListener('click', function () { set(!head.classList.contains('menu-is-open')); });
  document.addEventListener('click', function (e) { if (!small.matches && !group.contains(e.target)) group.open = false; });
  group.addEventListener('focusout', function (e) { if (!small.matches && e.relatedTarget && !group.contains(e.relatedTarget)) group.open = false; });
  document.addEventListener('keydown', function (e) {
    if (e.key !== 'Escape') return;
    if (small.matches) { if (head.classList.contains('menu-is-open')) { set(false); btn.focus(); } }
    else if (group.open) { group.open = false; group.querySelector('summary').focus(); }
  });
  head.querySelector('.nav').addEventListener('click', function (e) { if (small.matches && e.target.closest('a')) set(false); });
  small.addEventListener('change', layout);
  layout();
})();

// Theme: light by default. The header button switches to dark (forest) and the choice is
// remembered in localStorage. A small script in each page's <head> applies it before paint.
(function () {
  var btn = document.querySelector('[data-theme-toggle]');
  if (!btn) return;
  var root = document.documentElement;
  function label() {
    var dark = root.getAttribute('data-theme') === 'dark';
    btn.title = dark ? 'Light mode' : 'Dark mode';
    btn.setAttribute('aria-label', dark ? 'Switch to light mode' : 'Switch to dark mode');
  }
  btn.addEventListener('click', function () {
    var dark = root.getAttribute('data-theme') !== 'dark';
    if (dark) root.setAttribute('data-theme', 'dark'); else root.removeAttribute('data-theme');
    try { localStorage.setItem('theme', dark ? 'dark' : 'light'); } catch (e) {}
    label();
  });
  label();
})();

// Home page counts: read the Projects and Tools pages and count their cards, so the
// numbers on the home page never go stale. The HTML holds the same numbers as a fallback,
// and projects/site/checks.py fails if the fallback and the pages disagree.
(function () {
  var targets = document.querySelectorAll('[data-count]');
  if (!targets.length || !window.fetch || !window.DOMParser) return;
  var sources = { projects: ['/projects.html', '.row[data-category]'], tools: ['/tools.html', '.row[data-tool]'] };
  Object.keys(sources).forEach(function (key) {
    var els = document.querySelectorAll('[data-count="' + key + '"]');
    if (!els.length) return;
    fetch(sources[key][0]).then(function (r) { return r.ok ? r.text() : Promise.reject(); }).then(function (html) {
      var n = new DOMParser().parseFromString(html, 'text/html').querySelectorAll(sources[key][1]).length;
      if (n > 0) els.forEach(function (el) { el.textContent = n; });
    }).catch(function () {});
  });
})();

// Charts: start each chart's one-time draw-in when it scrolls into view.
(function () {
  var charts = document.querySelectorAll('.chart, .note-chart');
  if (!charts.length) return;
  if (!('IntersectionObserver' in window)) { charts.forEach(function (c) { c.classList.add('on'); }); return; }
  var io = new IntersectionObserver(function (entries) {
    entries.forEach(function (e) {
      if (e.isIntersecting) { e.target.classList.add('on'); io.unobserve(e.target); }
    });
  }, { threshold: 0.35 });
  charts.forEach(function (c) { io.observe(c); });
})();

// Interaction layer: sticky header state, back to top, scroll reveal, spotlight and tilt.
(function () {
  var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var finePointer = window.matchMedia && window.matchMedia('(hover: hover) and (pointer: fine)').matches;

  // Header tightens and frosts after the first few pixels of scroll; back to top shows after one screen.
  var head = document.querySelector('.site-head');
  var top = document.createElement('button');
  top.type = 'button'; top.className = 'to-top'; top.textContent = 'Top ↑';
  top.setAttribute('aria-label', 'Back to top');
  top.addEventListener('click', function () { window.scrollTo({ top: 0, behavior: reduce ? 'auto' : 'smooth' }); });
  document.body.appendChild(top);
  var ticking = false, last = window.scrollY || 0;
  function onScroll() {
    var y = window.scrollY || 0;
    // The chat and Top buttons step aside while the page scrolls down, so they never cover what is being read.
    var end = y + window.innerHeight > document.documentElement.scrollHeight - 120;
    if (Math.abs(y - last) > 6) { document.body.classList.toggle('reading', y > last && y > 80 && !end); last = y; }
    if (head) head.classList.toggle('scrolled', y > 8);
    top.classList.toggle('show', y > window.innerHeight);
    ticking = false;
  }
  window.addEventListener('scroll', function () { if (!ticking) { ticking = true; requestAnimationFrame(onScroll); } }, { passive: true });
  onScroll();

  // Scroll reveal: sections below the first screen fade in once.
  if (!reduce && 'IntersectionObserver' in window) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } });
    }, { threshold: 0.08, rootMargin: '0px 0px -40px 0px' });
    document.querySelectorAll('main > section').forEach(function (s) {
      if (s.getBoundingClientRect().top > window.innerHeight) { s.classList.add('sr'); io.observe(s); }
    });
  }

  if (!finePointer) return;

  // Spotlight: one listener moves the light on every thumbnail near the mouse.
  var thumbs = Array.prototype.slice.call(document.querySelectorAll('.thumb'));
  if (thumbs.length) {
    document.body.classList.add('spot-on');
    var mx = 0, my = 0, queued = false;
    function paint() {
      thumbs.forEach(function (t) {
        var r = t.getBoundingClientRect();
        if (r.bottom < -200 || r.top > window.innerHeight + 200) return;
        t.style.setProperty('--mx', (mx - r.left) + 'px');
        t.style.setProperty('--my', (my - r.top) + 'px');
      });
      queued = false;
    }
    document.addEventListener('pointermove', function (e) {
      mx = e.clientX; my = e.clientY;
      if (!queued) { queued = true; requestAnimationFrame(paint); }
    }, { passive: true });
  }
})();

// Eversource live check: fetch the latest ES price from /api/es-price (a small Vercel function
// with no API key) and restate where it sits against the memo's fair value range. Without
// JavaScript, or if the price cannot be loaded, the block keeps the memo's 3 Dec 2026 price.
(function () {
  var box = document.querySelector('[data-live-price]');
  if (!box || !window.fetch) return;
  var cases = { bear: +box.dataset.bear, base: +box.dataset.base, bull: +box.dataset.bull };
  var lo = +box.dataset.min, hi = +box.dataset.max;
  function pct(fv, p) { var v = (fv / p - 1) * 100; return (v >= 0 ? '+' : '−') + Math.abs(v).toFixed(1) + '%'; }
  function words(fv, p) { var v = (fv / p - 1) * 100; return Math.abs(v).toFixed(1) + '% ' + (v >= 0 ? 'above' : 'below'); }
  function set(sel, txt) { box.querySelectorAll(sel).forEach(function (el) { el.textContent = txt; }); }
  fetch('/api/es-price', { headers: { Accept: 'application/json' } })
    .then(function (r) { return r.ok ? r.json() : Promise.reject(); })
    .then(function (q) {
      var p = +q.price;
      if (!(p > 10 && p < 500)) return Promise.reject();
      var when = new Date(q.asOf);
      var stamp = q.dateOnly
        ? 'the ' + when.toLocaleDateString('en-GB', { timeZone: 'UTC', day: 'numeric', month: 'short', year: 'numeric' }) + ' close'
        : when.toLocaleString('en-GB', { timeZone: 'America/New_York', day: 'numeric', month: 'short', year: 'numeric', hour: 'numeric', minute: '2-digit', hour12: true }) + ' New York time';
      set('[data-lp-price]', '$' + p.toFixed(2));
      set('[data-lp-when]', stamp);
      set('[data-lp-source]', q.source);
      set('[data-lp-base]', words(cases.base, p));
      set('[data-lp-bear]', words(cases.bear, p));
      set('[data-lp-bull]', words(cases.bull, p));
      var dot = box.querySelector('[data-lp-dot]');
      if (dot) dot.style.left = Math.max(0, Math.min(100, (p - lo) / (hi - lo) * 100)) + '%';
      box.classList.add('is-live');
      // Same restatement as a row in the fair value table, if the page has one.
      var row = document.querySelector('[data-lp-row]');
      if (row) {
        row.querySelector('[data-lp-row-label]').textContent = 'Against $' + p.toFixed(2) + ' (latest)';
        ['bear', 'base', 'bull'].forEach(function (k) { row.querySelector('[data-lp-row-' + k + ']').textContent = pct(cases[k], p); });
        row.hidden = false;
      }
    })
    .catch(function () { box.classList.add('is-fallback'); });
})();

// Command palette: Cmd+K (Ctrl+K on Windows) or the Search button in the header opens a
// search across every page, project and tool. Projects and tools are read from the
// Projects and Tools pages themselves, so the list never goes stale.
(function () {
  if (!window.HTMLDialogElement || !window.fetch || !window.DOMParser) return;
  var head = document.querySelector('.site-head .wrap');
  var toggle = document.querySelector('[data-theme-toggle]');
  if (!head) return;
  var mac = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent);
  var open = document.createElement('button');
  open.type = 'button'; open.className = 'search-open';
  open.title = 'Search (' + (mac ? '⌘K' : 'Ctrl K') + ')';
  open.innerHTML = '<svg class="ic" aria-hidden="true" focusable="false"><use href="/img/icons.svg#search"/></svg>';
  open.setAttribute('aria-label', 'Search the site (' + (mac ? 'Command' : 'Control') + ' K)');
  if (toggle && toggle.parentNode) toggle.parentNode.insertBefore(open, toggle); else head.appendChild(open);

  var items = [
    { t: 'Recruiter view', d: 'The 60 second version: pitch, three projects, CV', h: 'recruiter.html', g: 'Pages' },
    { t: 'Home', d: 'Featured work and contact', h: '/index.html', g: 'Pages' },
    { t: 'Projects', d: 'Every dashboard and research project', h: '/projects.html', g: 'Pages' },
    { t: 'Tools', d: 'Interactive finance calculators', h: '/tools.html', g: 'Pages' },
    { t: 'Process', d: 'How every number is checked, and the Power BI model', h: '/process.html', g: 'Pages' },
    { t: 'About', d: 'Background, strengths, career goals', h: '/about.html', g: 'Pages' },
    { t: 'Download CV (PDF)', d: 'One page resume', h: '/Patrik-Vilbergsson-CV.pdf', g: 'Actions' },
    { t: 'Contact', d: 'Email and LinkedIn', h: '/about.html#contact', g: 'Actions' },
    { t: 'LinkedIn', d: 'Profile', h: 'https://www.linkedin.com/in/patrikvilbergsson/', g: 'Actions' },
    { t: 'Switch light or dark theme', d: 'Theme', run: function () { if (toggle) toggle.click(); }, g: 'Actions' }
  ];
  // Sections of the current page that carry an id, so a long page can be jumped through.
  document.querySelectorAll('main h2').forEach(function (h) {
    var host = h.id ? h : h.closest('section[id]');
    if (host && h.textContent.trim()) items.push({ t: h.textContent.trim(), d: '', h: '#' + host.id, g: 'On this page' });
  });
  // Root relative links, so search also works from the 404 page at any depth.
  function root(h) { return /^(https?:|mailto:|\/|#)/.test(h) ? h : '/' + h; }
  var loaded = false;
  function load() {
    if (loaded) return; loaded = true;
    [['/projects.html', '.row[data-category]', 'Projects'], ['/tools.html', '.row[data-tool]', 'Tools']].forEach(function (src) {
      fetch(src[0]).then(function (r) { return r.ok ? r.text() : Promise.reject(); }).then(function (html) {
        new DOMParser().parseFromString(html, 'text/html').querySelectorAll(src[1]).forEach(function (row) {
          var a = row.querySelector('h3 a'); if (!a) return;
          var tool = row.querySelector('.tool');
          if (tool) tool.querySelectorAll('br').forEach(function (br) { br.replaceWith(', '); });
          items.push({ t: a.textContent.trim(), d: tool ? tool.textContent.replace(/\s+/g, ' ').trim() : '', k: row.textContent, h: root(a.getAttribute('href')), g: src[2] });
        });
        if (dlg.open) render();
      }).catch(function () {});
    });
  }

  var dlg = document.createElement('dialog');
  dlg.className = 'palette';
  dlg.setAttribute('aria-label', 'Search the site');
  dlg.innerHTML = '<form method="dialog" class="palette-form"><label class="sr-only" for="pal-q">Search projects, tools and pages</label>' +
    '<input id="pal-q" type="search" autocomplete="off" spellcheck="false" placeholder="Search projects, tools and pages" role="combobox" aria-expanded="true" aria-controls="pal-list" aria-autocomplete="list">' +
    '<ul id="pal-list" role="listbox"></ul><p class="palette-foot"><span><kbd>↑</kbd> <kbd>↓</kbd> move</span><span><kbd>Enter</kbd> open</span><span><kbd>Esc</kbd> close</span></p></form>';
  document.body.appendChild(dlg);
  var q = dlg.querySelector('input'), list = dlg.querySelector('ul'), shown = [], sel = 0;

  function score(it, words) {
    var title = it.t.toLowerCase(), all = (it.t + ' ' + (it.d || '') + ' ' + (it.k || '')).toLowerCase(), s = 0;
    for (var i = 0; i < words.length; i++) {
      var w = words[i];
      if (title.indexOf(w) === 0) s += 6; else if (title.indexOf(' ' + w) > -1) s += 4; else if (title.indexOf(w) > -1) s += 3;
      else if (all.indexOf(w) > -1) s += 1; else return 0;
    }
    return s;
  }
  function render() {
    var words = q.value.toLowerCase().split(/\s+/).filter(Boolean);
    var order = { Projects: 0, Tools: 1, Pages: 2, Actions: 3, 'On this page': 4 };
    shown = items.map(function (it, i) { return { it: it, s: words.length ? score(it, words) : 1, i: i }; })
      .filter(function (x) { return x.s > 0 && (words.length || x.it.g !== 'On this page'); })
      .sort(function (a, b) { return words.length ? (b.s - a.s || a.i - b.i) : (order[a.it.g] - order[b.it.g] || a.i - b.i); })
      .slice(0, 9).map(function (x) { return x.it; });
    sel = Math.min(sel, Math.max(0, shown.length - 1));
    list.innerHTML = '';
    if (!shown.length) { list.innerHTML = '<li class="palette-empty">Nothing matches. Try a company, a tool or a skill, like "DCF" or "Tableau".</li>'; q.removeAttribute('aria-activedescendant'); return; }
    shown.forEach(function (it, i) {
      var li = document.createElement('li');
      li.id = 'pal-' + i; li.setAttribute('role', 'option');
      var t = document.createElement('span'); t.className = 'palette-t'; t.textContent = it.t;
      var d = document.createElement('span'); d.className = 'palette-d'; d.textContent = it.g + (it.d ? ' · ' + it.d : '');
      li.appendChild(t); li.appendChild(d);
      li.addEventListener('mousemove', function () { if (sel !== i) { sel = i; mark(); } });
      li.addEventListener('click', function () { go(it); });
      list.appendChild(li);
    });
    mark();
  }
  function mark() {
    list.querySelectorAll('[role="option"]').forEach(function (li, i) { li.setAttribute('aria-selected', i === sel ? 'true' : 'false'); });
    var cur = document.getElementById('pal-' + sel);
    if (cur) { q.setAttribute('aria-activedescendant', cur.id); cur.scrollIntoView({ block: 'nearest' }); }
  }
  function go(it) {
    dlg.close();
    if (it.run) { it.run(); return; }
    if (it.h.charAt(0) === '#') { var el = document.getElementById(it.h.slice(1)); if (el) el.scrollIntoView(); history.replaceState(null, '', it.h); return; }
    location.href = it.h;
  }
  function show() {
    load(); q.value = ''; sel = 0; render();
    if (!dlg.open) dlg.showModal();
    q.focus();
  }
  open.addEventListener('click', show);
  q.addEventListener('input', function () { sel = 0; render(); });
  q.addEventListener('keydown', function (e) {
    if (e.key === 'ArrowDown') { e.preventDefault(); if (shown.length) { sel = (sel + 1) % shown.length; mark(); } }
    else if (e.key === 'ArrowUp') { e.preventDefault(); if (shown.length) { sel = (sel - 1 + shown.length) % shown.length; mark(); } }
    else if (e.key === 'Enter') { e.preventDefault(); if (shown[sel]) go(shown[sel]); }
  });
  dlg.addEventListener('click', function (e) { if (e.target === dlg) dlg.close(); });   // a click on the backdrop
  document.addEventListener('keydown', function (e) {
    if ((e.metaKey || e.ctrlKey) && !e.altKey && !e.shiftKey && (e.key === 'k' || e.key === 'K')) {
      e.preventDefault(); if (dlg.open) dlg.close(); else show();
    }
  });
})();

// Home featured story. Each small chart plays when it comes into view. On a laptop (and not
// with reduced motion or ?featured=cards) the three pieces become a scroll story: the text
// scrolls on the left, and the chart on the right stays in place and switches to the piece
// being read, replaying its motion each time.
(function () {
  var story = document.querySelector('[data-story]');
  if (!story) {
    // Pages without a story (the home research cards): each small chart plays once in view.
    var loose = document.querySelectorAll('.viz');
    if (!loose.length) return;
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches || !('IntersectionObserver' in window)) { loose.forEach(function (v) { v.classList.add('on'); }); return; }
    var vio = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add('on'); vio.unobserve(e.target); } });
    }, { threshold: 0.45 });
    loose.forEach(function (v) { vio.observe(v); });
    return;
  }
  var steps = Array.prototype.slice.call(story.querySelectorAll('.story-step'));
  var vizzes = steps.map(function (s) { return s.querySelector('.viz'); });
  var reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (reduce || !('IntersectionObserver' in window)) { vizzes.forEach(function (v) { v.classList.add('on'); }); return; }

  var wide = window.matchMedia('(min-width: 861px)');
  var cardsOnly = /[?&]featured=cards\b/.test(location.search);
  var stage = null, pager = null, stepIO = null, cardIO = null;

  function activate(i) {
    steps.forEach(function (s, j) { s.classList.toggle('active', j === i); });
    vizzes.forEach(function (v, j) {
      v.classList.toggle('active', j === i);
      if (j === i) { requestAnimationFrame(function () { requestAnimationFrame(function () { v.classList.add('on'); }); }); }
      else v.classList.remove('on');
    });
    if (pager) Array.prototype.forEach.call(pager.children, function (d, j) { d.classList.toggle('on', j === i); });
  }

  function toStory() {
    if (cardIO) { cardIO.disconnect(); cardIO = null; }
    stage = document.createElement('div');
    stage.className = 'story-stage';
    vizzes.forEach(function (v) { v.classList.remove('on'); stage.appendChild(v); });
    pager = document.createElement('div');
    pager.className = 'story-pager';
    pager.setAttribute('aria-hidden', 'true');
    steps.forEach(function () { pager.appendChild(document.createElement('i')); });
    stage.appendChild(pager);
    story.appendChild(stage);
    story.classList.add('is-scrolly');
    stepIO = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) { if (e.isIntersecting) activate(steps.indexOf(e.target)); });
    }, { rootMargin: '-45% 0px -45% 0px' });
    steps.forEach(function (s) { stepIO.observe(s); });
    activate(0);
  }

  function toCards() {
    if (stepIO) { stepIO.disconnect(); stepIO = null; }
    if (stage) {
      vizzes.forEach(function (v, i) { v.classList.remove('active'); steps[i].appendChild(v); });
      stage.remove(); stage = null; pager = null;
    }
    story.classList.remove('is-scrolly');
    steps.forEach(function (s) { s.classList.remove('active'); });
    cardIO = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add('on'); cardIO.unobserve(e.target); } });
    }, { threshold: 0.4 });
    vizzes.forEach(function (v) { v.classList.remove('on'); cardIO.observe(v); });
  }

  function pick() { if (wide.matches && !cardsOnly) { if (!stage) toStory(); } else toCards(); }
  pick();
  if (wide.addEventListener) wide.addEventListener('change', pick);
})();

// Findings first (Dec 2026): a link to anything folded inside "How I did it" opens it.
(function () {
  function openTarget() {
    var id = decodeURIComponent(location.hash.slice(1));
    var el = id && document.getElementById(id);
    if (!el) return;
    var opened = false;
    if (el.tagName === "DETAILS" && !el.open) { el.open = true; opened = true; }
    for (var d = el.parentElement && el.parentElement.closest("details"); d; d = d.parentElement && d.parentElement.closest("details")) {
      if (!d.open) { d.open = true; opened = true; }
    }
    if (opened) el.scrollIntoView();
  }
  window.addEventListener("hashchange", openTarget);
  if (location.hash) openTarget();
})();

// Chat assistant: this only adds the button. The panel itself (chat.js, chat.css) loads on the
// first click, or straight away if a conversation was open on the previous page.
(function () {
  if (!window.fetch || !window.TextDecoder || !window.Promise) return;
  var btn = document.createElement('button');
  btn.type = 'button'; btn.className = 'chat-open'; btn.innerHTML = 'Ask<span> about my work</span>';
  btn.setAttribute('aria-label', 'Ask about my work');
  btn.setAttribute('aria-haspopup', 'dialog');
  btn.setAttribute('aria-expanded', 'false');
  document.body.appendChild(btn);
  document.body.classList.add('has-chat');
  var loading = false;
  function start(focus) {
    if (window.pvChat) { window.pvChat.open(focus); return; }
    if (loading) return;
    loading = true;
    btn.setAttribute('aria-busy', 'true');
    var css = document.createElement('link');
    css.rel = 'stylesheet'; css.href = '/chat.css';
    var js = document.createElement('script');
    js.src = '/chat.js';
    var ready = 0;
    function done() { if (++ready === 2) { btn.removeAttribute('aria-busy'); window.pvChat.init(btn); window.pvChat.open(focus); } }
    function failed() { loading = false; btn.removeAttribute('aria-busy'); css.remove(); js.remove(); }
    css.onload = js.onload = done;
    css.onerror = js.onerror = failed;
    document.head.appendChild(css); document.head.appendChild(js);
  }
  btn.addEventListener('click', function () { start(true); });
  try { if (JSON.parse(sessionStorage.getItem('pv-chat') || '{}').open) start(false); } catch (e) {}
})();
