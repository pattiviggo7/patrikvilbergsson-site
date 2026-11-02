"""Build the HubSpot deep dive tables from public SEC filings.

    python3 build.py

Inputs (committed, public data):
  data/raw_xbrl_facts.csv  one row per reported fact, from the SEC XBRL companyfacts API
                           (https://data.sec.gov/api/xbrl/companyfacts/CIK0001404655.json),
                           retrieved 1 November 2026. Where a figure was reported more than once,
                           the most recently filed value is kept, so restatements win.
  data/kpi_10k.csv         Customers, Average Subscription Revenue per Customer and the retention
                           rate, copied from the Key Business Metrics table of each Form 10-K.
                           Each year uses the latest 10-K that reports it.

Outputs:
  data/annual.csv          one row per fiscal year, 2013 to 2025, every figure the page uses
  data/half_year.csv       January to June 2025 and 2026, income statement only
  extracts/*.csv           the long tables the Tableau workbook reads

Free cash flow follows the usual SaaS definition: cash from operations minus purchases of
property and equipment minus capitalised software development costs.
"""
from pathlib import Path
import pandas as pd

HERE = Path(__file__).resolve().parent
DATA, EXT = HERE / "data", HERE / "extracts"
FIRST, LAST = 2013, 2025

raw = pd.read_csv(DATA / "raw_xbrl_facts.csv", dtype={"period_start": str, "period_end": str})
raw["period_start"] = raw["period_start"].fillna("")


def annual(key):
    """Full calendar year flows (HubSpot's fiscal year is the calendar year)."""
    r = raw[(raw.key == key) & raw.period_start.str.endswith("-01-01") & raw.period_end.str.endswith("-12-31")
            & (raw.period_start.str[:4] == raw.period_end.str[:4])]
    return r.set_index(r.period_end.str[:4].astype(int))["value"]


def year_end(key):
    r = raw[(raw.key == key) & (raw.period_start == "") & raw.period_end.str.endswith("-12-31")]
    return r.set_index(r.period_end.str[:4].astype(int))["value"]


def quarter(key, start, end):
    r = raw[(raw.key == key) & (raw.period_start == start) & (raw.period_end == end)]
    return float(r["value"].iloc[0]) if len(r) else float("nan")


years = pd.Index(range(FIRST, LAST + 1), name="year")
a = pd.DataFrame(index=years)
# Revenue moved to the ASC 606 tag in 2018; both tags agree for 2016 and 2017.
a["revenue"] = annual("rev2").combine_first(annual("rev1"))
a["subscription_revenue"] = annual("sub_rev")
a["gross_profit"] = annual("gp")
a["sales_marketing"] = annual("sm")
a["research_development"] = annual("rd")
a["general_admin"] = annual("ga")
a["operating_income"] = annual("oi")
a["net_income"] = annual("ni")
# Operating cash flow used the "continuing operations" tag until 2017.
a["cash_from_operations"] = annual("cfo").combine_first(annual("cfo_cont"))
a["capex"] = annual("capex")
a["capitalised_software"] = annual("capsw")
a["stock_based_comp"] = annual("sbc")
a["share_buybacks"] = annual("buyback").reindex(years).fillna(0)
a["cash"] = year_end("cash")
a["shares_outstanding"] = year_end("shares_out")
a["shares_basic_weighted"] = annual("shares_basic")
a = a.reindex(years)

a["free_cash_flow"] = a.cash_from_operations - a.capex - a.capitalised_software
a["fcf_after_sbc"] = a.free_cash_flow - a.stock_based_comp
a["revenue_growth"] = a.revenue.pct_change()
for col, name in [("gross_profit", "gross_margin"), ("operating_income", "operating_margin"),
                  ("free_cash_flow", "fcf_margin"), ("fcf_after_sbc", "fcf_after_sbc_margin"),
                  ("stock_based_comp", "sbc_pct_revenue"), ("sales_marketing", "sm_pct_revenue"),
                  ("research_development", "rd_pct_revenue"), ("general_admin", "ga_pct_revenue")]:
    a[name] = a[col] / a.revenue
a["operating_margin_after_sbc_addback"] = (a.operating_income + a.stock_based_comp) / a.revenue
a["rule_of_40"] = a.revenue_growth + a.fcf_margin
a["rule_of_40_after_sbc"] = a.revenue_growth + a.fcf_after_sbc_margin
a["share_count_growth"] = a.shares_outstanding.pct_change()

k = pd.read_csv(DATA / "kpi_10k.csv").set_index("year")
a = a.join(k[["customers", "avg_subscription_revenue_per_customer_usd", "net_revenue_retention_pct",
              "retention_metric"]])
a["customer_growth"] = a.customers.pct_change()
a["arpc_growth"] = a.avg_subscription_revenue_per_customer_usd.pct_change()
# HubSpot defines revenue per customer on average customers in the year, so rebuilding
# subscription revenue as average customers x revenue per customer should land close to
# reported revenue. checks.py tests that.
a["avg_customers"] = (a.customers + a.customers.shift()) / 2
a["implied_subscription_revenue"] = a.avg_customers * a.avg_subscription_revenue_per_customer_usd

