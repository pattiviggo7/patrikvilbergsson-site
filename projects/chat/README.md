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

Settings in Vercel, all optional: `CHAT_AI=off` (search only), `CHAT_DAILY_CAP` (default 60 answers a day), `CHAT_MODEL`, `CHAT_EFFORT`. The daily cap is counted per running copy of the function, so the hard ceiling on cost is the monthly spend limit on the key in the Claude Console.

Try it locally with `node projects/explainer/dev-server.js`.
