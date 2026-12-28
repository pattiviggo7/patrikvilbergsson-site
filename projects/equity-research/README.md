# Utility equity research: NextEra Energy (NEE) and Duke Energy (DUK)

Research platform in progress (Stage 7 of 8: site pages). Method and sources: `METHODOLOGY.md`. Public data only: SEC EDGAR filings,
company earnings releases, US Treasury yields and public share price pages. No PitchBook or other
licensed data. Format: estimated fair value ranges, no ratings or price targets.

## Stage 2: historical database (`shared/`)

| File | What |
|---|---|
| `shared/fetch_sec.py` | Downloads the XBRL instance of each 10-K (FY2022 to FY2025) and the Q3 2026 10-Q for 11 companies, plus SEC company facts. Cache in /tmp, never committed. Writes `filings.csv`. |
| `shared/build_database.py` | Extracts consolidated, segment and subsidiary figures: `data/facts_long.csv`, `data/segments_long.csv`, `data/database.csv`, `data/crosscheck_sec_frames.csv` |
| `shared/data/company_disclosures.csv` | Adjusted EPS, guidance, backlog, deal status from 13 earnings releases (8-K Ex.99), with accession numbers |
| `shared/data/market_inputs.csv` | Closing prices 18 Dec 2026, cover page share counts, Treasury 10, 20 and 30 year yields |
| `shared/build_workbook.py` | Writes `shared/utility_database.xlsx` (reported cells blue, derived lines as formulas, Sources sheet) |
| `checks.py` | Ties the database to SEC's own company facts, rebuilds EPS, derived lines, dividends and segment totals |

    python3 shared/fetch_sec.py        # network: sec.gov
    python3 shared/build_database.py
    python3 shared/build_workbook.py
    python3 checks.py                  # ends with "N of N checks pass"

Periods: FY2021 to FY2025 (latest restated figure for each year) and 9M 2025, 9M 2026. FY2026 is
never treated as reported. Definitions: EBITDA = operating income + D&A; total debt = short term
borrowings + current and long term debt as presented on each balance sheet; net debt = total debt
minus cash; free cash flow = operating cash flow minus capital expenditure.

Company specific handling (all in `build_database.py`): NEE capex is its "capital expenditures,
independent power and other investments and nuclear fuel purchases" total; Dominion's net income to
common is net income less preferred dividends; Entergy's pre 2024 per share figures are adjusted for
its 2-for-1 split; Constellation has no shares before its 2022 spin off.

## Stage 3: NextEra Energy model (`nextera/`)

* `data/inputs.csv`: every assumption with bear, base and bull values, a label (Reported, Reported (non-GAAP), Guidance, Market, Management forecast, Assumption) and a source.
* `data/series.csv`: year by year inputs: NEE, FPL, NEER and Dominion management forecasts disclosed in the Dominion merger proxy (DEFM14A), the FPL capital plan and debt maturities.
* `model.py`: the forecast and valuation engine in Python (FPL = net PP&E x equity share x ROE; NEER = management forecast x delivery factor; funding plan with debt as the balancing item; three stage DDM, forward P/E and sum of the parts, with FCFE DCF, justified P/B and EV/EBITDA as cross checks; Dominion pro forma kept separate).
* `build_model.py`: writes `nextera_model.xlsx` with live formulas (scenario selector on Inputs!G2).
* `checks_nextera.py`: run by `checks.py`. Recalculates the workbook in all three scenarios with LibreOffice and compares it with the engine line by line, recomputes the DDM in closed form, the sensitivity grids, equity unit shares and peer medians, and tests the three findings in every scenario.
* FY2026 is a guidance year ($4.02 adjusted EPS), never treated as reported. No consensus estimates are used.

Rebuild: `python3 nextera/build_model.py && python3 checks.py`

## Stage 4: Duke Energy model (`duke/`)

Same structure as NextEra (`data/inputs.csv`, `data/series.csv`, `model.py`, `build_model.py` -> `duke_model.xlsx`, `checks_duke.py`). Duke publishes no multi year forecast, so the path is built from the $103bn 2026 to 2030 capital plan (total = guidance, yearly split = labelled assumption), the six utilities' net PP&E, equity and earned ROE (XBRL), Brookfield's growing stake in Duke Energy Florida (closing schedule from the 10-Q), equity forwards and the August 2026 equity units. Shared openpyxl helpers live in `shared/xlsx_helpers.py`.

