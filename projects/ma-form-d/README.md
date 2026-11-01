# Massachusetts Private Capital in SEC Form D Filings (Power BI)

Public data: SEC Form D Data Sets, 2019 Q1 to 2026 Q3, retrieved 1 November 2026. No PitchBook or other licensed data.

```
python3 fetch_form_d.py   # data/raw_ma_form_d_filings.csv (needs access to sec.gov; set SEC_USER_AGENT)
python3 build.py          # data/fact_offerings.csv, dim_issuer.csv, dim_industry.csv, dim_date.csv and ma_form_d_model.xlsx
python3 checks.py         # independent rebuild from the raw filings; must end "All checks tie."
```

* `measures.dax` every DAX measure, one line comment each.
* `build-spec.md` every visual on the Power BI report.
* `ma_form_d_model.xlsx` the model as Excel tables plus a Check figures tab (SUMIFS and COUNTIFS) that reconciles to the report.
* `star-schema.svg` the data model diagram used on the project page.
