// Loads the test companies from data/edgar-facts.txt into the same JSON shapes the SEC
// serves (companyfacts and submissions), so the engine runs on them unchanged.
//
// data/edgar-facts.txt holds, for ten companies, every fact the engine reads from each
// company's latest 10-K, copied from https://data.sec.gov/api/xbrl/companyfacts/ on
// 10 December 2026. SHA-256 of the file: b7eee712d667a6a4c0a231988d7c7e55afceb225e0137b0465bf3b770856ac5c
// (the same hash was computed on the SEC response in the browser, so the copy is exact).
'use strict';
const fs = require('fs');
const path = require('path');

function load() {
  const text = fs.readFileSync(path.join(__dirname, 'data', 'edgar-facts.txt'), 'utf8');
  const out = {};
  let cur = null;
  for (const line of text.split('\n')) {
    if (!line.trim()) continue;
    const p = line.split('|');
    if (line.startsWith('#')) {
      const [ticker, cik, name, sic, sicDescription, fye, accn, form, filed, reportDate, doc] = [p[0].slice(1), ...p.slice(1)];
      cur = {
        ticker, accn, form, filed,
        companyfacts: { cik: Number(cik), entityName: name, facts: { dei: {}, 'us-gaap': {} } },
        submissions: { cik: cik, name, sic, sicDescription, tickers: [ticker], fiscalYearEnd: fye,
          filings: { recent: { form: [form], accessionNumber: [accn], filingDate: [filed], reportDate: [reportDate], primaryDocument: [doc] } } }
      };
      out[ticker] = cur;
      continue;
    }
    const [tag, v, start, end, fy, fp] = p;
    addFact(cur.companyfacts, tag, { val: Number(v), start: start || undefined, end, fy: Number(fy), fp, form: cur.form, filed: cur.filed, accn: cur.accn });
  }
  const extra = fs.readFileSync(path.join(__dirname, 'data', 'edgar-facts-extra.txt'), 'utf8');
  for (const line of extra.split('\n')) {
    if (!line.trim() || line.startsWith('#')) continue;
    const [ticker, tag, v, start, end, accn, form, filed] = line.split('|');
    addFact(out[ticker].companyfacts, tag, { val: Number(v), start: start || undefined, end, form, filed, accn });
  }
  return out;
}

function addFact(cf, tag, fact) {
  const g = cf.facts['us-gaap'];
  if (!g[tag]) g[tag] = { units: { USD: [] } };
  if (fact.start === undefined) delete fact.start;
  g[tag].units.USD.push(fact);
}

module.exports = { load };
