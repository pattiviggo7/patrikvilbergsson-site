// Redraws the site's own images in the current design: project and tool thumbnails that show our
// own charts, the sharing cards in img/social, and the icons. Needs Playwright and Pillow.
//   python3 -m http.server 8123 &
//   node projects/site/images.js http://localhost:8123 /tmp/site-images
//   python3 projects/site/images.py /tmp/site-images
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
const [, , BASE, OUT] = process.argv;
const ROOT = path.join(__dirname, '..', '..');

// Thumbnail name: the chart on that page it shows. Tableau and Streamlit screenshots are kept.
const CHARTS = {
  'nee-vs-duk': '.er-dash .ci-chart svg, .chart', whoop: '.chart', 'hubspot-plan': '.chart', eversource: '.chart',
  dcf: '.ci-chart svg', portfolio: '.ci-chart svg', 'break-even': '.ci-chart svg', 'compound-interest': '.ci-chart svg'
};

(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const b = await chromium.launch();
  const shot = async (w, h, scale, url, fn, arg, file, transparent) => {
    const p = await b.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: scale, reducedMotion: 'reduce' });
    await p.goto(BASE + '/' + url); await p.waitForTimeout(900);
    const ok = await p.evaluate(fn, arg); await p.evaluate(() => document.fonts.ready); await p.waitForTimeout(150);
    if (ok === false) console.log('no chart on', url);
    else await p.screenshot({ path: path.join(OUT, file), omitBackground: !!transparent, clip: { x: 0, y: 0, width: w, height: h } });
    await p.close();
  };

  for (const [name, sel] of Object.entries(CHARTS)) {
    await shot(1200, 750, 1, name + '.html', (sel) => {
      const svg = [...document.querySelectorAll(sel)].find(e => e.querySelectorAll('*').length > 5);
      if (!svg) return false;
      const box = document.createElement('div'), clone = svg.cloneNode(true);
      box.style.cssText = 'position:fixed;inset:0;z-index:999;background:#fff;display:grid;place-items:center;padding:60px';
      clone.classList.add('on'); clone.style.cssText = 'width:1080px;height:630px;max-width:none;min-width:0';
      const cls = svg.parentElement.className; const wrap = document.createElement('div'); wrap.className = cls; wrap.appendChild(clone);
      box.appendChild(wrap); document.body.appendChild(box);
      document.querySelectorAll('.to-top').forEach(e => e.remove());
    }, sel, `thumb-${name}.png`);
  }

  const card = ([title, line]) => {
    document.body.innerHTML = '<div class="navy" style="width:1200px;height:630px;padding:84px 90px;display:flex;flex-direction:column;justify-content:space-between">' +
      '<div><h1 style="font-size:74px;line-height:1.05;letter-spacing:-0.03em;max-width:none"></h1><p style="font-size:34px;line-height:1.35;margin-top:28px;max-width:900px"></p></div>' +
      '<p style="font-size:28px;font-weight:600;max-width:none">patrikvilbergsson.com</p></div>';
    document.querySelector('h1').textContent = title; document.querySelector('p').textContent = line;
  };
  await shot(1200, 630, 1, 'index.html', card, ['Patrik Vilbergsson', 'I read company filings and check whether the story holds up.'], 'social-card.png');
  for (const f of fs.readdirSync(path.join(ROOT, 'img', 'social'))) {
    const slug = f.replace('.png', ''), html = fs.readFileSync(path.join(ROOT, slug + '.html'), 'utf8');
    const title = html.match(/<h1[^>]*>([\s\S]*?)<\/h1>/)[1].replace(/<[^>]+>/g, '').replace(/&amp;/g, '&').replace(/&#8209;/g, '-').trim();
    await shot(1200, 630, 1, 'index.html', card, [title, 'By Patrik Vilbergsson'], `social-${f}`);
  }

  const icon = fs.readFileSync(path.join(ROOT, 'favicon.svg'), 'utf8');
  for (const [size, file, square] of [[180, 'apple-touch-icon.png', true], [48, 'favicon-48.png', false]]) {
    await shot(size, size, 1, '404.html', ([svg, square]) => {
      document.documentElement.style.background = document.body.style.background = square ? '#02529C' : 'transparent';
      document.body.innerHTML = svg; document.querySelector('svg').style.cssText = 'display:block;width:100vw;height:100vh';
    }, [icon, square], file, !square);
  }
  await b.close();
})();
