// Redraws the site's own images in the current design: thumbnails that show our own charts, the
// sharing cards in img/social, and the icons. Tableau screenshots are kept. Needs Playwright and Pillow.
// The Explainer thumbnail needs a local server that also runs /api (vercel dev); without it that one is skipped.
//   python3 -m http.server 8123 &
//   node projects/site/images.js http://localhost:8123 /tmp/site-images
//   python3 projects/site/images.py /tmp/site-images
// A third argument, a page name such as sports-teams, draws that page's thumbnail and sharing card only.
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
const [, , BASE, OUT, ONLY] = process.argv;
const ROOT = path.join(__dirname, '..', '..');

// Thumbnail name: the chart on that page it shows.
const CHARTS = {
  'nee-vs-duk': '.chart', 'sports-teams': '[aria-labelledby^="c1"]', 'visa-vs-mastercard': '[aria-labelledby^="c2"]', 'big-banks': '[aria-labelledby^="c1"]', 'oil-majors': '[aria-labelledby^="c2"]', whoop: '.chart', 'hubspot-plan': '.chart', eversource: '.chart', 'client-portfolio': '.chart',
  portfolio: '#op-p-frontier svg', 'break-even': '.ci-chart svg', 'compound-interest': '.ci-chart svg'
};

// Tools shown as the working page itself: the element that opens the picture.
const PAGES = { dcf: ['dcf.html', '#dcf-headline'], explainer: ['explainer.html?t=AAPL', '#fx-out'], 'research-copilot': ['research-copilot.html', '#rc-out'] };

