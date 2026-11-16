# How Long Until the Money Comes Back? (Power BI)

Fictional dataset, fixed seed (20261115), snapshot 30 September 2026. No PitchBook or other licensed data.

```
python3 generate.py   # data/companies.csv, investors.csv, rounds.csv, outcomes.csv (900 companies, 28 investors, 1,821 rounds)
python3 build.py      # data/model/*.csv star schema, expected DAX values, time_to_exit_model.xlsx
python3 checks.py     # independent rebuild of every headline number and the robustness checks; must end "All checks tie."
```

* `measures.dax` every DAX measure, one line comment each, including the survival measures (Kaplan Meier and Aalen Johansen with PRODUCTX and SUMX over a disconnected quarter table).
* `build-spec.md` every visual on the Power BI report, with expected values.
* `time_to_exit_model.xlsx` the model as Excel tables plus a Check figures tab (array formulas) that ties to `checks.py`.
* `star-schema.svg` the data model diagram used on the project page.
* `data/model/expected_cumulative_incidence.csv` what the survival measures should return for every quarter with no slicers.
