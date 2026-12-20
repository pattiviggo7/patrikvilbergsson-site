# Utility equity research: NextEra Energy (NEE) and Duke Energy (DUK)

Research platform in progress (Stage 2 of 8: historical database). Public data only: SEC EDGAR filings,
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
