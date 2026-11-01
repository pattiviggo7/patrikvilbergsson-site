"""Turn the raw Massachusetts Form D filings into a star schema for Power BI.

    python3 build.py

Reads  data/raw_ma_form_d_filings.csv  (one row per Form D or D/A filing, from fetch_form_d.py)
Writes data/fact_offerings.csv         one row per offering (a new notice and its amendments)
       data/dim_issuer.csv             one row per issuer (SEC CIK)
       data/dim_industry.csv           SEC industry group and the three groups used here
       data/dim_date.csv               calendar table, 2019 to 2026
       ma_form_d_model.xlsx            the same tables plus a Check figures tab (Excel formulas)

Scope rules (all documented on the project page):
  * Issuer's principal place of business in Massachusetts (SEC primary issuer address).
  * Operating companies only: pooled investment funds are dropped.
  * Industry groups in life sciences, technology, or energy and climate.
  * One offering = one new notice (type D) filed 2019-01-01 to 2026-09-30. Amendments (D/A)
    are linked to it through PREVIOUSACCESSIONNUMBER, and the offering takes the amount sold
    and investor count from its latest filing.
  * Amendments whose original notice was filed before 2019 are left out.
"""
from pathlib import Path
import pandas as pd

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
SNAPSHOT = pd.Timestamp("2026-09-30")

GROUPS = {
    "Biotechnology": "Life sciences", "Pharmaceuticals": "Life sciences", "Other Health Care": "Life sciences",
    "Hospitals and Physicians": "Life sciences", "Health Insurance": "Life sciences",
    "Other Technology": "Technology", "Computers": "Technology", "Telecommunications": "Technology",
    "Other Energy": "Energy and climate", "Energy Conservation": "Energy and climate",
    "Electric Utilities": "Energy and climate", "Environmental Services": "Energy and climate",
    "Oil and Gas": "Energy and climate",
}
GROUP_ORDER = {"Life sciences": 1, "Technology": 2, "Energy and climate": 3}


def parse_filed(s):
    """FILING_DATE comes as 31-MAR-2025 in most quarters and 2019-11-20 09:24:09 in a few."""
    a = pd.to_datetime(s, format="%d-%b-%Y", errors="coerce")
    b = pd.to_datetime(s.str[:10], format="%Y-%m-%d", errors="coerce")
    return a.fillna(b)


def load_scope():
    raw = pd.read_csv(DATA / "raw_ma_form_d_filings.csv", dtype=str, keep_default_na=False)
    raw["filed_date"] = parse_filed(raw["filed"])
    assert raw["filed_date"].notna().all(), "unparsed filing dates"
    raw["industry_group"] = raw["industry"].map(GROUPS)
    scope = raw[(raw["pooled"] != "true") & raw["industry_group"].notna()].copy()
    for c in ["sold", "investors"]:
        scope[c] = pd.to_numeric(scope[c], errors="coerce")
    return raw, scope


def link_amendments(scope):
    """Follow each amendment back to the filing that started the offering."""
    by_acc = dict(zip(scope["acc"], scope.index))
    roots = []
    for i in scope.index:
        j, hops = i, 0
        while scope.at[j, "type"] == "D/A" and scope.at[j, "prev"] in by_acc and hops < 50:
            j, hops = by_acc[scope.at[j, "prev"]], hops + 1
        roots.append(scope.at[j, "acc"])
    scope["offering_id"] = roots
    return scope


