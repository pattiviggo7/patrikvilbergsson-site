# Is It Harder to Raise the Next Round? (SQL and Tableau)

Fictional dataset, fixed seed (20261101), snapshot 30 September 2026. No PitchBook or other licensed data.

```
python3 generate.py   # data/*.csv  (1,235 companies, 52 investors, 2,722 rounds)
python3 build_db.py   # venture.db (not committed) and extracts/*.csv for Tableau
python3 checks.py     # pandas reconciliation of every headline number; must end "All checks tie."
python3 build_twb.py  # tableau/next-round.twbx, the ready Tableau workbook
python3 validate_twb.py <path to twb_2026.1.0.xsd>  # optional schema check, see the script
```

* `sql/00_schema.sql` star schema; `01` and `02` views; `03` to `09` extracts.
* `calculated-fields.md` Tableau calculated fields and expected values.
* `build-spec.md` every visual on the dashboard, and how to publish the ready workbook.
* `tableau/next-round.twbx` packaged Tableau workbook built from the spec.
