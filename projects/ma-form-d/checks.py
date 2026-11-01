"""Independent reconciliation of every headline number for the Form D project.

    python3 build.py && python3 checks.py

Recomputes the figures straight from data/raw_ma_form_d_filings.csv with its own
amendment linking (walking forward from each new notice, where build.py walks back
from each amendment), then compares them with data/fact_offerings.csv, the table
Power BI reads. Writes the checked values into the Check figures tab of
ma_form_d_model.xlsx, so the Excel formulas can be compared too. Ends with
"All checks tie." or exits with an error.
"""
from pathlib import Path
import sys
import pandas as pd

HERE = Path(__file__).resolve().parent
fails = []
results = {}

LIFE = {"Biotechnology", "Pharmaceuticals", "Other Health Care", "Hospitals and Physicians", "Health Insurance"}
TECH = {"Other Technology", "Computers", "Telecommunications"}
ENERGY = {"Other Energy", "Energy Conservation", "Electric Utilities", "Environmental Services", "Oil and Gas"}


def check(label, ours, theirs, tol=0.05):
    ok = abs(float(ours) - float(theirs)) <= tol
    if not ok:
        fails.append(label)
    results[label] = ours
    print(f"{'OK  ' if ok else 'FAIL'} {label:<62} python={ours:<14,.1f} model={theirs:,.1f}")