def main():
    raw, scope = load_scope()
    scope = link_amendments(scope)
    new = scope[scope["type"] == "D"].set_index("acc")
    latest = scope.sort_values(["filed_date", "acc"]).groupby("offering_id").tail(1).set_index("offering_id")
    n_filings = scope.groupby("offering_id").size()

    fact = pd.DataFrame({
        "offering_id": new.index,
        "cik": new["cik"].astype(int).values,
        "industry": new["industry"].values,
        "first_filed_date": new["filed_date"].dt.date.values,
        "latest_filed_date": latest.loc[new.index, "filed_date"].dt.date.values,
        "filings": n_filings.loc[new.index].values,
        "amount_sold_usd": latest.loc[new.index, "sold"].fillna(0).astype("int64").values,
        "offering_amount_usd": pd.to_numeric(latest.loc[new.index, "offAmt"], errors="coerce").values,
        "investors": latest.loc[new.index, "investors"].fillna(0).astype(int).values,
        "is_equity": (new["eq"] == "true").astype(int).values,
        "is_debt": (new["debt"] == "true").astype(int).values,
        "is_business_combination": (new["bizcomb"] == "true").astype(int).values,
        "exemptions": new["exempt"].values,
    })
    fact = fact[(pd.to_datetime(fact["first_filed_date"]) >= "2019-01-01")
                & (pd.to_datetime(fact["first_filed_date"]) <= SNAPSHOT)]
    fact = fact.sort_values(["first_filed_date", "offering_id"]).reset_index(drop=True)
    fact["offering_amount_usd"] = fact["offering_amount_usd"].astype("Int64")  # blank = "Indefinite"

    issuers = (scope.sort_values("filed_date").groupby("cik").tail(1)
               .assign(cik=lambda d: d["cik"].astype(int))
               .loc[:, ["cik", "name", "city", "etype", "inc_year", "inc_choice"]]
               .rename(columns={"name": "issuer_name", "etype": "entity_type"}))
    issuers["city"] = issuers["city"].str.title()
    issuers["year_incorporated"] = pd.to_numeric(issuers["inc_year"], errors="coerce").astype("Int64")
    issuers = issuers.drop(columns=["inc_year", "inc_choice"])
    issuers = issuers[issuers["cik"].isin(fact["cik"])].sort_values("cik")

    industry = pd.DataFrame({"industry": list(GROUPS), "industry_group": list(GROUPS.values())})
    industry["group_order"] = industry["industry_group"].map(GROUP_ORDER)

    dates = pd.DataFrame({"date": pd.date_range("2019-01-01", "2026-12-31")})
    dates["year"] = dates["date"].dt.year
    dates["quarter"] = "Q" + dates["date"].dt.quarter.astype(str)
    dates["month"] = dates["date"].dt.month
    dates["month_name"] = dates["date"].dt.strftime("%b")
    dates["in_jan_to_sep"] = (dates["month"] <= 9).astype(int)
    dates["date"] = dates["date"].dt.date

    fact.to_csv(DATA / "fact_offerings.csv", index=False)
    issuers.to_csv(DATA / "dim_issuer.csv", index=False)
    industry.to_csv(DATA / "dim_industry.csv", index=False)
    dates.to_csv(DATA / "dim_date.csv", index=False)
    write_excel(fact, issuers, industry, dates)

    dropped = scope[(scope["type"] == "D/A") & ~scope["offering_id"].isin(new.index)]
    print(f"Raw Massachusetts filings: {len(raw):,}")
    print(f"In scope (operating companies, three industry groups): {len(scope):,} filings")
    print(f"Offerings (new notices 2019 to Sep 2026): {len(fact):,}; amendments linked: "
          f"{int((fact['filings'] - 1).sum()):,}; amendments to pre 2019 notices left out: {len(dropped):,}")
    print(f"Issuers: {len(issuers):,}")


