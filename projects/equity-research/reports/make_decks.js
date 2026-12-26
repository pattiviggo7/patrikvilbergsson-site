// Build the three decks from reports/out/decks.json (written by deck_data.py) with native PowerPoint charts.
//   NODE_PATH=<dir with pptxgenjs>/node_modules node reports/make_decks.js
const path = require('path');
const fs = require('fs');
const pptxgen = require('pptxgenjs');

const HERE = __dirname;
const OUT = path.join(HERE, '..', 'docs');
const NAVY = '101B2B', GOLD = 'C5A46D', SLATE = '263B54', INK = '1C232C', MUTED = '5B6573', TINT = 'EEF1F4', WHITE = 'FFFFFF', GRID = 'D9DDE3';
const HEAD = 'Cambria', BODY = 'Calibri';
const decks = JSON.parse(fs.readFileSync(path.join(HERE, 'out', 'decks.json'), 'utf8'));

function layouts(pres) {
  pres.defineSlideMaster({ title: 'DARK', background: { color: NAVY }, objects: [] });
  pres.defineSlideMaster({
    title: 'CONTENT', background: { color: WHITE },
    objects: [{ text: { text: 'Patrik Vilbergsson · independent student research · not investment advice', options: { x: 0.6, y: 7.05, w: 8, h: 0.3, fontFace: BODY, fontSize: 9, color: MUTED } } }],
    slideNumber: { x: 12.3, y: 7.05, w: 0.5, h: 0.3, fontFace: BODY, fontSize: 9, color: MUTED },
  });
}

function title(s, t) {
  s.addText(t, { x: 0.6, y: 0.4, w: 12.1, h: 0.9, fontFace: HEAD, fontSize: 28, bold: true, color: NAVY, valign: 'top', isTextBox: true, margin: 0 });
}

function sideText(s, lines, x, w) {
  const arr = (Array.isArray(lines) ? lines : [lines]).map((t, i, a) => ({ text: t, options: { bullet: true, breakLine: i < a.length - 1 } }));
  s.addShape('roundRect', { x, y: 1.55, w, h: 5.2, fill: { color: TINT }, line: { color: TINT }, rectRadius: 0.08 });
  s.addText(arr, { x: x + 0.25, y: 1.8, w: w - 0.5, h: 4.7, fontFace: BODY, fontSize: 15, color: INK, valign: 'top', paraSpaceAfter: 10, isTextBox: true });
}

function chartOpts(sl, extra) {
  return Object.assign({
    x: 0.6, y: 1.55, w: 7.7, h: 5.2, chartColors: sl.series.length === 2 ? [NAVY, GOLD] : [GOLD, NAVY, '7A9CC6'],
    catAxisLabelColor: MUTED, valAxisLabelColor: MUTED, catAxisLabelFontFace: BODY, valAxisLabelFontFace: BODY,
    catAxisLabelFontSize: 12, valAxisLabelFontSize: 11, valGridLine: { color: GRID, size: 0.5 }, catGridLine: { style: 'none' },
    showLegend: sl.series.length > 1, legendPos: 'b', legendFontFace: BODY, legendFontSize: 12, legendColor: INK,
    dataLabelFontFace: BODY, dataLabelFontSize: 11, dataLabelColor: INK,
    showValAxisTitle: !!sl.unit, valAxisTitle: sl.unit || '', valAxisTitleColor: MUTED, valAxisTitleFontSize: 11, valAxisTitleFontFace: BODY,
  }, extra);
}

function series(sl) {
  return sl.series.map(([name, values]) => ({ name, labels: sl.cats, values }));
}