# ---------------------------------------------------------------- independent path from the raw filings
raw = pd.read_csv(HERE / "data/raw_ma_form_d_filings.csv", dtype=str, keep_default_na=False)
months = {m: i for i, m in enumerate(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}


def to_date(s):
    if "-" in s[:3]:                       # 31-MAR-2025
        d, m, y = s.split("-")
        return pd.Timestamp(int(y), months[m], int(d))
    return pd.Timestamp(s[:10])            # 2019-11-20 09:24:09


raw["d"] = raw["filed"].map(to_date)
raw["grp"] = raw["industry"].map(lambda i: "Life sciences" if i in LIFE else "Technology" if i in TECH
                                 else "Energy and climate" if i in ENERGY else None)
s = raw[(raw["pooled"] != "true") & raw["grp"].notna()]
children = {}
for r in s.itertuples():
    if r.type == "D/A" and r.prev:
        children.setdefault(r.prev, []).append(r)

rows = []
for r in s[s["type"] == "D"].itertuples():
    chain, stack = [r], [r.acc]
    while stack:                           # every filing that descends from this notice
        for c in children.get(stack.pop(), []):
            chain.append(c)
            stack.append(c.acc)
    last = max(chain, key=lambda x: (x.d, x.acc))
    rows.append({"id": r.acc, "date": r.d, "grp": r.grp, "biz": r.bizcomb == "true",
                 "sold": float(last.sold or 0)})
off = pd.DataFrame(rows)
off = off[(off["date"] >= "2019-01-01") & (off["date"] <= "2026-09-30")]
off["year"], off["month"] = off["date"].dt.year, off["date"].dt.month
core = off[~off["biz"]]

# ---------------------------------------------------------------- the model Power BI reads
fact = pd.read_csv(HERE / "data/fact_offerings.csv")
ind = pd.read_csv(HERE / "data/dim_industry.csv")
fact = fact.merge(ind, on="industry", how="left")
fact["d"] = pd.to_datetime(fact["first_filed_date"])
fact["year"], fact["month"] = fact["d"].dt.year, fact["d"].dt.month
fcore = fact[fact["is_business_combination"] == 0]
assert fact["industry_group"].notna().all(), "industry missing from dim_industry"
assert fact["offering_id"].is_unique

print("== Totals")
check("Offerings in scope (all)", len(off), len(fact), 0)
check("Offerings excluding business combinations", len(core), len(fcore), 0)
check("Capital raised excl. business combinations ($M)", core.sold.sum() / 1e6, fcore.amount_sold_usd.sum() / 1e6)
check("Business combinations left out ($M)", off[off.biz].sold.sum() / 1e6,
      fact[fact.is_business_combination == 1].amount_sold_usd.sum() / 1e6)

print("\n== By year")
for y in range(2019, 2027):
    check(f"Capital raised {y} ($M)", core[core.year == y].sold.sum() / 1e6,
          fcore[fcore.year == y].amount_sold_usd.sum() / 1e6)
    check(f"Offerings {y}", (core.year == y).sum(), (fcore.year == y).sum(), 0)

print("\n== By group and year")
for g in ["Life sciences", "Technology", "Energy and climate"]:
    for y in range(2019, 2027):
        a, b = core[(core.grp == g) & (core.year == y)], fcore[(fcore.industry_group == g) & (fcore.year == y)]
        check(f"{g}, {y} ($M)", a.sold.sum() / 1e6, b.amount_sold_usd.sum() / 1e6)
        if len(a) < 10:
            print(f"     small sample: {g} {y} has {len(a)} offerings")

print("\n== Like for like: January to September")
for g in ["Life sciences", "Technology"]:
    for y in [2021, 2025, 2026]:
        a = core[(core.grp == g) & (core.year == y) & (core.month <= 9)]
        b = fcore[(fcore.industry_group == g) & (fcore.year == y) & (fcore.month <= 9)]
        check(f"{g}, Jan to Sep {y} ($M)", a.sold.sum() / 1e6, b.amount_sold_usd.sum() / 1e6)

print("\n== Large offerings and medians")
big = lambda d, col: (d[col] >= 1e8)
check("Technology offerings of $100M or more, 2026",
      (big(core, "sold") & (core.grp == "Technology") & (core.year == 2026)).sum(),
      (big(fcore, "amount_sold_usd") & (fcore.industry_group == "Technology") & (fcore.year == 2026)).sum(), 0)
for y in range(2019, 2026):
    n = (big(core, "sold") & (core.grp == "Technology") & (core.year == y)).sum()
    print(f"     Technology offerings of $100M or more, {y}: {n}")
for g in ["Life sciences", "Technology"]:
    check(f"Median offering, {g}, 2019 to 2026 ($M)", core[core.grp == g].sold.median() / 1e6,
          fcore[fcore.industry_group == g].amount_sold_usd.median() / 1e6, 0.0005)
t26 = core[(core.grp == "Technology") & (core.year == 2026)].sold.sort_values(ascending=False)
print(f"     Two largest 2026 technology offerings: {t26.iloc[:2].sum() / 1e6:,.1f}M of {t26.sum() / 1e6:,.1f}M "
      f"({t26.iloc[:2].sum() / t26.sum():.0%})")
c21, c25 = core[core.year == 2021], core[core.year == 2025]
print(f"     2021 to 2025: capital {c25.sold.sum() / c21.sold.sum() - 1:+.0%}, offerings {len(c25) / len(c21) - 1:+.0%}")
l21, l25 = core[(core.year == 2021) & (core.grp == "Life sciences")], core[(core.year == 2025) & (core.grp == "Life sciences")]
print(f"     Life sciences 2021 to 2025: capital {l25.sold.sum() / l21.sold.sum() - 1:+.0%}")

# ---------------------------------------------------------------- write checked values into the Excel tab
try:
    from openpyxl import load_workbook
    wb = load_workbook(HERE / "ma_form_d_model.xlsx")
    ws = wb["Check figures"]
    for row in ws.iter_rows(min_row=5):
        label = row[0].value
        if label in results:
            row[2].value = round(float(results[label]), 1)
    wb.save(HERE / "ma_form_d_model.xlsx")
except Exception as e:  # the checks above still stand without the Excel file
    print(f"(Excel tab not updated: {e})")

print("\nAll checks tie." if not fails else f"\n{len(fails)} checks failed: {fails}")
sys.exit(1 if fails else 0)
