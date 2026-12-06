// Small helpers only: current year and copy-to-clipboard for the email address.
document.querySelectorAll('[data-year]').forEach(function (el) {
  el.textContent = new Date().getFullYear();
});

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

// Theme: dark by default. The header button switches to light and the choice is
// remembered in localStorage. A small script in each page's <head> applies it before paint.
(function () {
  var btn = document.querySelector('[data-theme-toggle]');
  if (!btn) return;
  var root = document.documentElement;
  function label() {
    var light = root.getAttribute('data-theme') === 'light';
    btn.textContent = light ? 'Dark' : 'Light';
    btn.setAttribute('aria-label', light ? 'Switch to dark mode' : 'Switch to light mode');
  }
  btn.addEventListener('click', function () {
    var light = root.getAttribute('data-theme') !== 'light';
    if (light) root.setAttribute('data-theme', 'light'); else root.removeAttribute('data-theme');
    try { localStorage.setItem('theme', light ? 'light' : 'dark'); } catch (e) {}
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
  var sources = { projects: ['projects.html', '.row[data-category]'], tools: ['tools.html', '.row[data-tool]'] };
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
  var charts = document.querySelectorAll('.chart');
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
  var ticking = false;
  function onScroll() {
    var y = window.scrollY || 0;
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

  // Tilt: home feature images lean up to 3 degrees towards the mouse and settle back.
  if (reduce) return;
  document.querySelectorAll('.feature .thumb').forEach(function (t) {
    t.addEventListener('pointermove', function (e) {
      var r = t.getBoundingClientRect();
      var px = (e.clientX - r.left) / r.width - 0.5, py = (e.clientY - r.top) / r.height - 0.5;
      t.style.setProperty('--ry', (px * 6).toFixed(2) + 'deg');
      t.style.setProperty('--rx', (-py * 6).toFixed(2) + 'deg');
    });
    t.addEventListener('pointerleave', function () { t.style.setProperty('--rx', '0deg'); t.style.setProperty('--ry', '0deg'); });
  });
})();
