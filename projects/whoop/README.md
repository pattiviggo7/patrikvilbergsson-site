# What has to be true for WHOOP to be worth $10.1 billion?

Reverse valuation behind `whoop.html`.

Data: **public facts plus labelled estimates.** No PitchBook data is used anywhere.

| File | What it is |
|---|---|
| `whoop.py` | The model in Python; writes `data/*.csv` |
| `engine.js` | The same model for the page explorer (also run in Node by `checks.py`) |
| `build_model.py` | Writes `whoop_model.xlsx`, every number a live formula |
| `checks.py` | Independent recompute (bisection), JS and Excel comparison, robustness, fills the Check figures tab |
| `charts.py` | Fills the generated tables and the peer chart in `whoop.html` |
| `build-spec.md` | Tableau Public workbook: sheets, fields, titles, colours |
| `calculated-fields.md` | Tableau calculated fields |
| `data/` | Clean CSVs for Tableau and download |

Run order: `python3 whoop.py && python3 build_model.py && python3 checks.py && python3 charts.py <n checks>`

## Sources (APA 7th)

* WHOOP. (2026a, March 31). *WHOOP raises $575 million at $10.1 billion valuation to advance global health platform* [Press release]. Business Wire. https://www.businesswire.com/news/home/20260331399622/en/
* WHOOP. (2026b, July 8). *WHOOP names Dirk-Jan "DJ" van Hameren Chief Marketing Officer as member base surpasses 3 million* [Press release]. Business Wire. https://www.businesswire.com/news/home/20260708877245/en/
* WHOOP. (2026c). *Memberships built around you*. Retrieved December 16, 2026, from https://whoop.com/us/en/membership/
* Nguyen, K. P. (2026, March 31). *Whoop raises $575 million at $10.1 billion valuation, reports 103% growth*. Yahoo Finance.
* Peloton Interactive, Inc. (2025). *Q4 fiscal 2025 shareholder letter* [Exhibit 99.1 to Form 8-K]. SEC.
* Peloton Interactive, Inc. (2026, May 7). *Peloton announces Q3 FY2026 financial results* [Press release].
* Garmin Ltd. (2026a, February 18). *Garmin announces fourth quarter and fiscal year 2025 results* [Press release].
* Garmin Ltd. (2026b). *Form 10-Q for the quarter ended March 28, 2026*. SEC.
* GuruFocus. (2026, March 31). *Garmin Ltd (GRMN) shares up 1.87% on Mar 31*.
* Motley Fool. (2026, April 18). *Peloton Interactive: Bargain of the year or value trap in 2026?*
* Jin, B. (2025, October 14). *Smart ring maker Oura raises $900M from Fidelity*. TechCrunch.

Full links are in the References section of `whoop.html`. Retrieved 16 December 2026.
