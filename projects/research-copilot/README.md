# Research Copilot: source-linked financial research from filings

A Python, SQLite and Streamlit app that reads annual and quarterly reports, earnings releases, call
transcripts and investor presentations, and turns them into a research workspace where **every number
links back to the exact table cell or sentence it came from**.

It does six jobs:

| Job | What it produces |
|---|---|
| Financial extraction | Revenue, gross profit, operating income, net income, Adjusted EBITDA, D&A, stock based pay, cash from operations, capex, free cash flow, cash, debt; quarterly and annual |
| Period comparison | KPI dashboard: quarter on quarter, year on year, margins and ratios computed from cited parts |
| Guidance tracker | Every guided range, how it changed from the previous release (raised, lowered, narrowed, maintained) and the actual result against it |
| Commentary check | Management statements ("margins improved", "Adjusted EBITDA margin of 34%") tested against the reported numbers, with a verdict and the source of both sides |
| Risk identification | Risk factor headings compared year over year (new, dropped, reworded), plus headwinds named in management commentary |
| Draft research report | Markdown and HTML report in which each figure carries a numbered citation to its document and location |

The demo workspace is Toast, Inc. (NYSE: TOST): eleven public SEC filings from the FY2024 10-K to the
Q3 2026 10-Q.

## Live on the site

