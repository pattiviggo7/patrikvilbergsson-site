// Recent company announcements: the 8-K reports a company files with the SEC when something
// material happens (results, deals, leadership changes, new debt). Read from the same SEC
// submissions list as the annual report, so it needs no extra request and no key.
'use strict';

const ITEMS = {
  '1.01': 'Signed a major agreement',
  '1.02': 'Ended a major agreement',
  '1.03': 'Bankruptcy or receivership',
  '1.05': 'Cybersecurity incident',
  '2.01': 'Completed an acquisition or sale of assets',
  '2.02': 'Reported quarterly or annual results',
  '2.03': 'Took on new debt',
  '2.04': 'Debt repayment brought forward',
  '2.05': 'Restructuring or exit costs',
  '2.06': 'Wrote down the value of assets',
  '3.01': 'Stock exchange listing notice',
  '3.02': 'Sold shares outside a public offering',
  '3.03': 'Changed shareholder rights',
  '4.01': 'Changed auditor',
  '4.02': 'Earlier financial statements can no longer be relied on',
  '5.01': 'Change in control of the company',
  '5.02': 'Director or executive change',
  '5.03': 'Changed its bylaws or fiscal year',
  '5.07': 'Shareholder vote results',
  '7.01': 'Investor announcement or presentation',
  '8.01': 'Other company announcement'
};
// Items a careful reader should notice first.
const SERIOUS = new Set(['1.03', '1.05', '2.06', '4.02', '3.01']);

function filingUrl(cik, accn, doc) {
  return `https://www.sec.gov/Archives/edgar/data/${Number(cik)}/${String(accn).replace(/-/g, '')}/${doc}`;
}

// submissions: trimmed SEC submissions JSON. Returns up to `limit` 8-K reports from the last
// `days` days, newest first: { date, labels: [...], serious, url, amended }.
function recentEvents(submissions, opts) {
  const o = Object.assign({ limit: 6, days: 365, today: new Date().toISOString().slice(0, 10) }, opts || {});
  const r = (submissions && submissions.filings && submissions.filings.recent) || {};
  const cutoff = new Date(Date.parse(o.today + 'T00:00:00Z') - o.days * 864e5).toISOString().slice(0, 10);
  const out = [];
  (r.form || []).forEach((form, i) => {
    if (form !== '8-K' && form !== '8-K/A') return;
    const date = r.filingDate[i];
    if (!date || date < cutoff) return;
    const codes = String((r.items || [])[i] || '').split(',').map(x => x.trim()).filter(c => ITEMS[c]);
    if (!codes.length) return; // exhibits only, or an item we do not describe
    out.push({
      date,
      labels: codes.map(c => ITEMS[c]),
      serious: codes.some(c => SERIOUS.has(c)),
      amended: form === '8-K/A',
      url: filingUrl(submissions.cik, r.accessionNumber[i], r.primaryDocument[i])
    });
  });
  out.sort((a, b) => (a.date < b.date ? 1 : a.date > b.date ? -1 : 0));
  return out.slice(0, o.limit);
}

module.exports = { recentEvents, ITEMS };
