// Recent press headlines for one company, found with Claude's web search tool.
// Kept apart from the number-checked read: these are links to other people's reporting,
// labelled as such on the page. Every link shown must be one that the search actually
// returned (so Claude cannot invent a story or a URL), dated within the window, and free of
// stock tips. If anything fails, the page simply hides the section.
'use strict';
const MODEL = process.env.NEWS_MODEL || process.env.EXPLAINER_MODEL || 'claude-opus-5-5';
// The basic search tool, on purpose: it hands back each result (URL, title, date) as its
// own block, which is what lets the code check every link. The newer dynamic filtering
// version runs searches inside code execution, so the results never reach us to check.
const SEARCH_TOOL = process.env.NEWS_SEARCH_TOOL || 'web_search_20250305';
const WINDOW_DAYS = 45;
const MAX_ITEMS = 5;

const SYSTEM = `You find the most important recent news about one US public company for a portfolio website's financial statement explainer. Visitors are recruiters and students, not traders.

Search the web, then pick three to five separate stories from the last 30 days (up to ${WINDOW_DAYS} days if the company had little news) that matter most for understanding the business: results, guidance, deals, products, leadership, legal or regulatory events, major contracts.

Rules, all strict:
1. Only use articles that your searches returned, with the exact URL from the search result. Prefer established news outlets (for example Reuters, AP, Bloomberg, CNBC, The Wall Street Journal, Financial Times, trade press for the industry) and the company's own newsroom; avoid aggregators, content farms and blogs. One link per story: if several articles cover the same event (for example quarterly results), list it once.
2. Skip stock tips and opinion: no "should you buy" pieces, price targets, analyst rating changes, share price move recaps or listicles.
3. Write each headline yourself in plain, neutral English, at most 14 words, without dashes as punctuation and without hype. Report what happened; never judge whether the stock is a good investment.
4. Give the publication date as YYYY-MM-DD, taken from the article or the search result. If you cannot tell the date, leave the story out.
5. Reply with only a JSON array, newest first, and nothing else:
[{"headline": "...", "url": "https://...", "source": "Publisher name", "date": "YYYY-MM-DD"}]
If you find nothing suitable, reply with [].`;

function anthropicClient(apiKey) {
  const mod = require('@anthropic-ai/sdk');
  const Anthropic = mod.default || mod;
  return new Anthropic({ apiKey, maxRetries: 1, timeout: 55000 });
}

// The same page can come back with or without "www.", a trailing slash or tracking tags.
function normUrl(u) {
  try {
    const x = new URL(String(u));
    if (!/^https?:$/.test(x.protocol)) return '';
    for (const k of [...x.searchParams.keys()]) if (/^(utm_|guccounter|ref$|src$)/i.test(k)) x.searchParams.delete(k);
    x.hash = '';
    return (x.hostname.replace(/^www\./, '') + x.pathname.replace(/\/+$/, '') + (x.search || '')).toLowerCase();
  } catch (e) { return ''; }
}

// Every URL the search tool returned, from result blocks and from citations on the text.
function searchedUrls(blocks) {
  const seen = new Set();
  const add = u => { const n = normUrl(u); if (n) seen.add(n); };
  const walk = v => {
    if (!v || typeof v !== 'object') return;
    if (Array.isArray(v)) return v.forEach(walk);
    if ((v.type === 'web_search_result' || v.type === 'web_search_result_location' || v.type === 'web_fetch_result') && v.url) add(v.url);
    for (const k of Object.keys(v)) if (v[k] && typeof v[k] === 'object') walk(v[k]);
  };
  walk(blocks);
  return seen;
}

function parseItems(text) {
  const s = String(text || '');
  const a = s.indexOf('['), b = s.lastIndexOf(']');
  if (a < 0 || b <= a) throw new Error('no JSON array in reply');
  const arr = JSON.parse(s.slice(a, b + 1));
  if (!Array.isArray(arr)) throw new Error('reply was not an array');
  return arr;
}

const TIP = /\b(price target|overweight|underweight|upgrade[sd]?|downgrade[sd]?|buy rating|sell rating|strong buy|stocks? to (buy|sell|watch)|should you (buy|sell)|is it a buy|top pick)\b/i;

