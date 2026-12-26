# Chat assistant

The "Ask about my work" button on every page. It answers questions from the site's own pages.

| File | What it does |
|---|---|
| `api/chat.js` | The endpoint: input limits, usage limits, streaming, caching of the ready made questions |
| `api/_lib/knowledge.js` | Reads the deployed HTML pages into sections and searches them (BM25) |
| `api/_lib/chat.js` | The prompt, the two read only tools, the check on every reply and the search fallback |
| `chat.js`, `chat.css` | The panel, loaded on the first click |
| `projects/chat/chat.test.js` | Tests without network or key (`npm test`) |
| `projects/chat/questions.json`, `eval.js` | The live question set and its runner (spends API credit) |

Adding or changing a page needs no step here: the function reads the page itself. Pages marked `noindex` stay unknown to it.

Settings in Vercel, all optional: `CHAT_AI=off` (search only), `CHAT_DAILY_CAP` (default 60 answers a day), `CHAT_MODEL` (default `claude-haiku-5-5`), `CHAT_EFFORT` (default `low`). 

Limits: a visitor gets 10 questions, then a note with Patrik's email until 24 hours after the first one. All visitors together get `CHAT_DAILY_CAP` answers a day, then plain search. Both counts sit in Vercel's Runtime Cache, shared by every copy of the function and kept across deployments, with the address stored only as a keyed hash. A visitor is an internet connection, so people in one office share the 10, and someone who switches network gets 10 more, up to the daily total. Tested on the preview: one at a time, exactly 10 pass. Thirty sent at the same instant let through between 10 and 30 once, then the visitor is locked out, because the shared cache needs a moment to agree. A Vercel Firewall rate limit rule on `/api/chat` closes that gap. The cache can also drop entries when it is full, so the hard ceiling on cost is the monthly spend limit on the key in the Claude Console.

To test the limit itself on a preview, send `limit: 'some name'` in the request body to count as that visitor (or `limit: true` to count by address); other preview requests skip it.

Try it locally with `node projects/explainer/dev-server.js`.

## Live test

26 December 2026, on the pull request previews. The rules catch slips, so answers were also read by eye.

### Claude Opus 5.6 (first version)

| Run | Passed | What came out of it |
|---|---|---|
| 1 | 54 of 60 | Six misses were rules that were too strict (for example 72.5% where the rule wanted 72%). Reading found two real problems: a visa answer added his nationality, and two answers spoke of "the passages I have". Both fixed in the prompt, the second also in code. |
| 2 | 63 of 63 | Three questions added (work authorisation, nationality, the live Research Copilot). Median 2.4 seconds, slowest 5.2, about 1.6 cents an answer. No answer needed a retry. |

### Claude Haiku 5.5 (now the default)

| Run | Passed | What came out of it |
|---|---|---|
| 1 | 64 of 66 | Three code writing requests added, all refused. Reading the answers found a wrong end date for his job. The cause was the page reader, not the model: a date above a timeline heading was filed under the entry before it. Also clumsy lines about the visitor's page, and answers that missed details on the same page. |
| 2 | 67 of 68 | The two best matching pages now go in whole. Internship and leaving date questions added; the date was still wrong. |
| 3 and 4 | 68 of 68, twice | Page reader fixed. Median 1.3 to 1.4 seconds, about 0.1 cents an answer, no retries. |

Compared with Opus 5.6: about 15 times cheaper and a second faster. Haiku is wordier and now and then loose with the wording around a correct figure (one answer said "a year earlier" where the page says "a year"). Higher effort was slower and no better.

To run it again: open the preview, load `/projects/chat/eval.js`, then `pvEval.run()` and `pvEval.report()` in the console.