def write_excel(fact, issuers, industry, dates):
    """Excel version of the model with a Check figures tab that recalculates the headline numbers."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.table import Table, TableStyleInfo

    wb = Workbook()
    wb.remove(wb.active)
    f = fact.copy()
    f["industry_group"] = f["industry"].map(GROUPS)  # helper column so SUMIFS needs no lookup
    f["year"] = pd.to_datetime(f["first_filed_date"]).dt.year
    f["month"] = pd.to_datetime(f["first_filed_date"]).dt.month
    sheets = {"fact_offerings": "Offerings", "dim_issuer": "Issuers", "dim_industry": "Industries", "dim_date": "Dates"}
    for name, df in [("fact_offerings", f), ("dim_issuer", issuers), ("dim_industry", industry), ("dim_date", dates)]:
        ws = wb.create_sheet(sheets[name])  # sheet names differ from table names so Power Query lists clean table names
        ws.append(list(df.columns))
        for row in df.itertuples(index=False):
            ws.append([None if pd.isna(v) else (v.item() if hasattr(v, "item") else v) for v in row])
        ref = f"A1:{get_column_letter(df.shape[1])}{len(df) + 1}"
        t = Table(displayName=name, ref=ref)
        t.tableStyleInfo = TableStyleInfo(name="TableStyleLight9", showRowStripes=True)
        ws.add_table(t)
        for i, c in enumerate(df.columns, 1):
            ws.column_dimensions[get_column_letter(i)].width = max(12, min(40, len(c) + 4))
            if "date" in c:  # real Excel dates, so Power BI types them as dates
                for cell in ws.iter_cols(min_col=i, max_col=i, min_row=2):
                    for x in cell:
                        x.number_format = "yyyy-mm-dd"
        ws.freeze_panes = "A2"

    ws = wb.create_sheet("Check figures", 0)
    bold, head = Font(bold=True), PatternFill("solid", fgColor="E8EEF5")
    ws.append(["Check figures: Massachusetts Form D offerings (SEC public data)"])
    ws["A1"].font = Font(bold=True, size=14)
    ws.append(["Every number below is an Excel formula over the fact_offerings table. "
               "Each one must equal the Power BI card and the checks.py output."])
    ws.append([])
    ws.append(["Check", "Excel formula result", "checks.py value", "Ties?"])
    for c in ws[4]:
        c.font, c.fill = bold, head
    X = "fact_offerings[is_business_combination],0"
    checks = [
        ("Offerings in scope (all)", "=ROWS(fact_offerings[offering_id])"),
        ("Offerings excluding business combinations", f"=COUNTIFS({X})"),
        ("Capital raised excl. business combinations ($M)", f"=SUMIFS(fact_offerings[amount_sold_usd],{X})/1e6"),
        ("Business combinations left out ($M)", "=SUMIFS(fact_offerings[amount_sold_usd],fact_offerings[is_business_combination],1)/1e6"),
    ]
    for y in [2021, 2025]:
        checks.append((f"Capital raised {y} ($M)",
                       f"=SUMIFS(fact_offerings[amount_sold_usd],{X},fact_offerings[year],{y})/1e6"))
        checks.append((f"Offerings {y}", f"=COUNTIFS({X},fact_offerings[year],{y})"))
    for g in ["Life sciences", "Technology"]:
        for y in [2021, 2025, 2026]:
            checks.append((f"{g}, Jan to Sep {y} ($M)",
                           f'=SUMIFS(fact_offerings[amount_sold_usd],{X},fact_offerings[industry_group],"{g}",'
                           f'fact_offerings[year],{y},fact_offerings[month],"<=9")/1e6'))
    checks.append(("Technology offerings of $100M or more, 2026",
                   f'=COUNTIFS({X},fact_offerings[industry_group],"Technology",fact_offerings[year],2026,'
                   'fact_offerings[amount_sold_usd],">=100000000")'))
    for label, formula in checks:
        r = ws.max_row + 1
        ws.append([label, formula, None, f'=IF(C{r}="","",IF(ABS(B{r}-C{r})<0.05,"Ties","CHECK"))'])
        ws[f"B{r}"].number_format = "#,##0.0"
        ws[f"C{r}"].number_format = "#,##0.0"
    ws.column_dimensions["A"].width = 52
    for col in "BCD":
        ws.column_dimensions[col].width = 20
    wb.save(HERE / "ma_form_d_model.xlsx")


if __name__ == "__main__":
    main()
