"""Builds the two published data files from the course database export.

The course database (customer_details, account_dim, holdings_current,
security_masterlist, pricing_daily_new) is not published: its customer table
holds the names and emails of real students. Point CLASS_DATA at a local copy.
Only the client's holdings (no name, no email) and daily adjusted prices for
the client's securities plus ED are written to data/.

Run: python3 build.py /path/to/class/data
"""
import sys
from pathlib import Path
import pandas as pd

HERE = Path(__file__).parent
CLASS_DATA = Path(sys.argv[1])
CLIENT = 128
CANDIDATE = "ED"  # Consolidated Edison, the suggested addition

acc = pd.read_csv(CLASS_DATA / "account_dim.csv")
hold = pd.read_csv(CLASS_DATA / "holdings_current.csv")
sec = pd.read_csv(CLASS_DATA / "security_masterlist.csv")
accounts = acc.loc[acc.client_id == CLIENT, ["account_id", "opt38_desc"]].rename(columns={"opt38_desc": "account_type"})

h = (hold[hold.account_id.isin(accounts.account_id)]
     .merge(accounts, on="account_id")
     .merge(sec[["ticker", "security_name", "sec_type", "major_asset_class", "minor_asset_class"]], on="ticker", how="left"))
h["major_asset_class"] = h.major_asset_class.str.replace("_", " ")
h = h.rename(columns={"date": "price_date", "value": "price"})
h["aum"] = (h.price * h.quantity).round(2)
cols = ["account_id", "account_type", "ticker", "security_name", "sec_type", "major_asset_class", "minor_asset_class", "price_date", "price", "quantity", "aum"]
h[cols].sort_values(["account_id", "aum"], ascending=[True, False]).to_csv(HERE / "data/holdings_snapshot.csv", index=False)

p = pd.read_csv(CLASS_DATA / "pricing_daily_new (1).csv", usecols=["date", "ticker", "value", "price_type"])
p = p[(p.price_type == "Adjusted") & p.ticker.isin(list(h.ticker.unique()) + [CANDIDATE])]
p = p.dropna(subset=["value"])
p = p[p.value > 0].drop_duplicates(["ticker", "date"])
p[["date", "ticker", "value"]].rename(columns={"value": "adj_price"}).sort_values(["ticker", "date"]).to_csv(HERE / "data/prices_daily.csv", index=False)
print(len(h), "holdings rows,", h.ticker.nunique(), "securities;", len(p), "price rows")
