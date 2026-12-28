# US oil majors (oil-majors.html, exxonmobil.html, chevron.html, conocophillips.html)

| File | What it does |
|---|---|
| `data/` | Inputs with sources, reported history, segments, quarterly data, oil prices. All public |
| `model.py` | The valuation engine and every derived figure |
| `build_model.py` | `oil_majors_model.xlsx`, live formulas, case selector in Inputs!B3 |
| `oil_dash.js` | The interactive oil price tool, the same model in JavaScript |
| `content.py`, `charts.py` | Words, tables and charts shared by the pages and the PDFs |
| `site/build_pages.py`, `build_reports.py` | The four pages and the three PDF reports (`docs/`) |
| `checks.py` | A second valuation, Excel in three cases, JavaScript grid, findings, number trace |

Method, tests and limits: [METHODOLOGY.md](METHODOLOGY.md).

## Add a sector to the site

1. Build a sector page and company pages the way this folder does, and write a `coverage.json`.
2. Add the folder to `COVERAGE`, one line in `SECTORS` and one sentence in `says` in `projects/equity-research/site/build_pages.py`. The hub draws the sector group, its link in the opening and the company rows from those. Rows beyond 70% either side of the share price need a wider axis (`LO`, `HI` in `hub()`; `checks_pages.py` says so).
3. Add the page names to `RESEARCH` in `projects/site/shell.py`.