The tool runs on the project page itself (https://patrikvilbergsson.com/research-copilot), with no sign in
and nothing to wake up:

* **Toast** loads from `web/toast.json`, a static export of `demo.db` (`python3 -m copilot.webexport
  data/toast/demo.db web/toast.json`, which also writes `web/toast-docs.json`, the full text for the
  Documents tab).
* **Any US ticker**: `api/research.py` (a Vercel Python function) fetches the last four earnings releases
  (8-K exhibit 99.1), three 10-Qs and two 10-Ks from SEC EDGAR (`copilot/sec.py`), runs the same pipeline in
  memory and returns the page JSON (`copilot/webexport.py`). 5 to 15 seconds; answers are cached by the CDN
  for a day.
* **Upload**: one PDF or HTML filing up to 4 MB, analysed in memory and never stored.
* Rules only, no API key; a per visitor limit (12 runs in 10 minutes) keeps the site inside the SEC's fair
  access rule. `web/app.js` renders it in plain JavaScript and computes no numbers.
* **Same views as the Streamlit version**: trend chart with a metric picker and a period comparison
  (Numbers), guided range against result and the full year outlook over time (Guidance), verdict filters
  (Commentary check), headwind themes and a searchable list of every risk factor (Risks), and every filing
  readable and searchable in the page (Documents, loaded only when opened: `?ticker=X&part=docs`). Charts are
  small inline SVGs, no library.
* **Track record** (`webexport.track_record`): how management's guidance compared with what it later reported,
  as counts with the rows behind them: results above, within or below the final range (and the first range when
  it was revised), the average gap to the midpoint, every raise or cut of an earlier range, open outlooks already
  revised, and the commentary check's verdicts grouped. No score or grade. Fewer than four judged periods are
  flagged as too few. Guidance is read from sentences, outlook headings ("First Quarter 2026 Outlook:"),
  "plus or minus 2%" bands and guidance tables ("Q1 FY27 Guidance"); the result is the value most reads agree on,
  so a segment column headed "Revenue" is not taken for the total.
* **What changed** (`copilot/changes.py`): the newest earnings release against the previous one, and the newest
  10-Q or 10-K against the previous report of the same form. Sentences are compared after masking numbers, dates
  and period words, and sorted into unchanged, numbers or dates only, reworded (shown as a redline), new and
  removed. "Read these first" lists new or removed passages on topics analysts check first (regulators and
  lawsuits, management changes, guidance, one off items, restructuring, write downs, deals, segments,
  accounting), skipping risk factor text, which has its own heading comparison. Also the newest quarter against
  the one before, and the guidance moves in the newest release. Rules only, about half a second.
* **Test a statement**: a visitor types what management said and picks a quarter; the page posts the sentence
  with the figures it already holds, and `copilot/livecheck.py` runs the same `claims_in_sentence` and
  `check` the filings get ("than last quarter" compares with the prior quarter). Nothing is stored.

Tested on 15 companies (HUBS, AAPL, MSFT, NVDA, SHOP, COST, KO, JPM, DUK, WMT, CRM, AMZN, TSLA, DKNG, PFE):
the commentary check was tightened until it raised no false contradiction on them (statements about a
segment, a product line, a non-GAAP figure, an effect size or a comparison period are skipped).

## Trust rules

The design follows one rule: **code computes the numbers, the language model only finds and words things,
and code checks everything the model returns.**

1. Numbers come from inline XBRL tags first (the SEC's machine readable layer inside every filing), then
   from parsed tables. Values from the two routes are compared on every shared cell.
2. Derived values show their working: Q4 = full year minus nine months, margin = numerator / denominator,
   each part a citation.
3. A management statement is only marked **Contradicted** when the direction of the reported metric on the
   standard definition disagrees with it. When the company's own definition differs (Toast's "GAAP operating
   margin" divides by recurring gross profit, not revenue), the verdict is **Definition differs**, and the
   app quotes the definition from the document.
4. Claude (optional) returns structured JSON. An item is dropped if its quote is not word for word in the
   passage it cites, or if a number it reports is not in that quote. Claude never sets a verdict.
5. The report summary written by Claude is rejected if it contains any number that is not in the computed
   figures; the rule based summary is used instead.

## Architecture

```
upload (PDF, HTML, TXT)
   │
   ▼
ingest.py      HTML: blocks, sections, tables, inline XBRL cells     PDF: pdfplumber text, ruled
               and line based tables, page numbers                   TXT: transcript speakers
   │
   ▼
extract.py     figures table: one row per number, with document, passage, table row and column
xbrl.py        inline XBRL facts (contexts without segments, scale, sign)
tables.py      number parsing, column periods ("Three Months Ended", balance sheet dates, Q labels), units
   │
   ▼
metrics.py     one value per metric and period: XBRL first, derived quarters, table values fill gaps,
               ratios with figure chains
guidance.py    outlook sentences and tables, ranges, revision status, actual vs range
claims.py      statements about direction or level, period hints, definitions, verdicts
risks.py       risk factor headings, year over year compare, commentary headwinds by theme
llm.py         optional Claude reader with validation, cache, daily cap
   │
   ▼
SQLite         documents, passages, figures, metrics, guidance, risks, claims, llm_calls, meta
   │
   ├── streamlit_app.py   tabs: Overview, KPI dashboard, Guidance, Commentary check, Risks, Report, Documents
   ├── report.py          draft research report (Markdown and HTML) with numbered source list
   └── checks.py          independent reconciliation against the SEC XBRL API
```

### Database

| Table | One row per | Key columns |
|---|---|---|
| documents | uploaded file | kind (10-K, 10-Q, earnings_release, transcript, presentation), filed, period_end, source_url |
| passages | paragraph or table | doc_id, section, page, text, rows_json, unit, periods_json, anchor |
| figures | number found | metric, period_end, months, value, method (xbrl or table), row_idx, col_idx |
| metrics | metric and period | value, method (reported, derived, ratio), formula, figure_ids |
| guidance | guided range | metric_label, target_period, low, high, quote |
| claims | statement checked | quote, metric, direction, stated_value, verdict, explanation, evidence_json |
| risks | risk heading or headwind | heading, category, source_kind, status |
| llm_calls | model call | input_hash (cache key), day, ok, note |

## Run it

```bash
cd projects/research-copilot
pip install -r requirements.txt
streamlit run streamlit_app.py            # Toast demo opens; "My documents" in the sidebar for uploads
python3 -m copilot.pipeline --demo        # rebuild data/toast/demo.db from data/toast/raw (run fetch_demo.py first)
python3 checks.py                         # reconciliation, prints "N of N checks pass"
python3 -m pytest tests -q                # unit tests
```

`fetch_demo.py` downloads the eleven filings in `data/toast/manifest.json` from SEC EDGAR. It sends a
generic User-Agent; set `SEC_USER_AGENT` to your own contact string as the SEC asks.

### Optional: Claude

Set `ANTHROPIC_API_KEY` in the environment, or in Streamlit secrets when hosted. Without it, everything runs
on rules. Controls:

* `RC_DAILY_CAP` (default 150): calls per day for the whole server, kept in one shared usage file
* `RC_SESSION_AI_RUNS` (default 2): AI analyses per visitor session
* answers are cached by input hash, so the same document never costs twice
* model `claude-opus-5-5` at low effort for extraction, with server side fallback on refusals
* set a monthly spend limit in the Claude Console

### Deploy on Streamlit Community Cloud (free)

1. Sign in at share.streamlit.io with GitHub and choose **Create app**.
2. Repository `pattiviggo7/patrikvilbergsson-site`, branch `main`, main file
   `projects/research-copilot/streamlit_app.py`, Python 3.12.
3. Optional: under **Advanced settings, Secrets**, add `ANTHROPIC_API_KEY = "..."`.
4. Deploy. The app reads `requirements.txt` and `.streamlit/config.toml` from its own folder.

## Reconciliation

`checks.py` rebuilds every headline number independently. Latest run: **208 of 208 checks pass**.

* 143 reported and 28 derived figures match the SEC XBRL company facts API (snapshot in
  `data/toast/sec_companyfacts_tost.json`)
* table parser and XBRL tags agree on all 196 shared cells
* 20 guidance ranges re-read independently from the source sentences
* the Q3 2026 release printed to PDF (`data/samples/`) gives the same six headline figures as the API

## Data

Public data only: Toast, Inc. filings on SEC EDGAR. The raw filings are not committed (download them with
`fetch_demo.py`); the derived database is.

## Limitations

* Built and tested on US filers reporting in US GAAP with inline XBRL. Scanned PDFs (images) are not read.
* PDF tables without ruling lines are rebuilt from text lines; unusual layouts can lose a column header,
  in which case figures are kept but not assigned to a period.
* Transcripts and decks carry no XBRL, so their numbers are matched to filings rather than trusted alone.
* The commentary check covers direction and level claims for the main metrics; it does not judge
  qualitative statements.
* Rule based extraction is tuned on Toast and checked on 15 other companies: numbers, the comparison table
  and risks work broadly; guidance written in tables or unusual phrasing is often missed, and the commentary
  check skips rather than guesses, so it tests fewer statements on other companies.
* The live tool does not read foreign filers (20-F) or banks' segment style statements yet.

## Sources

Toast, Inc. (2025a). *Form 10-K for the fiscal year ended December 31, 2024*. U.S. Securities and Exchange Commission. https://www.sec.gov/Archives/edgar/data/1650164/000165016425000072/

Toast, Inc. (2025b). *Form 10-Q for the quarter ended September 30, 2025*. U.S. Securities and Exchange Commission. https://www.sec.gov/Archives/edgar/data/1650164/000165016425000341/

Toast, Inc. (2025c). *Toast announces third quarter 2025 financial results* (Form 8-K, Exhibit 99.1). U.S. Securities and Exchange Commission. https://www.sec.gov/Archives/edgar/data/1650164/000165016425000334/

Toast, Inc. (2026a). *Toast announces fourth quarter and full year 2025 financial results* (Form 8-K, Exhibit 99.1). U.S. Securities and Exchange Commission. https://www.sec.gov/Archives/edgar/data/1650164/000165016426000050/

Toast, Inc. (2026b). *Form 10-K for the fiscal year ended December 31, 2025*. U.S. Securities and Exchange Commission. https://www.sec.gov/Archives/edgar/data/1650164/000165016426000057/

Toast, Inc. (2026c). *Toast announces first quarter 2026 financial results* (Form 8-K, Exhibit 99.1). U.S. Securities and Exchange Commission. https://www.sec.gov/Archives/edgar/data/1650164/000165016426000113/

Toast, Inc. (2026d). *Form 10-Q for the quarter ended March 31, 2026*. U.S. Securities and Exchange Commission. https://www.sec.gov/Archives/edgar/data/1650164/000165016426000114/

Toast, Inc. (2026e). *Toast announces second quarter 2026 financial results* (Form 8-K, Exhibit 99.1). U.S. Securities and Exchange Commission. https://www.sec.gov/Archives/edgar/data/1650164/000165016426000162/

Toast, Inc. (2026f). *Form 10-Q for the quarter ended June 30, 2026*. U.S. Securities and Exchange Commission. https://www.sec.gov/Archives/edgar/data/1650164/000165016426000164/

Toast, Inc. (2026g). *Toast announces third quarter 2026 financial results* (Form 8-K, Exhibit 99.1). U.S. Securities and Exchange Commission. https://www.sec.gov/Archives/edgar/data/1650164/000165016426000214/

Toast, Inc. (2026h). *Form 10-Q for the quarter ended September 30, 2026*. U.S. Securities and Exchange Commission. https://www.sec.gov/Archives/edgar/data/1650164/000165016426000216/

U.S. Securities and Exchange Commission. (2026). *XBRL company facts API: Toast, Inc. (CIK 0001650164)* [Data set]. Retrieved December 20, 2026, from https://data.sec.gov/api/xbrl/companyfacts/CIK0001650164.json
