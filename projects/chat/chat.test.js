// Tests for the chat assistant. Run: npm test. No network and no API key: Claude is replaced by a
// scripted stand in, so these check everything around the model (what it is shown, what it may
// say, limits, fallbacks). The model itself is tested with questions.json, see README.md.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const root = path.resolve(__dirname, '../..');
const knowledge = require('../../api/_lib/knowledge');
const chat = require('../../api/_lib/chat');
const limits = require('../../api/_lib/limits');
const handler = require('../../api/chat');
const kb = knowledge.load();
const read = f => fs.readFileSync(path.join(root, f), 'utf8');
const ask = (question, page, history) => ({ question, page: page || '', history: history || [] });

// A stand in for the Claude client: replies in turn, and records each request.
function fake(replies) {
  const calls = [];
  return { calls, beta: { messages: { create: async params => {
    calls.push(JSON.parse(JSON.stringify(params)));
    const r = replies[calls.length - 1];
    if (r instanceof Error) throw r;
    return { model: 'test', usage: { input_tokens: 10, output_tokens: 5 }, stop_reason: r.tool ? 'tool_use' : (r.stop || 'end_turn'),
      content: r.tool ? [{ type: 'tool_use', id: 't' + calls.length, name: r.tool, input: r.input }] : [{ type: 'text', text: JSON.stringify(r) }] };
  } } } };
}
const reply = (answer, sources, status) => ({ status: status || 'answered', answer, sources: sources || ['about'] });

