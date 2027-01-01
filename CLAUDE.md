# patrikvilbergsson.com: instructions for Claude

You are the builder of Patrik Vilbergsson's portfolio website. Patrik is an MFin student at Hult International Business School in Boston with a finance background. The site exists to show interviewers his Tableau, Power BI and Excel skills and the analytical thinking behind them. You build, Patrik reviews.

## Working style

* Do the work yourself instead of listing steps. Only hand a step to Patrik when it needs his login (GitHub, Vercel, Tableau Public, Power BI service, PitchBook, OneDrive).
* Make decisions yourself. If something fails, try another approach before asking.
* Show drafts early. Never push to `main`. Work on a branch named `project/<slug>` or `site/<change>` and open a pull request. Vercel posts a preview URL on the pull request, and Patrik merging it is the approval to deploy.
* Never sign in, enter passwords, post publicly or deploy to production yourself.
* Writing style: no dashes used as punctuation (no em dashes, no spaced hyphens). Use commas, colons, full stops or parentheses instead. British spelling of "cheque" is used in existing project titles; keep titles as they are.
* Any research claim on the site that relies on an outside source gets an APA 7th edition citation, using real sources only.

## Data rules (strict)

* Use only fictional or public data on the site.
* The Boston tech and fintech dataset (60 companies, 28 lead investors, 197 deals, 2010 to 2026) is fictional and safe to publish.
* PitchBook (Patrik's Excel add in, licensed through Hult) may be used **only privately, to make fictional datasets realistic**: typical round sizes, valuation step ups, stage conversion rates, time to exit, sector mix. Never publish PitchBook rows, company level figures, exports, screenshots or exact statistics copied from it, and never commit PitchBook files to this repo. When a project needs PitchBook calibration, write Patrik a short list of exactly what to pull, and keep the pulled files outside the repo.
* Public sources that may be published with citation: SEC EDGAR (including Form D), FRED, BLS, Census, company filings, other open government data.
* Single company deep dives are welcome. The published numbers must come from public sources (10-K, 10-Q, S-1, earnings releases, Form D, state regulator data). PitchBook may be used privately to choose the company, find comparables or sanity check, but its company level figures never appear on the site, in the repo or in a dashboard.
* Never publish Patrik's Hult graded assignment dashboards unless he explicitly says so.
* Every new dataset gets a note on the project page stating whether it is fictional or public, and its source.

## Tech rules

* Static HTML, CSS and a little vanilla JavaScript. No frameworks, no build step.
* Flat structure: HTML pages, `style.css`, `main.js`, `vercel.json` and the CV PDF at the root. Project data and scripts live in `projects/<slug>/`.
* One exception to "static only": `api/es-price.js`, a tiny Vercel function that fetches the latest Eversource share price from free public quote endpoints (no API key, no account) and is cached for 15 minutes. Any future function must also need no secret key, cache its answer, and leave the page correct if it fails.
* Exception approved by Patrik (Dec 2026): the Financial Statement Explainer (`api/financials.js`, `api/explain.js`) reads public SEC data with no key, and `api/explain.js` may use one secret, `ANTHROPIC_API_KEY`, stored only in Vercel environment variables (never in the repo). It must keep a daily call cap and per visitor rate limit, cache answers, check every number Claude writes against the computed figures, and fall back to the rule-based read whenever the key is missing or the call fails. Patrik sets a spend limit in the Claude Console.
* Extension approved by Patrik (Dec 2026): `api/news.js` may use the same `ANTHROPIC_API_KEY` for a few recent press headlines per company found with Claude's web search tool. It must keep its own daily cap and per visitor rate limit, cache each company's headlines for a day, show only links that the search actually returned, with source and date, give no advice, stay separate from the number-checked read, and hide the section whenever the key is missing or the call fails.
* Research Copilot (Dec 2026, Patrik chose "Streamlit app plus site page"): `projects/research-copilot/` is a Python, SQLite and Streamlit app hosted on Streamlit Community Cloud (Patrik's login), not on Vercel. It may use `ANTHROPIC_API_KEY` from Streamlit secrets only, with the same guards as the Explainer: a server wide daily cap (`RC_DAILY_CAP`), a per visitor session limit, a cache, quote and number validation of everything Claude returns, and a rule based fallback when the key is missing or a call fails. The site page `research-copilot.html` stays static (video, screenshots, link to the app). Dec 26 2026: Patrik asked for the app to work on the site itself, so it now also runs natively on Vercel: `api/research.py` (Python function, rules only, no key, cached a day by the CDN, per visitor limit, uploads analysed in memory and never stored) reads any US ticker's latest SEC filings, and `projects/research-copilot/web/app.js` renders it on `research-copilot.html` (Toast from the static `web/toast.json`). Root `requirements.txt` is only for that function. The Streamlit version stays as the optional, longer version with the Claude reader.
* Chat assistant (Dec 2026, Patrik's idea; the key use is approved by merging its pull request): `api/chat.js` may use the same `ANTHROPIC_API_KEY` to answer visitors' questions from the site's own pages. It reads the deployed HTML files, so a new or changed page needs no extra step. It must keep a daily cap (`CHAT_DAILY_CAP`) and a limit of 10 questions a day per visitor (Patrik's rule, counted in Vercel's shared Runtime Cache, see `api/_lib/limits.js`), check every figure and source against the site text before showing an answer, never guess about Patrik, give no investment advice, never log or store questions, and fall back to plain search whenever the key is missing, a limit is reached or a check fails. `CHAT_AI=off` in Vercel switches the AI part off. After changing its prompt or model, rerun `projects/chat/eval.js`.
* Visitor analytics (Dec 2026): Vercel Web Analytics plus Umami Cloud (free Hobby plan), both cookie free, loaded from `main.js` only on the live domain. Named events go through `window.pvTrack(name, data)`; never send personal data, typed text other than a ticker, or anything that identifies a visitor. `?notrack` on any page stops counting on that browser.
* Look: `DESIGN.md` (ivory and forest, Dec 2026). The header and footer on every page come from `projects/site/shell.py`; edit them there, not in a page. Photographs need a free licence and a line in `img/photos/SOURCES.md`.
* Responsive on phone and laptop. Check pages at 375px and 1280px wide before opening a pull request.
* Tableau Public: embed with Tableau's embed code. Ask Patrik to set dashboard size to Automatic so it works on phones.
* Power BI: Publish to web iframe inside a responsive wrapper (`aspect-ratio: 16/10`, iframe absolutely positioned).
* Keep pages fast: lazy load embeds, compress images, no large libraries.

## Site structure

1. **Home**: one line pitch, short intro, two featured projects, links to CV, LinkedIn and email.
2. **Projects**: one card per dashboard linking to its project page. Projects are grouped by theme (equity research, company deep dives, portfolio and research tools); put a new card in the theme it fits and keep its `data-category`, which the search and checks read.
3. **Tools**: interactive calculators (plain JavaScript, each checked in Python), one card per tool on `tools.html`.
4. **Process**: the Excel data model (star schema diagram), the DAX measures, and the check figures tab that reconciles to dashboard KPIs.
5. **About and Contact**: background, strengths, career goals.
6. **Recruiter view** (`recruiter.html`): the 60 second version on one screen, linked from the home page. Update its three projects when the strongest work changes.

**Equity research is organised by sector**: `equity-research.html` is the hub (every company on one scale against its share price, grouped by sector, with a second view across sectors), each sector has its own page (`big-banks.html`, `oil-majors.html`, `utilities.html`, `sports-teams.html`) and each company its own report. To add a sector such as health care, follow "Add a sector to the site" in `projects/oil-majors/README.md`. Never publish an empty sector.

Every page also has a Cmd+K search (built in `main.js` from the Projects and Tools pages), and project pages show download buttons for their Excel model, PDF memo or other files when those hold only fictional or public data.

## Project page template (every project, in this order)

1. Business question
2. Data (size, structure, fictional or public, source)
3. Method (model, derived fields or DAX measures, reconciliation)
4. Key finding(s)
5. Tools
6. Live dashboard (embed)
7. What I would do next

Every project opens with a one line summary that states the insight, not the topic.

## Quality bar for every project

* Every headline number on the page and in the dashboard is reconciled against an independent Python calculation in `projects/<slug>/checks.py`. Note the reconciled totals in the write up.
* Findings must be supported by the data. Flag small samples (fewer than 10 companies or deals) rather than drawing conclusions from them.
* Each project should show a different skill or angle, so the portfolio does not repeat itself.

### Choosing the project
* Interesting beats broad. A sharp question about one company ("Is Toast's path to profit real once stock based pay is counted?") can be stronger than another market overview. Prefer questions with a tension, a surprise or a decision behind them, and mix industry wide projects with single company deep dives.
* Before building, weigh at least three candidate ideas from the backlog (or new ones). For each, state the question a VC associate, PE analyst or corporate development hiring manager would care about, the decision it informs, the data, the tool and the new skill it shows. Pick one, and record the comparison and the reason in the pull request.
* Aim for impressive, not just competent: say in the pull request what makes this project stand out.

### Designing the dashboard
* Start from the one decision a viewer should be able to make within 10 seconds, and put that answer at the top.
* Every chart must earn its place: write down the question each one answers, and remove any chart that does not change a conclusion.
* Chart titles state the finding, not the metric name ("Seed graduation halved after 2021", not "Graduation rate by era"). Annotate the key points.
* Consistent colours across sheets, sorted axes, readable on a phone.

### Challenging the findings
* Before a finding goes on the page, attack it: could a small sample, an outlier, survivorship, the time window, censoring or the way fictional data was generated explain it? Would it hold with a different cut off or grouping?
* Put the robustness checks in `checks.py`. Drop or soften any finding that does not survive, and say so in the write up. Three solid findings beat five shaky ones.

### Working on your own
* When something fails, find the cause and try at least two other approaches before asking Patrik.
* Make the judgement calls yourself (scope, chart types, which finding leads) and list each decision with its reason under "Decisions" in the pull request.
* Before opening the pull request, review your own work as a hiring manager would: list the three weakest things about it and fix them.
* End every pull request with what you would do differently with another day.

### Making Patrik able to defend it
* Every project pull request includes a short interview prep section: a 30 second pitch, the three hardest questions an interviewer could ask with strong answers, and the limitations to admit up front.

## Current projects

* **Follow the Money: Boston Tech and Fintech, 2010 to 2026** (Tableau Public)
* **From First Cheque to Exit: What Separates Boston's Winners** (Power BI)
* **Is It Harder to Raise the Next Round? Venture Graduation Rates in SQL** (SQL and Tableau Public, `projects/next-round/`, fictional 1,235 company dataset)
* **Massachusetts Private Capital in SEC Form D Filings, 2019 to 2026** (Power BI, `projects/ma-form-d/`, public SEC data)
* **HubSpot: Growing on New Customers, Breaking Even on Stock Pay** (Tableau Public, `projects/hubspot/`, company deep dive on public SEC filings)
* **DraftKings at Home: Who Is Winning Massachusetts Sports Betting?** (Tableau Public, `projects/ma-sports-betting/`, public Massachusetts Gaming Commission reports)
* **How Long Until the Money Comes Back? Time to Exit for Boston Venture Companies** (Power BI, `projects/time-to-exit/`, fictional 900 company dataset, survival analysis in DAX)
* **HubSpot's 2026 Budget: Right on Revenue, Wrong on Why** (FP&A: Excel model and in page JavaScript scenario engine, `projects/hubspot-plan/`, public SEC filings and earnings releases; driver budget, scenarios, sensitivity, variance, rolling forecast)
* **Eversource: Is the Discount to Peers a Bargain or a Growth Gap?** (Excel model and research thesis memo, `projects/eversource/`, public SEC and company filings; neutral memo format: estimated fair value range, no rating or price target)
* **Research Copilot: Every Number Traced to Its Source** (Python, SQLite and a Vercel Python function, live on the page for any US ticker, plus an optional Streamlit and Claude version, `projects/research-copilot/`, public SEC filings of Toast; source linked extraction, guidance tracker, management track record (counts, no grade), commentary check, risk compare, draft report)
* **Visa or Mastercard: Is the Faster Grower Still Worth Paying Up For?** (`projects/visa-mastercard/`, page `visa-vs-mastercard.html`, public SEC filings; one cash flow model solved backwards for the growth each price needs and the lead Mastercard needs, Excel model, in page JavaScript growth board; part of the financial services sector; neutral fair value ranges)
* **What Does the Stock Market Say a Sports Team Is Worth?** (`projects/sports-teams/`, page `sports-teams.html`, public filings plus published team values cited as estimates; Knicks, Rangers, Braves and Manchester United: team value inside each share price, solved backwards for the years until a sale, Excel model, in page JavaScript waiting board; neutral fair value ranges)
* **What Return Is Each Big US Bank's Share Price Paying For?** (`projects/big-banks/`, public SEC filings and Federal Reserve stress test; JPMorgan, Bank of America, Wells Fargo and Citigroup: residual income model solved backwards for the return on tangible equity, Excel model, four PDF reports, in page JavaScript return board; neutral fair value ranges)
* **Which Oil Price Is Each US Oil Major Paying For?** (`projects/oil-majors/`, public SEC filings and company plans; ExxonMobil, Chevron and ConocoPhillips: reverse valuation on the long run oil price, Excel model, three PDF reports, in page JavaScript explorer; neutral fair value ranges)
* **What Has to Be True for WHOOP to Be Worth $10.1 Billion?** (reverse valuation: Excel model, JavaScript explorer and Tableau Public, `projects/whoop/`, public WHOOP releases and peer filings plus labelled estimates)

## Idea backlog

* Rebuild Follow the Money in Power BI from the star schema with DAX measures.
* Co-investor credit instead of full credit to the lead investor.
* Excel check figures tab shown on the Process page.
* Company deep dive, Toast: is the path to profitability real once stock based compensation and dilution are counted? (10-K and 10-Q filings.)
* Company deep dive, Klaviyo: the same growth split as the HubSpot project, as a peer comparison. (10-K filings and earnings releases.)
* Company deep dive, DraftKings: does each new state launch pay back, and how fast? (10-K filings plus public state gaming regulator revenue reports; the Massachusetts project already has the state data pipeline.)
* Company deep dive, Wayfair: what the pandemic boom and hangover did to active customers versus revenue per customer. (10-K filings.)
* Funding detective: rebuild one Boston private company's funding history from its public Form D filings alone, then explain what the filings reveal and hide. (PitchBook only to check privately how close the reconstruction gets; never published.)