function cleanHeadline(t) {
  return String(t || '')
    .replace(/\s*[—–]\s*/g, ': ')   // em and en dashes used as punctuation
    .replace(/\s+-\s+/g, ': ')               // spaced hyphen
    .replace(/\s+/g, ' ').trim()
    .replace(/[.\s]+$/, '');
}

const STOP = new Set('a an and the of for to in on at as by with its it is are was were from new than into over after its'.split(' '));
function wordSet(t) { return new Set(String(t).toLowerCase().replace(/[^a-z0-9 ]/g, ' ').split(/\s+/).filter(w => w.length > 2 && !STOP.has(w))); }
function overlap(a, b) { let n = 0; for (const w of a) if (b.has(w)) n++; return n / Math.max(1, Math.min(a.size, b.size)); }

function hostOf(u) { try { return new URL(u).hostname.replace(/^www\./, ''); } catch (e) { return ''; } }

// Keep only what the rules allow: searched links, dated in the window, no tips, no repeats.
function filterHeadlines(items, allowed, today) {
  const now = Date.parse((today || new Date().toISOString().slice(0, 10)) + 'T00:00:00Z');
  const out = [], urls = new Set(), problems = [];
  for (const it of items || []) {
    if (!it || typeof it !== 'object') continue;
    const url = String(it.url || '');
    const n = normUrl(url);
    const headline = cleanHeadline(it.headline);
    const date = String(it.date || '');
    const t = /^\d{4}-\d{2}-\d{2}$/.test(date) ? Date.parse(date + 'T00:00:00Z') : NaN;
    if (!n || !allowed.has(n)) { problems.push('not_searched'); continue; }
    if (urls.has(n)) continue;
    if (!headline || headline.length > 160) { problems.push('bad_headline'); continue; }
    if (TIP.test(headline)) { problems.push('stock_tip'); continue; }
    if (!isFinite(t) || t > now + 86400e3 || now - t > WINDOW_DAYS * 86400e3) { problems.push('bad_date'); continue; }
    const words = wordSet(headline);
    if (out.some(o => Math.abs(Date.parse(o.date) - t) <= 2 * 86400e3 && overlap(o.words, words) >= 0.5)) { problems.push('same_story'); continue; }
    urls.add(n);
    const source = String(it.source || '').replace(/\s+/g, ' ').trim().slice(0, 60) || hostOf(url);
    out.push({ headline, url, source, date, words });
  }
  out.sort((a, b) => (a.date < b.date ? 1 : a.date > b.date ? -1 : 0));
  return { items: out.slice(0, MAX_ITEMS).map(({ words, ...o }) => o), problems };
}

async function claudeHeadlines(company, apiKey, today) {
  const client = anthropicClient(apiKey);
  const day = today || new Date().toISOString().slice(0, 10);
  const messages = [{ role: 'user', content: `Company: ${company.name} (ticker ${company.ticker}). Today is ${day}.` }];
  const params = {
    model: MODEL,
    max_tokens: 6000,
    system: SYSTEM,
    output_config: { effort: 'low' },
    tools: [{ type: SEARCH_TOOL, name: 'web_search', max_uses: 4 }]
  };
  const all = [];
  let resp, container;
  // A long search turn can pause; send it back unchanged to let the server continue.
  for (let i = 0; i < 3; i++) {
    resp = await client.messages.create({ ...params, messages, ...(container ? { container } : {}) });
    all.push(...resp.content);
    if (resp.container && resp.container.id) container = resp.container.id;
    if (resp.stop_reason !== 'pause_turn') break;
    messages.push({ role: 'assistant', content: resp.content });
  }
  if (resp.stop_reason === 'pause_turn') throw new Error('search did not finish');
  if (resp.stop_reason === 'refusal') throw new Error('model declined');
  const text = resp.content.filter(b => b.type === 'text').map(b => b.text).join('');
  const allowed = searchedUrls(all);
  const { items, problems } = filterHeadlines(parseItems(text), allowed, day);
  return { items, problems, debug: { reply: text.slice(-1500), searchedUrls: allowed.size, stop: resp.stop_reason, blocks: all.map(b => b.type).join(',') }, model: resp.model, searches: resp.usage && resp.usage.server_tool_use ? resp.usage.server_tool_use.web_search_requests : null };
}

module.exports = { claudeHeadlines, filterHeadlines, searchedUrls, parseItems, normUrl, cleanHeadline, SYSTEM, MODEL };
