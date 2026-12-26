// What the chat assistant knows: the site's own pages, read from the deployed HTML files when
// the function starts. Nothing is copied by hand, so the assistant can never lag behind a page.
// Pages marked noindex (hidden projects, the 404 page) are left out.
//
// load() returns { pages, sections, core }. Each section is the text under one heading with the
// nearest link target, and search() ranks sections for a question (BM25, no outside service).
'use strict';
const fs = require('fs');
const path = require('path');

const MAX_SECTION = 1800;   // characters; longer sections are split at a line break
const CORE = ['about', 'recruiter', 'projects', 'tools'];   // always given to the model in full

const ENTITIES = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: ' ', middot: '·', minus: '−', times: '×', rarr: '→', ndash: '–', mdash: '—', hellip: '…', rsquo: '’', lsquo: '‘', ldquo: '“', rdquo: '”', eacute: 'é', iacute: 'í' };
function decode(s) {
  return s.replace(/&(#x?[0-9a-f]+|\w+);/gi, (m, e) => {
    if (e[0] === '#') return String.fromCodePoint(/^#x/i.test(e) ? parseInt(e.slice(2), 16) : Number(e.slice(1)));
    return Object.prototype.hasOwnProperty.call(ENTITIES, e) ? ENTITIES[e] : m;
  }).replace(/[\u00a0\u202f]/g, ' ').replace(/\u2011/g, '-');
}

const VOID = new Set(['br', 'hr', 'img', 'input', 'link', 'meta', 'source', 'wbr', 'col']);
const BLOCK = new Set(['p', 'div', 'li', 'tr', 'dl', 'ul', 'ol', 'table', 'section', 'figure', 'figcaption', 'details', 'aside', 'article', 'form', 'label', 'pre', 'blockquote', 'br', 'dt']);
const SKIP = new Set(['script', 'style', 'svg', 'button', 'select', 'noscript', 'iframe']);

// Reads one page's <main> into sections. A small tokenizer is enough because the site's HTML is
// hand written, well formed and checked in CI (projects/chat/chat.test.js reads every page).
function parsePage(slug, html) {
  const title = decode((html.match(/<title>([\s\S]*?)<\/title>/i) || [, slug])[1]).replace(/\s*\|\s*Patrik Vilbergsson\s*$/, '').trim();
  const description = decode((html.match(/<meta name="description" content="([^"]*)"/i) || [, ''])[1]);
  const main = (html.match(/<main[\s\S]*<\/main>/i) || [''])[0].replace(/<!--[\s\S]*?-->/g, '');
  const sections = [];
  let cur = { heading: title, anchor: '', text: '' };
  const ids = [];      // open elements: { tag, id }
  let heading = null;  // the heading being read
  let skip = 0, skipTag = '';
  let closed = false;  // the previous token was a closing tag, so inline neighbours need a space
  const push = () => { if (cur.text.trim()) sections.push(cur); };
  const re = /<(\/?)([a-z][a-z0-9]*)((?:"[^"]*"|'[^']*'|[^'">])*)>|([^<]+)/gi;
  let m;
  while ((m = re.exec(main))) {
    if (m[4] !== undefined) {
      if (skip) continue;
      closed = false;
      const t = decode(m[4]).replace(/\s+/g, ' ');
      if (heading) heading.text += t; else cur.text += t;
      continue;
    }
    const close = m[1] === '/', tag = m[2].toLowerCase(), attrs = m[3];
    if (skip) {
      if (tag === skipTag) skip += close ? -1 : (/\/\s*$/.test(attrs) ? 0 : 1);
      continue;
    }
    if (!close && SKIP.has(tag)) {
      // Charts carry their data in words, for screen readers: keep that text.
      if (tag === 'svg') {
        const end = main.indexOf('</svg>', re.lastIndex);
        const desc = (main.slice(re.lastIndex, end).match(/<desc[^>]*>([\s\S]*?)<\/desc>/i) || [])[1] || (attrs.match(/aria-label="([^"]*)"/) || [])[1];
        if (desc && !heading) cur.text += `\nChart: ${decode(desc).replace(/\s+/g, ' ').trim()}\n`;
      }
      if (!/\/\s*$/.test(attrs)) { skip = 1; skipTag = tag; }
      continue;
    }
    const isHeading = /^(h[1-3]|summary)$/.test(tag);
    if (close) {
      closed = true;
      if (isHeading && heading) {
        const anchor = heading.id || ([...ids].reverse().find(x => x.id && x.id !== 'main') || {}).id || '';
        // A few words above a heading (its eyebrow) belong with it, not in a section of their own.
        // The same goes for a date or label that opens a list item or card, as on the About timeline.
        const from = cur.text.trim().length < 60 ? 0 : (cur.item || cur.text.length);
        const lead = cur.text.slice(from).trim().length < 60 ? cur.text.slice(from) : '';
        if (lead) cur.text = cur.text.slice(0, from);
        push();
        cur = { heading: heading.text.replace(/\s+/g, ' ').trim() || title, anchor, text: lead + '\n' };
        heading = null;
      } else if (tag === 'td' || tag === 'th') cur.text += ' | ';
      else if (tag === 'dt') cur.text += ': ';
      else if (tag === 'dd' || BLOCK.has(tag)) cur.text += '\n';
      for (let i = ids.length - 1; i >= 0; i--) if (ids[i].tag === tag) { ids.length = i; break; }
      continue;
    }
    const id = (attrs.match(/\sid="([^"]+)"/) || [])[1] || '';
    if (closed) { if (heading) heading.text += ' '; else cur.text += ' '; closed = false; }
    if (tag === 'section') { push(); cur = { heading: title, anchor: id, text: '' }; }
    if (tag === 'li' || tag === 'article') cur.item = cur.text.length;
    if (isHeading) heading = { text: '', id };
    else if (BLOCK.has(tag)) { if (heading) heading.text += ' '; else cur.text += '\n'; }
    if (!VOID.has(tag)) ids.push({ tag, id });
  }
  push();
  const tidy = s => s.split('\n').map(l => l.replace(/\s+/g, ' ').replace(/( \|)+\s*$/, '').trim()).filter(Boolean).join('\n');
  const out = [];
  for (const s of sections) {
    let rest = tidy(s.text);
    while (rest) {
      let cut = rest.length;
      if (cut > MAX_SECTION) { cut = rest.lastIndexOf('\n', MAX_SECTION); if (cut < 400) cut = rest.lastIndexOf(' ', MAX_SECTION); if (cut < 400) cut = MAX_SECTION; }
      out.push({ id: s.anchor ? `${slug}#${s.anchor}` : slug, page: slug, pageTitle: title, heading: s.heading, text: rest.slice(0, cut).trim() });
      rest = rest.slice(cut).trim();
    }
  }
  return { slug, title, description, sections: out };
}

