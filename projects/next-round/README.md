# Is It Harder to Raise the Next Round? (SQL and Tableau)

Fictional dataset, fixed seed (20261101), snapshot 30 September 2026. No PitchBook or other licensed data.

```
python3 generate.py   # data/*.csv  (1,235 companies, 52 investors, 2,722 rounds)
python3 build_db.py   # venture.db (not committed) and extracts/*.csv for Tableau
python3 checks.py     # pandas reconciliation of every headline number; must end "All checks tie."
```

* `sql/00_schema.sql` star schema; `01` and `02` views; `03` to `09` extracts.
* `calculated-fields.md` Tableau calculated fields and expected values.
* `build-spec.md` every visual on the dashboard.