for (const deck of decks) {
  const pres = new pptxgen();
  pres.layout = 'LAYOUT_WIDE';
  pres.title = deck.title;
  pres.author = 'Patrik Vilbergsson';
  pres.theme = { headFontFace: HEAD, bodyFontFace: BODY };
  layouts(pres);
  for (const sl of deck.slides) {
    if (sl.type === 'title' || sl.type === 'close') {
      const s = pres.addSlide({ masterName: 'DARK' });
      if (sl.type === 'title') {
        s.addText(sl.eyebrow.toUpperCase(), { x: 0.8, y: 1.3, w: 11.5, h: 0.4, fontFace: BODY, fontSize: 13, color: GOLD, charSpacing: 2, isTextBox: true, margin: 0 });
        s.addText(sl.title, { x: 0.8, y: 1.9, w: 11.5, h: 2.4, fontFace: HEAD, fontSize: 40, bold: true, color: WHITE, valign: 'top', isTextBox: true, margin: 0 });
        s.addText(sl.sub, { x: 0.8, y: 4.6, w: 10.5, h: 1.2, fontFace: BODY, fontSize: 17, color: 'D9DDE3', valign: 'top', isTextBox: true, margin: 0 });
        s.addText('Patrik Vilbergsson · MFin, Hult International Business School', { x: 0.8, y: 6.5, w: 10, h: 0.4, fontFace: BODY, fontSize: 12, color: 'AEB6C2', isTextBox: true, margin: 0 });
      } else {
        s.addText(sl.title, { x: 0.8, y: 0.9, w: 11.5, h: 0.9, fontFace: HEAD, fontSize: 36, bold: true, color: WHITE, isTextBox: true, margin: 0 });
        sl.items.forEach((t, i) => {
          s.addShape('ellipse', { x: 0.8, y: 2.25 + i * 1.25, w: 0.55, h: 0.55, fill: { color: GOLD }, line: { color: GOLD } });
          s.addText(String(i + 1), { x: 0.8, y: 2.25 + i * 1.25, w: 0.55, h: 0.55, fontFace: HEAD, fontSize: 18, bold: true, color: NAVY, align: 'center', valign: 'middle', isTextBox: true, margin: 0 });
          s.addText(t, { x: 1.6, y: 2.2 + i * 1.25, w: 10.6, h: 0.7, fontFace: BODY, fontSize: 20, color: WHITE, valign: 'middle', isTextBox: true, margin: 0 });
        });
        s.addText(sl.foot, { x: 0.8, y: 6.4, w: 11.5, h: 0.4, fontFace: BODY, fontSize: 11, color: 'AEB6C2', isTextBox: true, margin: 0 });
      }
      continue;
    }
    const s = pres.addSlide({ masterName: 'CONTENT' });
    title(s, sl.title);
    if (sl.notes) s.addNotes(sl.notes);
    if (sl.type === 'stats') {
      sl.stats.forEach(([v, lab], i) => {
        const x = 0.6 + i * 4.1;
        s.addShape('roundRect', { x, y: 1.7, w: 3.8, h: 2.9, fill: { color: TINT }, line: { color: TINT }, rectRadius: 0.08 });
        s.addText(v, { x: x + 0.3, y: 2.0, w: 3.2, h: 1.4, fontFace: HEAD, fontSize: v.length > 10 ? 36 : 48, bold: true, color: NAVY, valign: 'middle', isTextBox: true, margin: 0 });
        s.addText(lab, { x: x + 0.3, y: 3.5, w: 3.2, h: 0.9, fontFace: BODY, fontSize: 15, color: MUTED, valign: 'top', isTextBox: true, margin: 0 });
      });
      s.addText(sl.text, { x: 0.6, y: 5.0, w: 12.1, h: 1.4, fontFace: BODY, fontSize: 17, color: INK, valign: 'top', isTextBox: true, margin: 0 });
    } else if (sl.type === 'table') {
      const rows = [sl.head.map((h, i) => ({ text: h, options: { bold: true, color: WHITE, fill: { color: NAVY }, align: i ? 'right' : 'left' } }))]
        .concat(sl.rows.map((r) => r.map((c, i) => ({ text: c, options: { align: i ? 'right' : 'left', color: INK } }))));
      const w = sl.head.length > 3 ? 8.4 : 7.6;
      s.addTable(rows, { x: 0.6, y: 1.6, w, colW: [w - (sl.head.length - 1) * (sl.head.length > 3 ? 1.6 : 1.9)].concat(Array(sl.head.length - 1).fill(sl.head.length > 3 ? 1.6 : 1.9)),
        fontFace: BODY, fontSize: 15, border: { type: 'solid', pt: 0.5, color: GRID }, rowH: 0.5, valign: 'middle' });
      sideText(s, [sl.text], 9.3, 3.4);
    } else if (sl.type === 'bullets') {
      sl.items.forEach((t, i) => {
        const y = 1.6 + i * 1.02;
        s.addShape('roundRect', { x: 0.6, y, w: 12.1, h: 0.85, fill: { color: TINT }, line: { color: TINT }, rectRadius: 0.06 });
        s.addShape('ellipse', { x: 0.85, y: y + 0.2, w: 0.45, h: 0.45, fill: { color: NAVY }, line: { color: NAVY } });
        s.addText(String(i + 1), { x: 0.85, y: y + 0.2, w: 0.45, h: 0.45, fontFace: HEAD, fontSize: 14, bold: true, color: WHITE, align: 'center', valign: 'middle', isTextBox: true, margin: 0 });
        s.addText(t, { x: 1.55, y, w: 10.9, h: 0.85, fontFace: BODY, fontSize: 17, color: INK, valign: 'middle', isTextBox: true, margin: 0 });
      });
    } else {
      const pct = !!sl.pct;
      const common = { showValue: true, dataLabelFormatCode: pct ? '0%' : '0.0', valAxisLabelFormatCode: pct ? '0%' : '0' };
      if (sl.type === 'line') {
        s.addChart(pres.charts.LINE, series(sl), chartOpts(sl, { lineSize: 2.5, lineDataSymbol: 'circle', lineDataSymbolSize: 6, showValue: false, valAxisLabelFormatCode: '0.00', valAxisMinVal: Math.floor(Math.min(...sl.series.flatMap((x) => x[1]))) }));
      } else if (sl.type === 'stack') {
        s.addChart(pres.charts.BAR, series(sl), chartOpts(sl, { barDir: 'col', barGrouping: 'stacked', showValue: true, dataLabelPosition: 'ctr', dataLabelFormatCode: '0.0', dataLabelColor: WHITE, chartColors: [NAVY, '8A8F98'] }));
      } else if (sl.type === 'bar') {
        s.addChart(pres.charts.BAR, series(sl), chartOpts(sl, { barDir: 'col', showValue: true, dataLabelPosition: 'outEnd', dataLabelFormatCode: '0', chartColors: [SLATE] }));
      } else if (sl.type === 'hbar') {
        s.addChart(pres.charts.BAR, series(sl), chartOpts(sl, { barDir: 'bar', showValue: true, dataLabelPosition: 'outEnd', dataLabelFormatCode: '$0', catAxisOrientation: 'maxMin', chartColors: [NAVY] }));
      } else if (sl.type === 'cbar') {
        s.addChart(pres.charts.BAR, series(sl), chartOpts(sl, Object.assign({ barDir: 'col', dataLabelPosition: 'outEnd', barGapWidthPct: 60 }, common)));
      }
      sideText(s, sl.text, 8.7, 4.0);
    }
  }
  pres.writeFile({ fileName: path.join(OUT, deck.file) }).then((f) => console.log('wrote', f));
}