DATA.mkdir(exist_ok=True)
a.reset_index().to_csv(DATA / "annual.csv", index=False, float_format="%.6f")

# ------------------------------------------------------------------ first half, 2025 v 2026
h = []
for y in (2025, 2026):
    q1, q2 = (f"{y}-01-01", f"{y}-03-31"), (f"{y}-04-01", f"{y}-06-30")
    row = {"period": f"H1 {y}"}
    for key, name in [("rev2", "revenue"), ("gp", "gross_profit"), ("oi", "operating_income"),
                      ("ni", "net_income"), ("sm", "sales_marketing"), ("rd", "research_development"),
                      ("ga", "general_admin")]:
        row[name] = quarter(key, *q1) + quarter(key, *q2)
    h.append(row)
half = pd.DataFrame(h)
half["operating_margin"] = half.operating_income / half.revenue
half.to_csv(DATA / "half_year.csv", index=False, float_format="%.6f")

# ------------------------------------------------------------------ Tableau extracts
EXT.mkdir(exist_ok=True)
k_years = range(2020, LAST + 1)   # 2019 onward share one customer definition
growth = []
for y in k_years:
    for driver, col, order in [("Revenue", "revenue_growth", 1), ("Customers", "customer_growth", 2),
                               ("Revenue per customer", "arpc_growth", 3)]:
        growth.append({"year": y, "driver": driver, "driver_order": order, "growth": a.at[y, col]})
pd.DataFrame(growth).to_csv(EXT / "growth_drivers.csv", index=False, float_format="%.6f")

ret = a.loc[2017:LAST, ["net_revenue_retention_pct", "retention_metric", "customers",
                        "avg_subscription_revenue_per_customer_usd"]].reset_index()
ret["net_revenue_retention"] = ret.net_revenue_retention_pct / 100
ret.drop(columns="net_revenue_retention_pct").to_csv(EXT / "retention.csv", index=False, float_format="%.6f")

m = []
for y in range(2016, LAST + 1):   # free cash flow turns positive in 2017; 2016 shows the turn
    for basis, fcf_col, op_col in [("Stock pay counted", "fcf_after_sbc_margin", "operating_margin"),
                                   ("Stock pay ignored", "fcf_margin", "operating_margin_after_sbc_addback")]:
        m.append({"year": y, "basis": basis, "metric": "Free cash flow margin", "margin": a.at[y, fcf_col]})
        m.append({"year": y, "basis": basis, "metric": "Operating margin", "margin": a.at[y, op_col]})
pd.DataFrame(m).to_csv(EXT / "margins.csv", index=False, float_format="%.6f")

c = []
for y in range(2016, LAST + 1):
    for line, col, order in [("Sales and marketing", "sm_pct_revenue", 1),
                             ("Research and development", "rd_pct_revenue", 2),
                             ("General and administrative", "ga_pct_revenue", 3),
                             ("Stock based pay", "sbc_pct_revenue", 4)]:
        c.append({"year": y, "cost_line": line, "line_order": order, "pct_of_revenue": a.at[y, col]})
pd.DataFrame(c).to_csv(EXT / "cost_lines.csv", index=False, float_format="%.6f")

L, P_ = a.loc[LAST], a.loc[LAST - 1]
kp = [
    (1, "Revenue 2025", L.revenue / 1e6, f"${L.revenue / 1e9:,.2f}B ({L.revenue_growth:+.1%})", f"{L.revenue_growth:+.1%} on 2024"),
    (2, "Customers", L.customers, f"{L.customers:,.0f} ({L.customer_growth:+.1%})", f"{L.customer_growth:+.1%} on 2024"),
    (3, "Revenue per customer", L.avg_subscription_revenue_per_customer_usd,
     f"${L.avg_subscription_revenue_per_customer_usd:,.0f} ({L.arpc_growth:+.1%})", f"{L.arpc_growth:+.1%} on 2024"),
    (4, "Free cash flow margin", L.fcf_margin, f"{L.fcf_margin:.1%} (${L.free_cash_flow / 1e6:,.0f}M)", f"${L.free_cash_flow / 1e6:,.0f}M"),
    (5, "FCF margin after stock pay", L.fcf_after_sbc_margin, f"{L.fcf_after_sbc_margin:.1%} (${L.fcf_after_sbc / 1e6:,.0f}M)",
     f"stock pay ${L.stock_based_comp / 1e6:,.0f}M"),
]
pd.DataFrame(kp, columns=["kpi_order", "kpi", "value", "display", "detail"]).to_csv(
    EXT / "kpi.csv", index=False, float_format="%.6f")

print(a.loc[2017:, ["revenue", "revenue_growth", "customers", "customer_growth", "arpc_growth",
                    "fcf_margin", "fcf_after_sbc_margin", "operating_margin"]].round(3).to_string())
print(half.round(3).to_string())
