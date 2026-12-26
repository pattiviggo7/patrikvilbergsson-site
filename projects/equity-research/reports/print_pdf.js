// Print a report HTML to PDF with the pre installed Playwright Chromium, with page numbers in the footer.
//   node print_pdf.js in.html out.pdf
const { chromium } = require('playwright');
(async () => {
  const [inp, out] = process.argv.slice(2);
  const b = await chromium.launch();
  const p = await b.newPage();
  await p.goto('file://' + require('path').resolve(inp));
  await p.waitForTimeout(400);
  await p.pdf({ path: out, format: 'Letter', printBackground: true, displayHeaderFooter: true,
    headerTemplate: '<span></span>',
    footerTemplate: '<div style="font:7px Arial;color:#777;width:100%;padding:0 0.7in;display:flex;justify-content:space-between"><span class="title"></span><span>Patrik Vilbergsson, independent student research. Not investment advice.</span><span><span class="pageNumber"></span> / <span class="totalPages"></span></span></div>',
    margin: { top: '0.62in', bottom: '0.7in', left: '0.7in', right: '0.7in' } });
  await b.close();
})();
