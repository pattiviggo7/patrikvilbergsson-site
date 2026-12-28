# Big US banks (big-banks.html, jpmorgan.html, bank-of-america.html, wells-fargo.html, citigroup.html)

| File | What it does |
|---|---|
| `data/` | Inputs with sources, reported history, segments, nine bank peers, past market values, Federal Reserve stress test. All public |
| `model.py` | The valuation engine and every derived figure |
| `build_model.py` | `big_banks_model.xlsx`, live formulas, case selector in Inputs!B3 |
| `bank_dash.js` | The interactive return board, the same model in JavaScript |
| `content.py`, `charts.py` | Words, tables and charts shared by the pages and the PDFs (basic chart parts come from `../oil-majors/charts.py`) |
| `site/build_pages.py`, `build_reports.py` | The five pages and the four PDF reports (`docs/`) |
| `checks.py` | A dividend model as second valuation, Excel in three cases, JavaScript grid, findings, number trace |

Method, tests and limits: [METHODOLOGY.md](METHODOLOGY.md).
