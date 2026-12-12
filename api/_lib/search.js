// Company search for the explainer's search box: matches a typed name or ticker against
// the SEC's ticker list. Pure function, so it is tested without network access.
'use strict';

const SUFFIX = /\b(incorporated|inc|corporation|corp|company|co|ltd|limited|plc|holdings?|group|the|n\.?v|s\.?a|lp|llc|class [a-c]|cl [a-c]|new|de)\b/g;
function norm(s) {
  return String(s || '').toLowerCase().replace(/&/g, ' and ').replace(/[.,'’()/]/g, ' ').replace(SUFFIX, ' ').replace(/\s+/g, ' ').trim();
}

// list: [{ t, n, cik }] in the SEC's order (largest companies first). Returns at most
// `limit` companies, one per company (the first listed share class wins), best match first:
// exact ticker, then name starting with the query, ticker starting with it, a word of the
// name starting with it, and the name containing it. Ties keep the SEC's order.
function searchCompanies(list, q, limit) {
  limit = limit || 8;
  const raw = String(q || '').trim();
  if (!raw) return [];
  const qt = raw.toUpperCase().replace(/\./g, '-');
  const qn = norm(raw);
  const hits = [];
  const seen = new Set();
  for (let i = 0; i < list.length; i++) {
    const c = list[i];
    let score = null;
    const name = norm(c.n);
    if (c.t === qt) score = 0;
    else if (qn && name.startsWith(qn)) score = 1;
    else if (c.t.startsWith(qt)) score = 2;
    else if (qn && (' ' + name).includes(' ' + qn)) score = 3;
    else if (qn.length >= 3 && name.replace(/ /g, '').includes(qn.replace(/ /g, ''))) score = 4;
    if (score === null) continue;
    hits.push({ score, i, c });
  }
  hits.sort((a, b) => a.score - b.score || a.i - b.i);
  const out = [];
  for (const h of hits) {
    if (seen.has(h.c.cik)) continue;
    seen.add(h.c.cik);
    out.push({ t: h.c.t, n: h.c.n });
    if (out.length >= limit) break;
  }
  return out;
}

module.exports = { searchCompanies, norm };