Rebuild: `python3 duke/build_model.py && python3 checks.py`

## Stage 5: NEE vs DUK comparison (`comparison/`)

* `compare.py`: loads the two approved engines unchanged and compares them on six dimensions (growth, valuation, capital intensity, leverage, financing risk, regulatory exposure) with one definition per metric. Adds a 3 x 3 cross scenario matrix, equal shocks to both engines (debt cost, cost of equity, allowed ROE, capex, exit P/E), break evens (cost of equity, P/E and share price at which the two valuation gaps match) and NEE standalone vs Dominion pro forma (pending, never treated as completed). Writes `data/comparison_metrics.csv`, `data/shocks.csv` and `data/dashboard.json` (input for the Stage 6 and 7 dashboards).
* `data/regulatory.csv`: allowed ROEs, rate plans, credit ratings and Dominion approval milestones from SEC filings (10-K, 10-Q, 8-K, Rule 425), each with its accession; filings not in the Stage 2 index are listed in `data/filings_extra.csv`.
* `build_workbook.py`: writes `nee_vs_duk.xlsx` (case selectors on Inputs!C3 and Inputs!F3; every comparison metric, the matrix, the method table and the checks are formulas).
* `checks_comparison.py`: run by `checks.py`. Ties every traced input to the recalculated company workbook cell in all three cases, compares the workbook with Python for five pairs of cases, reruns every shock and break even, and attacks each finding (other weights, the same cost of equity, every scenario pair, the Dominion deal, price moves).
* The rate shock is shown twice: as each engine is built, and on one definition (shock x share not recovered in rates x cumulative gross issuance x (1 - tax)), because the Duke engine reprices only new parent debt.

Rebuild: `python3 comparison/build_workbook.py && python3 checks.py`


## Stage 6: reports, decks and dashboards

| Output | Built by | File |
|---|---|---|
| NextEra report (16 pages), Duke report (15), comparison report (12) | `reports/build_nextera.py`, `build_duke.py`, `build_comparison.py` (HTML printed to PDF by `print_pdf.js`) | `docs/*-research-report.pdf`, `docs/NEE-vs-DUK-comparison-report.pdf` |
| One page summaries (3) | `reports/build_summaries.py` | `docs/*-one-page-summary.pdf` |
| Decks: 10, 10 and 11 slides | `reports/build_decks.sh` (`deck_data.py` content, `make_decks.js` pptxgenjs, native charts) | `docs/*-deck.pptx` |
| Dashboards: company fair value explorer (x2), NEE vs DUK valuation, sector monitor | `dashboards/build_data.py` writes `dash_data.json`; `dashboards/er_dash.js` draws them; `dashboards/preview.html` is the review copy | in page, Stage 7 |
| Charts (14) | `shared/charts.py` | `charts/*.svg`, `*.png` |

Every number printed in a report, summary or deck goes through the model (`Doc.n()`) or is registered with its source
(`Doc.s()`, `Doc.st()`); `reports/checks_reports.py` extracts every number from the output and fails on any untraced one.
The dashboards run no model in the browser: `build_data.py` runs the engines over grids of cost of equity, P/E, allowed
ROE and debt cost shifts, and `dashboards/checks_dashboards.py` recomputes every cell and runs the JavaScript in Node.

## Stage 7: site pages

`site/build_pages.py` writes `equity-research.html` (the hub: every sector, reading `data/coverage.json` in `projects/big-banks` and `projects/oil-majors`), `utilities.html` (reports and sector monitor), `nextera.html`, `duke.html` and
`nee-vs-duk.html` at the repository root, with inline SVG charts drawn from the engines in the site's chart style.
Every number on the pages is registered with its source as in the reports; `site/checks_pages.py` fails on any untraced
figure. The dashboards mount from `dashboards/er_dash.js`. Old paths under `/projects/equity-research/` redirect to the
flat pages (`vercel.json`).

    python3 site/build_pages.py
    python3 checks.py