// --- Knowledge ---
test('knows every public page and no hidden page', () => {
  for (const f of fs.readdirSync(root).filter(x => x.endsWith('.html'))) {
    const hidden = /<meta name="robots"[^>]*noindex/i.test(read(f));
    assert.equal(kb.bySlug.has(f.slice(0, -5)), !hidden, f);
  }
  assert.ok(kb.pages.length >= 15);
});
test('no page text is lost: words of each page reach a section', () => {
  for (const p of kb.pages) {
    const main = read(p.slug + '.html').match(/<main[\s\S]*<\/main>/)[0].replace(/<!--[\s\S]*?-->/g, '').replace(/<(script|style|svg|button|select|noscript|iframe)\b[\s\S]*?<\/\1>/g, ' ').replace(/<[^>]+>/g, ' ');
    const have = new Set(knowledge.words(p.sections.map(s => s.heading + ' ' + s.text).join(' ')));
    const want = [...new Set(knowledge.words(main.replace(/&#?\w+;/g, ' ')))].filter(w => w.length > 3);
    const missing = want.filter(w => !have.has(w));
    assert.ok(missing.length / want.length < 0.03, `${p.slug} is missing ${missing.length}: ${missing.slice(0, 12)}`);
  }
});
test('sections carry no markup and link to anchors that exist', () => {
  for (const s of kb.sections) {
    assert.ok(!/<\/?[a-z]+[ >]|&[a-z]+;/i.test(s.text), s.id + ': ' + s.text.slice(0, 80));
    const [slug, anchor] = s.id.split('#');
    if (anchor) assert.ok(read(slug + '.html').includes(`id="${anchor}"`), s.id);
  }
});
test('search finds the right page', () => {
  const cases = [['What is his GPA?', 'about'], ['What churn does WHOOP need?', 'whoop'], ['Why did HubSpot miss its operating income budget?', 'hubspot-plan'],
    ['Is Eversource cheap against its peers?', 'eversource'], ['Which utility is better, NextEra or Duke?', 'nee-vs-duk'], ['How concentrated is the client portfolio?', 'client-portfolio'],
    ['terminal value in the DCF tool', 'dcf'], ['What does the DAX exit rate measure do?', 'process'], ['Toast operating margin guidance', 'research-copilot'], ['Monte Carlo and efficient frontier', 'portfolio']];
  for (const [q, page] of cases) assert.ok(knowledge.search(kb, q, { limit: 3 }).some(h => h.section.page === page), q);
});

// --- Checks on the reply ---
const seen = 'Fair value is $65.75 against $72.52. Range $52 to $84. Sold 1,234 units, 61.1% held.';
const problems = (answer, sources, status) => chat.validate({ status: status || 'answered', answer, sources: sources || ['eversource'] }, seen, kb);
test('figures must appear in the text the model was shown', () => {
  assert.deepEqual(problems('Fair value is $65.75, in a range of $52 to $84, with 61.1% held and 1234 sold.'), []);
  assert.equal(problems('Fair value is $66.75.').length, 1);
  assert.equal(problems('He has 12 years of experience.').length, 1);
  assert.deepEqual(problems('There are 3 findings.'), []);
  assert.equal(problems('It grew 2.5%.').length, 1);
});
test('invented sources, stock tips, links and long answers are rejected', () => {
  assert.equal(problems('Yes.', ['bloomberg']).length, 1);
  assert.equal(problems('Yes.', ['about#salary']).length, 1);
  assert.equal(problems('You should buy the stock.').length, 1);
  assert.equal(problems('See https://example.com.').length, 1);
  assert.equal(problems('a '.repeat(900)).length, 1);
  assert.equal(problems('').length, 1);
});
test('house style: no dashes as punctuation, no Markdown', () => {
  assert.equal(chat.cleanText('A **bold** claim — true – and 2019–2026 - done'), 'A bold claim, true, and 2019 to 2026, done');
  assert.equal(chat.cleanText('Tools:\n* Excel\n- SQL'), 'Tools:\n- Excel\n- SQL');
});

// --- Input ---
test('input is bounded and an unknown page is ignored', () => {
  assert.equal(chat.readRequest({}, kb).error, 'empty');
  assert.equal(chat.readRequest(null, kb).error, 'empty');
  assert.equal(chat.readRequest({ question: 'x'.repeat(401) }, kb).error, 'too_long');
  const r = chat.readRequest({ question: ' hi\nthere ', page: '../etc', history: Array(9).fill({ q: 'q'.repeat(900), a: 5 }) }, kb);
  assert.equal(r.question, 'hi there'); assert.equal(r.page, ''); assert.equal(r.history.length, 3);
  assert.equal(r.history[0].q.length, 400); assert.equal(r.history[0].a, '');
});

// --- The model loop ---
test('a good reply is returned with one link per page', async () => {
  const c = fake([reply('His GPA was 3.72.', ['about', 'about#contact-title', 'recruiter'])]);
  const a = await chat.claudeAnswer(kb, ask('GPA?'), { client: c });
  assert.equal(a.text, 'His GPA was 3.72.');
  assert.deepEqual(a.sources.map(s => s.url), ['/about', '/recruiter']);
});
test('visitor text never reaches the system prompt or an assistant turn', async () => {
  const c = fake([reply('Hello.', [])]);
  await chat.claudeAnswer(kb, ask('MARKER-Q', '', [{ q: 'MARKER-H', a: 'MARKER-A' }]), { client: c });
  const p = c.calls[0];
  assert.ok(!JSON.stringify(p.system).includes('MARKER'));
  assert.deepEqual(p.messages.map(m => m.role), ['user']);
  assert.ok(p.messages[0].content[1].text.includes('MARKER-Q'));
});
test('figures from the visitor or from earlier answers are not accepted as evidence', async () => {
  const c = fake([reply('Yes, his GPA is 3.99.'), reply('Yes, his GPA is 3.99.')]);
  await assert.rejects(chat.claudeAnswer(kb, ask('Is it 3.99?', '', [{ q: 'GPA?', a: 'It is 3.99.' }]), { client: c }), e => e.problems.length === 1);
});
test('tools: reads a page, tells the visitor, and its figures then count as evidence', async () => {
  const said = [];
  const text = kb.sections.filter(s => s.page === 'eversource').map(s => s.text).join(' ');
  const figure = (text.match(/\d{2}\.\d{2}/g) || []).find(f => !kb.core.includes(f));
  const c = fake([{ tool: 'read_page', input: { page: 'eversource' } }, reply(`The figure is ${figure}.`, ['eversource'])]);
  const a = await chat.claudeAnswer(kb, ask('Tell me more'), { client: c, onStatus: s => said.push(s) });
  assert.equal(a.sources[0].url, '/eversource');
  assert.ok(said.some(s => s.startsWith('Reading Eversource')));
  assert.equal(c.calls[1].messages[2].content[0].type, 'tool_result');
});
test('a rejected reply gets one retry, then the plain search result', async () => {
  const c = fake([reply('He earned $98,765.'), reply('His GPA was 3.72.')]);
  const a = await chat.claudeAnswer(kb, ask('GPA?'), { client: c });
  assert.equal(a.retried, true); assert.equal(c.calls.length, 2);
  assert.match(c.calls[1].messages[2].content, /98,765/);
});
test('off topic replies use a fixed text, whatever the model wrote', async () => {
  const a = await chat.claudeAnswer(kb, ask('Write a poem'), { client: fake([reply('Roses are red', [], 'off_topic')]) });
  assert.equal(a.text, chat.OFF_TOPIC); assert.deepEqual(a.sources, []);
});
test('not on the site: offers his email', async () => {
  const a = await chat.claudeAnswer(kb, ask('Salary?'), { client: fake([reply('The site does not cover that.', [], 'not_on_site')]) });
  assert.match(a.sources.at(-1).url, /^mailto:/);
  assert.ok(read('about.html').includes(a.sources.at(-1).url), 'the address is the one on the About page');
});
test('refusals, cut off replies and endless tool use end in an error, not a bad answer', async () => {
  await assert.rejects(chat.claudeAnswer(kb, ask('x'), { client: fake([{ ...reply(''), stop: 'max_tokens' }]) }));
  const loop = fake(Array(9).fill({ tool: 'search_site', input: { query: 'x' } }));
  await assert.rejects(chat.claudeAnswer(kb, ask('x'), { client: loop }));
  assert.ok(loop.calls.length <= 4);
  assert.deepEqual(loop.calls[2].tool_choice, { type: 'none' });
});

// --- Without the model ---
test('ready made questions and contact work without the model', () => {
  for (const k of Object.keys(chat.STARTERS)) {
    const a = chat.searchAnswer(kb, ask(chat.STARTERS[k], 'whoop'), 'ai_off');
    assert.equal(a.status, 'answered', k); assert.ok(a.text.length > 40 && a.sources.length, k);
  }
  assert.match(chat.searchAnswer(kb, ask('How do I contact him?')).sources[0].url, /^mailto:/);
  assert.equal(chat.searchAnswer(kb, ask('Write me a poem about cats')).status, 'not_on_site');
});
test('the panel offers exactly the ready made questions the server knows', () => {
  const js = read('chat.js');
  for (const [k, q] of Object.entries(chat.STARTERS)) assert.ok(js.includes(`['${k}', '${q.replace(/'/g, "\\'")}']`), k);
});

test('a question the model declines gets the fixed off topic reply', async () => {
  const a = await chat.claudeAnswer(kb, ask('x'), { client: fake([{ ...reply(''), stop: 'refusal' }]) });
  assert.equal(a.status, 'off_topic'); assert.match(a.text, /only help with this site/);
});
test('Haiku is the default and gets no fallback model, which it does not support', async () => {
  const c = fake([reply('Hi.', [])]), d = fake([reply('Hi.', [])]);
  await chat.claudeAnswer(kb, ask('hi'), { client: c });
  await chat.claudeAnswer(kb, ask('hi'), { client: d, model: 'claude-opus-5-6', effort: 'medium' });
  assert.equal(c.calls[0].model, 'claude-haiku-5-5'); assert.equal(c.calls[0].fallbacks, undefined); assert.equal(c.calls[0].output_config.effort, 'low');
  assert.equal(d.calls[0].fallbacks, 'default'); assert.equal(d.calls[0].output_config.effort, 'medium');
});

test('a date above a heading stays with its own entry', () => {
  const job = kb.sections.find(s => s.page === 'about' && /^Reykjav/.test(s.heading));
  assert.match(job.text, /^Summer 2024 to September 2026/); assert.match(job.text, /full time from May 2025/); assert.doesNotMatch(job.text, /Graduated/);
});
test('a made up anchor on a real page becomes the page, a made up page is refused', async () => {
  const a = await chat.claudeAnswer(kb, ask('GPA?'), { client: fake([reply('His GPA was 3.72.', ['about#education'])]) });
  assert.deepEqual(a.sources.map(s => s.url), ['/about']); assert.equal(a.retried, false);
  await assert.rejects(chat.claudeAnswer(kb, ask('GPA?'), { client: fake([reply('3.72', ['grades#x']), reply('3.72', ['grades'])]) }));
});

// --- The endpoint ---
async function call(req) {
  const out = { headers: {}, body: '', code: 200 };
  const res = { setHeader: (k, v) => { out.headers[k.toLowerCase()] = v; }, status: c => { out.code = c; return res; }, json: o => { out.body = JSON.stringify(o); }, write: s => { out.body += s; }, end: s => { out.body += s || ''; } };
  await handler({ headers: {}, query: {}, ...req }, res);
  out.lines = out.body.trim().split('\n').map(l => JSON.parse(l));
  return out;
}
test('endpoint: without a key it answers from search and says so', async () => {
  delete process.env.ANTHROPIC_API_KEY;
  const r = await call({ method: 'POST', body: { question: 'What is his GPA?' } });
  const a = r.lines.at(-1);
  assert.equal(a.type, 'answer'); assert.equal(a.mode, 'search'); assert.match(a.text, /3\.72/);
  assert.equal(r.headers['cache-control'], 'no-store');
});
test('endpoint: rejects other sites, other methods and unknown ready made questions', async () => {
  const body = { question: 'hi' };
  assert.equal((await call({ method: 'POST', body, headers: { 'sec-fetch-site': 'cross-site' } })).code, 403);
  assert.equal((await call({ method: 'POST', body, headers: { origin: 'https://evil.example', host: 'patrikvilbergsson.com' } })).code, 403);
  assert.equal((await call({ method: 'POST', body, headers: { origin: 'https://patrikvilbergsson.com', host: 'patrikvilbergsson.com', 'sec-fetch-site': 'same-origin' } })).code, 200);
  assert.equal((await call({ method: 'PUT' })).code, 405);
  assert.equal((await call({ method: 'POST', body: '{bad' })).code, 400);
  assert.equal((await call({ method: 'GET', query: { starter: 'toString' } })).code, 400);
  assert.equal((await call({ method: 'GET', query: { starter: 'page', page: 'nope' } })).code, 400);
  assert.equal((await call({ method: 'GET', query: { starter: 'background', page: 'whoop' } })).code, 400, 'one address per ready made question');
});
// A stand in for Vercel's shared cache.
const store = () => { const m = new Map(); return { m, get: async k => m.get(k) || null, set: async (k, v) => { m.set(k, v); } }; };
test('limits: 10 questions a day per visitor, and a daily cap for everyone', async () => {
  limits.chat._reset(); limits.chat._useCache(store());
  for (let i = 0; i < 10; i++) assert.ok((await limits.chat.allow('1.1.1.1')).ok);
  assert.equal((await limits.chat.allow('1.1.1.1')).reason, 'rate_limited');
  assert.ok((await limits.chat.allow('2.2.2.2')).ok);
  process.env.CHAT_DAILY_CAP = '11';
  assert.equal((await limits.chat.allow('3.3.3.3')).reason, 'daily_cap');
  delete process.env.CHAT_DAILY_CAP; limits.chat._reset();
});
test('limits: a restart, a burst or a broken shared cache does not refill them', async () => {
  const c = store();
  limits.chat._reset(); limits.chat._useCache(c);
  for (let i = 0; i < 10; i++) { limits.chat._reset(); assert.ok((await limits.chat.allow('1.1.1.1')).ok); }
  limits.chat._reset();
  assert.equal((await limits.chat.allow('1.1.1.1')).ok, false, 'a new copy of the function reads the shared count');
  assert.ok(![...c.m.keys()].some(k => k.includes('1.1.1.1')), 'no plain address is stored');
  const burst = await Promise.all(Array.from({ length: 40 }, () => limits.chat.allow('4.4.4.4')));
  assert.equal(burst.filter(r => r.ok).length, 10, 'forty at once');
  // Thirty copies of the function, each with its own memory, asked at once by one visitor.
  const file = require.resolve('../../api/_lib/limits'), slow = { get: async k => { await new Promise(r => setTimeout(r, Math.random() * 4)); return c.get(k); }, set: async (k, v) => { await new Promise(r => setTimeout(r, Math.random() * 4)); return c.set(k, v); } };
  const copies = Array.from({ length: 30 }, () => { delete require.cache[file]; const l = require(file).chat; l._useCache(slow, 25); return l; });
  const across = await Promise.all(copies.map(l => l.allow('8.8.8.8')));
  assert.equal(across.filter(r => r.ok).length, 10, 'thirty copies at once');
  const down = async () => { throw new Error('down'); }, warn = console.warn; console.warn = () => {};
  limits.chat._reset(); limits.chat._useCache({ get: down, set: down });
  for (let i = 0; i < 10; i++) assert.ok((await limits.chat.allow('5.5.5.5')).ok);
  assert.equal((await limits.chat.allow('5.5.5.5')).ok, false);
  console.warn = warn; limits.chat._reset(); limits.chat._useCache(store());
});
test('limits: the 10 come back 24 hours after the first question, not before', async t => {
  t.mock.timers.enable({ apis: ['Date'], now: Date.UTC(2026, 11, 26, 23, 0) });
  limits.chat._reset(); limits.chat._useCache(store());
  for (let i = 0; i < 10; i++) await limits.chat.allow('6.6.6.6');
  t.mock.timers.tick(23 * 3600e3);
  assert.equal((await limits.chat.allow('6.6.6.6')).ok, false, 'midnight does not refill it');
  t.mock.timers.tick(3600e3 + 1);
  assert.ok((await limits.chat.allow('6.6.6.6')).ok);
  limits.chat._reset(); limits.chat._useCache(null);
});
test('limits: one IPv6 connection is one visitor', () => {
  assert.equal(limits.network('2001:db8:1:2:aaaa::1'), limits.network('2001:0db8:0001:0002:bbbb:cccc:dddd:eeee'));
  assert.notEqual(limits.network('2001:db8:1:2::1'), limits.network('2001:db8:1:3::1'));
  assert.equal(limits.network('::ffff:1.2.3.4'), '1.2.3.4');
});
test('the limit message gives the email and is never cached', async () => {
  const a = chat.limitAnswer(10);
  assert.match(a.text, /10 a day/); assert.match(a.sources[0].url, /^mailto:/); assert.ok(a.text.includes(a.sources[0].url.slice(7)));
  const key = process.env.ANTHROPIC_API_KEY; process.env.ANTHROPIC_API_KEY = 'sk-ant-test';
  limits.chat._reset(); limits.chat._useCache(store());
  for (let i = 0; i < 10; i++) await limits.chat.allow('7.7.7.7');
  const r = await call({ method: 'GET', query: { starter: 'background' }, headers: { 'x-forwarded-for': '7.7.7.7' } });
  if (key === undefined) delete process.env.ANTHROPIC_API_KEY; else process.env.ANTHROPIC_API_KEY = key;
  limits.chat._reset(); limits.chat._useCache(null);
  assert.equal(r.headers['Cache-Control'] || r.headers['cache-control'], 'no-store');
  assert.match(JSON.stringify(r), /limit/);
});
test('the deployed function carries the pages it reads', () => {
  assert.equal(JSON.parse(read('vercel.json')).functions['api/chat.js'].includeFiles, '*.html');
});