(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const b = await chromium.launch();
  const shot = async (w, h, url, fn, arg, file, transparent) => {
    const p = await b.newPage({ viewport: { width: w, height: h }, reducedMotion: 'reduce' });
    await p.goto(BASE + '/' + url); await p.waitForTimeout(900);
    const ok = await p.evaluate(fn, arg); await p.evaluate(() => document.fonts.ready); await p.waitForTimeout(250);
    if (ok === false) console.log('no chart on', url);
    else await p.screenshot({ path: path.join(OUT, file), omitBackground: !!transparent, clip: { x: 0, y: 0, width: w, height: h } });
    await p.close();
  };

  // At thumbnail size a chart's labels are too small to read, so the picture shows the marks alone,
  // cropped to them and drawn heavier. The title and finding beside it say what they mean.
  for (const [name, sel] of Object.entries(CHARTS)) {
    if (ONLY && name !== ONLY) continue;
    await shot(1200, 750, name + '.html', (sel) => {
      const svg = [...document.querySelectorAll(sel)].find(e => e.querySelectorAll('*').length > 5);
      if (!svg) return false;
      const box = document.createElement('div'), wrap = document.createElement('div'), clone = svg.cloneNode(true);
      box.style.cssText = 'position:fixed;inset:0;z-index:999;background:var(--band);display:grid;place-items:center';
      clone.classList.add('on'); clone.style.cssText = 'width:1080px;height:640px;max-width:none;min-width:0;overflow:visible';
      wrap.className = svg.parentElement.className; wrap.style.cssText = 'border:0;background:none;margin:0;max-width:none;overflow:visible';
      wrap.appendChild(clone); box.appendChild(wrap); document.body.appendChild(box);
      clone.querySelectorAll('text, title').forEach(t => t.remove());
      clone.querySelectorAll('*').forEach(e => { e.style.transition = 'none'; });
      // Legend keys sit above the plot; without their labels they would read as data.
      const tops = [...clone.querySelectorAll('.grid')].map(g => g.getBBox().y), top = tops.length ? Math.min(...tops) : -1e9;
      clone.querySelectorAll('rect, circle, line').forEach(e => { const b = e.getBBox(); if (b.y + b.height < top) e.remove(); });
      let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
      const grid = e => /grid|axis/.test(e.getAttribute('class') || '');
      clone.querySelectorAll('rect, circle, line, path, polyline, polygon').forEach(e => {
        const b = e.getBBox(), st = getComputedStyle(e);
        if (grid(e) || st.display === 'none' || (st.fill === 'none' && st.stroke === 'none') || (!b.width && !b.height)) return;
        if (st.fill === 'rgba(0, 0, 0, 0)' || st.fillOpacity === '0') return;
        x0 = Math.min(x0, b.x); y0 = Math.min(y0, b.y); x1 = Math.max(x1, b.x + b.width); y1 = Math.max(y1, b.y + b.height);
      });
      clone.setAttribute('viewBox', [x0 - 6, y0 - 6, x1 - x0 + 12, y1 - y0 + 12].join(' '));
      clone.removeAttribute('width'); clone.removeAttribute('height');
      const heavier = 1.5;
      clone.querySelectorAll('circle').forEach(c => { if (+c.getAttribute('r') > 2) c.setAttribute('r', c.getAttribute('r') * heavier); });
      clone.querySelectorAll('polyline, path, .line').forEach(e => { const w = parseFloat(getComputedStyle(e).strokeWidth); if (w >= 2 && getComputedStyle(e).fill === 'none') e.style.strokeWidth = w * heavier; });
    }, sel, `thumb-${name}.png`);
  }

  for (const [name, [url, sel]] of Object.entries(PAGES)) {
    if (ONLY && name !== ONLY) continue;
    // Drawn at 800px wide so the words stay readable in a small picture.
    const p = await b.newPage({ viewport: { width: 800, height: 500 }, deviceScaleFactor: 1.5, reducedMotion: 'reduce' });
    await p.goto(BASE + '/' + url); await p.waitForTimeout(name === 'explainer' ? 9000 : 2500);
    const ok = await p.evaluate(sel => {
      const el = document.querySelector(sel); if (!el || !el.offsetHeight) return false;
      document.documentElement.style.scrollBehavior = 'auto';
      document.querySelectorAll('.site-head, .chat-open, .to-top').forEach(e => { e.style.display = 'none'; });
      window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - 28); return true;
    }, sel);
    if (ok) await p.screenshot({ path: path.join(OUT, `thumb-${name}.png`) }); else console.log('not shown:', name);
    await p.close();
  }

  // Home page picture of the Explainer: its headline and the "every $100" chart, as a phone shows them, dark theme.
  if (!ONLY) {
    const p = await b.newPage({ viewport: { width: 300, height: 1400 }, deviceScaleFactor: 3, reducedMotion: 'reduce' });
    await p.addInitScript(() => localStorage.setItem('theme', 'dark'));
    await p.goto(BASE + '/explainer.html?t=AAPL'); await p.waitForTimeout(9000);
    const clip = await p.evaluate(() => {
      const head = document.querySelector('#fx-out .ci-headline, #fx-headline'), cardEl = document.querySelector('#fx-out .fx-card');
      if (!head || !cardEl || !cardEl.offsetHeight) return null;
      document.querySelectorAll('body *').forEach(e => { if (/fixed|sticky/.test(getComputedStyle(e).position)) e.style.display = 'none'; });
      for (let e = head.nextElementSibling; e && !e.contains(cardEl); e = e.nextElementSibling) e.style.display = 'none';
      const top = head.getBoundingClientRect().top + scrollY, end = cardEl.getBoundingClientRect().bottom + scrollY;
      return { x: 0, y: top - 14, width: 300, height: end - top + 28 };
    });
    if (clip) await p.screenshot({ path: path.join(OUT, 'feature-explainer.png'), clip, fullPage: true }); else console.log('not shown: feature explainer');
    await p.close();
  }

  const card = ([title, line, photo]) => {
    document.body.className = '';
    document.body.innerHTML = '<div style="position:relative;width:1200px;height:630px;background:var(--paper);overflow:hidden">' +
      '<div style="position:absolute;inset:0 0 0 auto;width:400px"><img src="/img/photos/' + photo + '.webp" style="width:100%;height:100%;object-fit:cover"></div>' +
      '<div style="position:absolute;left:70px;top:64px;width:680px;height:502px;display:flex;flex-direction:column">' +
      '<div class="brand"><svg style="width:76px;height:48px" viewBox="0 0 121 76"></svg></div>' +
      '<h1 style="margin-top:auto;font-size:62px;line-height:1.04;max-width:none"></h1>' +
      '<p style="margin-top:26px;padding-top:22px;border-top:1px solid var(--ink);font-size:27px;max-width:none"></p></div></div>';
    return fetch('/index.html').then(r => r.text()).then(t => {
      document.querySelector('.brand svg').innerHTML = new DOMParser().parseFromString(t, 'text/html').querySelector('.mark').innerHTML;
      const h = document.querySelector('h1'); h.textContent = title; document.querySelector('p').textContent = line;
      for (let s = 62; h.offsetHeight > 330 && s > 40; s -= 2) h.style.fontSize = s + 'px';
      return Promise.all([...document.images].map(i => i.decode()));
    }).then(() => true);
  };
  const PHOTO = { nextera: 'wind', duke: 'pylons', 'nee-vs-duk': 'wind', portfolio: 'frontier', utilities: 'pylons',
    'oil-majors': 'platform-wide', exxonmobil: 'refinery-wide', chevron: 'refinery-bay-wide', conocophillips: 'pumpjack-wide',
    'sports-teams': 'stadium-wide', 'big-banks': 'rockefeller-wide', jpmorgan: 'midtown-wide', 'bank-of-america': 'charlotte-wide', 'wells-fargo': 'san-francisco-wide', citigroup: 'downtown-wide' };
  if (!ONLY) await shot(1200, 630, 'about.html', card, ['Patrik Vilbergsson', 'Investment analysis and financial research', 'tower-1800'], 'social-card.png');
  for (const f of ONLY ? [ONLY + '.png'] : fs.readdirSync(path.join(ROOT, 'img', 'social'))) {
    const slug = f.replace('.png', ''), html = fs.readFileSync(path.join(ROOT, slug + '.html'), 'utf8');
    const title = html.match(/<h1[^>]*>([\s\S]*?)<\/h1>/)[1].replace(/<[^>]+>/g, '').replace(/&amp;/g, '&').replace(/&#8209;/g, '-').replace(/&#x27;/g, "'").trim();
    await shot(1200, 630, 'about.html', card, [title, 'Patrik Vilbergsson', PHOTO[slug] || 'tower-1800'], `social-${f}`);
  }

  if (ONLY) { await b.close(); return; }
  const icon = fs.readFileSync(path.join(ROOT, 'favicon.svg'), 'utf8');
  for (const [size, file, square] of [[180, 'apple-touch-icon.png', true], [48, 'favicon-48.png', false]]) {
    await shot(size, size, '404.html', ([svg, square]) => {
      document.documentElement.style.background = document.body.style.background = square ? '#12291F' : 'transparent';
      document.body.innerHTML = svg; document.querySelector('svg').style.cssText = 'display:block;width:100vw;height:100vh';
    }, [icon, square], file, !square);
  }
  await b.close();
})();
