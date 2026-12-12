// Wide test: runs the deployed explainer on about 100 companies across every sector and
// flags anything that looks wrong (errors, missing core figures, implausible ratios,
// gaps in the five year history). It reads only the site's own /api/financials, so it
// costs no model calls.
//
//   node projects/explainer/sweep.js https://patrikvilbergsson.com > sweep.txt
//
// The same function runs in a browser console on the site (preview deployments are
// behind Vercel's login): paste the file and call sweep(location.origin).
'use strict';
const TICKERS = (
  'AAPL MSFT NVDA AMZN GOOGL META TSLA BRK-B AVGO ORCL CRM ADBE IBM CSCO INTC AMD QCOM TXN NOW INTU ' +
  'NFLX DIS CMCSA T VZ TMUS UBER ABNB BKNG HUBS DKNG TOST SNOW PLTR ' +
  'JPM BAC WFC C GS MS SCHW USB PNC TFC COF AXP BLK V MA ' +
  'MET PRU AIG CB PGR ALL TRV ' +
  'UNH CVS CI HUM ELV LLY PFE MRK ABBV BMY AMGN GILD TMO DHR ABT MDT ISRG ' +
  'XOM CVX COP OXY ' +
  'WMT COST HD LOW TGT MCD SBUX NKE KO PEP PG MO PM ' +
  'BA CAT DE GE HON LMT RTX UPS FDX UNP F GM ' +
  'NEE DUK SO D AEP EXC SRE ES ' +
  'O PLD AMT EQIX SPG PSA WELL VICI ' +
  'TSM SHOP'
).split(' ');

function flagsFor(r) {
  const m = {};
  for (const s of r.sections) for (const x of s.metrics) m[x.key] = x;
  const f = [];
  const v = k => (m[k] && m[k].status === 'ok' ? m[k].value : null);
  const core = r.company.sector === 'bank' ? ['revenue', 'netIncome', 'roe', 'efficiency', 'equityToAssets'] : ['revenue', 'netIncome', 'cfo', 'capex', 'fcf', 'operatingMargin', 'debt', 'liquid', 'equity'];
  const missing = core.filter(k => !m[k] || m[k].status === 'na');
  if (missing.length) f.push('n/a: ' + missing.join(','));
  const om = v('operatingMargin'), gm = v('grossMargin'), nm = v('netMargin'), g = v('revenueGrowth');
  if (om !== null && (om > 0.9 || om < -2)) f.push('operating margin ' + om.toFixed(3));
  if (gm !== null && (gm > 1 || gm < -1)) f.push('gross margin ' + gm.toFixed(3));
  if (om !== null && gm !== null && om > gm + 1e-9) f.push('operating margin above gross margin');
  if (nm !== null && Math.abs(nm) > 1.5) f.push('net margin ' + nm.toFixed(3));
  if (g !== null && (g > 2 || g < -0.7)) f.push('revenue growth ' + g.toFixed(3));
  if (v('debt') !== null && v('debt') < 0) f.push('negative debt');
  if (v('netDebtToEbitda') !== null && v('netDebtToEbitda') > 15) f.push('net debt/EBITDA ' + v('netDebtToEbitda').toFixed(1));
  if (v('currentRatio') !== null && v('currentRatio') > 15) f.push('current ratio ' + v('currentRatio').toFixed(1));
  if (v('capex') !== null && v('revenue') && v('capex') > v('revenue')) f.push('capex above revenue');
  const h = r.history;
  if (!h || !h.years) f.push('no history');
  else {
    const Y = h.years;
    if (Y.length < 5) f.push('history ' + Y.length + 'y');
    const last = Y[Y.length - 1];
    if (v('revenue') !== null && last.revenue !== v('revenue')) f.push('history revenue differs from report');
    for (let i = 1; i < Y.length; i++) {
      const a = Y[i - 1].revenue, b = Y[i].revenue;
      if (a && b && (b / a > 3 || b / a < 0.33)) f.push(`revenue jump ${Y[i - 1].label}>${Y[i].label} x${(b / a).toFixed(2)}`);
      if (a === null || b === null) f.push('history revenue gap');
    }
  }
  for (const w of r.warnings || []) f.push('warning: ' + w.slice(0, 60));
  return f;
}

async function sweep(base, tickers = TICKERS, concurrency = 3) {
  const out = [];
  let i = 0;
  async function worker() {
    while (i < tickers.length) {
      const t = tickers[i++];
      const started = Date.now();
      try {
        const res = await fetch(`${base}/api/financials?ticker=${encodeURIComponent(t)}`);
        const j = await res.json();
        const ms = Date.now() - started;
        if (!j.ok) { out.push(`${t}\tERROR ${res.status} ${j.code}: ${j.error}`); continue; }
        const fl = flagsFor(j);
        const yrs = j.history && j.history.years ? j.history.years.map(y => y.label).join(',') : '';
        out.push(`${t}\t${j.company.sector}\t${j.filing.periodEnd}\t${ms}ms\t${yrs}\t${fl.length ? fl.join(' | ') : 'ok'}`);
      } catch (e) { out.push(`${t}\tFETCH FAILED ${e.message}`); }
    }
  }
  await Promise.all(Array.from({ length: concurrency }, worker));
  return out.sort().join('\n');
}

if (typeof module !== 'undefined' && require.main === module) {
  sweep(process.argv[2] || 'http://localhost:8787').then(s => console.log(s));
}
if (typeof module !== 'undefined') module.exports = { sweep, flagsFor, TICKERS };
