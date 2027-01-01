# NextEra and Dominion (nextera-dominion.html)

| File | What it does |
|---|---|
| `data/build_inputs.py` | Writes `data/inputs.csv`: 28 inputs, three cases, a label and a source for each. All public |
| `model.py` | The merger model, the break even levels and the eight tests |
| `build_model.py` | `nextera_dominion_model.xlsx`, live formulas, case selector in Inputs!B3 |
| `deal_dash.js` | The interactive deal board, the same model in JavaScript |
| `charts.py`, `site/build_page.py` | The page |
| `checks.py` | A second calculation, the companies' pro forma accounts, Excel in three cases, JavaScript grid, findings, number trace |

Method, tests and limits: [METHODOLOGY.md](METHODOLOGY.md).

**Refresh when:** Virginia decides (due 11 January 2027), South Carolina decides (about 29 January 2027), both companies report in February 2027. Change `credits` and `credit_years` in `data/build_inputs.py` first.
