// Print memo/memo.html to Eversource-thesis-memo.pdf with the pre installed Playwright Chromium.
//   node projects/eversource/make_pdf.js
const path = require('path');
const { chromium } = require('playwright');
(async () => {
  const here = __dirname;
  const b = await chromium.launch();
  const p = await b.newPage();
  await p.goto('file://' + path.join(here, 'memo', 'memo.html'));
  await p.waitForTimeout(500);
  await p.pdf({ path: path.join(here, 'Eversource-thesis-memo.pdf'), format: 'Letter', printBackground: true, preferCSSPageSize: true });
  await b.close();
})();