const url = id => (id === 'index' ? '/' : '/' + id.replace(/^index#/, '#'));

function siteRoot() {
  for (const dir of [process.cwd(), path.join(__dirname, '..', '..')]) if (fs.existsSync(path.join(dir, 'about.html'))) return dir;
  throw new Error('chat: the site pages were not bundled with the function');
}

let cache = null;
function load(dir) {
  if (cache && !dir) return cache;
  const root = dir || siteRoot();
  const pages = fs.readdirSync(root).filter(f => f.endsWith('.html')).sort()
    .map(f => ({ slug: f.slice(0, -5), html: fs.readFileSync(path.join(root, f), 'utf8') }))
    .filter(p => !/<meta name="robots"[^>]*noindex/i.test(p.html))
    .map(p => parsePage(p.slug, p.html));
  const sections = [].concat(...pages.map(p => p.sections));
  const kb = { pages, sections, bySlug: new Map(pages.map(p => [p.slug, p])), ids: new Set([...pages.map(p => p.slug), ...sections.map(s => s.id)]), index: buildIndex(sections) };
  kb.core = coreText(kb);
  kb.inCore = new Set(CORE);
  if (!dir) cache = kb;
  return kb;
}

// ---------------------------------------------------------------------------------
// Search
// ---------------------------------------------------------------------------------
const STOP = new Set('a an and are as at be been but by can could did do does for from give had has have he her him his how i if in into is it its me my of on or our patrik patriks vilbergsson she so some tell than that the their them there these they this to up us was we were what when where which who why will with would you your about any show please site website know use used using write need want find think get make'.split(' '));
// Words a recruiter uses, mapped to the words the pages use.
const SYNONYMS = {
  job: ['analyst', 'role', 'experience'], work: ['experience', 'project'], hire: ['analyst', 'role', 'contact'], hiring: ['analyst', 'role', 'contact'],
  school: ['university', 'hult'], college: ['university', 'evansville'], degree: ['master', 'university', 'finance'], study: ['master', 'hult'], education: ['hult', 'university'],
  email: ['contact'], reach: ['contact', 'email'], phone: ['contact', 'email'], resume: ['cv'], cv: ['cv'], linkedin: ['contact'],
  swim: ['swimming', 'swim'], sport: ['swimming', 'swim'], athlete: ['swimming'], grade: ['gpa'], accuracy: ['checks', 'recomputed'], verify: ['checks', 'recomputed'], verified: ['checks', 'recomputed'], tested: ['checks', 'recomputed'], correct: ['checks', 'recomputed'],
  nextera: ['nextera', 'nee'], duke: ['duke', 'duk'], ai: ['claude', 'ai'], weakness: ['limits', 'next'], limitation: ['limits', 'next'], valuation: ['valuation', 'value'], worth: ['value', 'valuation'],
  internship: ['intern', 'experience'], language: ['languages', 'fluent'], goal: ['career', 'goals']
};
// Parts of page names that are ordinary words, so they do not point at one page.
const GENERIC = new Set('about client plan portfolio projects tools process index home research equity recruiter vs compound interest break even'.split(' '));
function stem(w) { return w.length > 4 ? w.replace(/(ies)$/, 'y').replace(/(ing|ed|es|s)$/, '') : w.replace(/s$/, ''); }
function words(text) {
  return String(text).toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/['’]s\b/g, '').replace(/&/g, ' ').match(/[a-z]+|\d+(?:\.\d+)?/g) || [];
}
const terms = text => words(text).filter(w => !STOP.has(w)).map(stem);

function buildIndex(sections) {
  const df = new Map();
  const docs = sections.map(s => {
    const tf = new Map();
    const add = (list, n) => list.forEach(t => tf.set(t, (tf.get(t) || 0) + n));
    add(terms(s.text), 1); add(terms(s.heading), 3); add(terms(s.pageTitle), 3); add(terms(s.page.replace(/-/g, ' ')), 2);
    for (const t of tf.keys()) df.set(t, (df.get(t) || 0) + 1);
    return { tf, len: [...tf.values()].reduce((a, b) => a + b, 0) };
  });
  return { df, docs, avg: docs.reduce((a, d) => a + d.len, 0) / docs.length };
}

// opts: { page: slug the visitor is on, previous: the question before this one, limit }
function search(kb, question, opts) {
  const o = Object.assign({ limit: 5 }, opts || {});
  const weights = new Map();
  const add = (text, w) => words(text).filter(x => !STOP.has(x)).forEach(raw => {
    const t = stem(raw);
    weights.set(t, Math.max(weights.get(t) || 0, w));
    (SYNONYMS[raw] || SYNONYMS[t] || []).forEach(x => { const s = stem(x); weights.set(s, Math.max(weights.get(s) || 0, w * 0.6)); });
  });
  add(question, 1);
  const own = weights.size;
  if (o.previous) add(o.previous, own < 3 ? 0.7 : 0.25);
  const { df, docs, avg } = kb.index, N = docs.length;
  // Naming a company or a tool points at its page ("eversource", "whoop", "dcf").
  const asked = new Set(words(question));
  const named = new Set(kb.pages.filter(p => p.slug.split('-').some(w => asked.has(w) && !GENERIC.has(w))).map(p => p.slug));
  const ownTerms = [...new Set(terms(question))];
  const pointsHere = o.page && kb.bySlug.has(o.page) && /\b(this|here|the page|it|its)\b/i.test(question);
  return kb.sections.map((s, i) => {
    const d = docs[i];
    let score = 0;
    for (const [t, w] of weights) {
      const f = d.tf.get(t);
      if (!f) continue;
      const idf = Math.log(1 + (N - df.get(t) + 0.5) / (df.get(t) + 0.5));
      score += w * idf * (f * 2.2) / (f + 1.2 * (0.25 + 0.75 * d.len / avg));
    }
    if (o.page && s.page === o.page) score = pointsHere ? score * 1.6 + 2 : score * 1.15;
    if (named.has(s.page)) score *= 1.5;
    if (s.page === 'index') score *= 0.6;   // the home page repeats the project pages in short
    // coverage: the share of the question's own words found here (synonyms do not count).
    const coverage = ownTerms.length ? ownTerms.filter(t => d.tf.has(t)).length / ownTerms.length : 0;
    return { section: s, score, coverage };
  }).filter(x => x.score > 0).sort((a, b) => b.score - a.score).slice(0, o.limit);
}

// ---------------------------------------------------------------------------------
// Text for the model
// ---------------------------------------------------------------------------------
const sectionText = s => `[${s.id}] ${s.pageTitle}: ${s.heading}\n${s.text}`;
const pageText = p => p.sections.map(sectionText).join('\n\n');

function coreText(kb) {
  const map = kb.pages.map(p => `${p.slug}: ${p.title}. ${p.description}`).join('\n');
  const full = CORE.filter(s => kb.bySlug.has(s)).map(s => pageText(kb.bySlug.get(s))).join('\n\n');
  return `PAGES (id: title, description)\n${map}\n\nABOUT, RECRUITER VIEW, PROJECTS AND TOOLS PAGES IN FULL\n${full}`;
}

module.exports = { load, search, parsePage, pageText, sectionText, url, terms, words };
