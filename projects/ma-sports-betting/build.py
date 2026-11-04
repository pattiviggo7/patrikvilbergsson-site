"""Build the Massachusetts sports betting tables from the Gaming Commission's operator reports.

    python3 build.py

Input (committed, public data):
  data/raw_mgc_sports_wagering.csv  one row per operator and month, as printed in the
      Massachusetts Gaming Commission's "Sports Wagering Revenue Report" PDF for each licensee
      (reports updated 20 October 2026, data to September 2026). Text was extracted from the
      PDFs with pdf.js in a browser on 3 November 2026 and kept exactly as printed, typos included.
  data/mgc_report_totals.psv        the TOTAL line printed at the bottom of each operator's report.

Corrections made here, each one visible in data/corrections.csv:
  * Month labels the reports misprint: "July 2027" (should be July 2026, it sits between
    June and August 2026), "May 2023" in Caesars' report between April and June 2024 (May 2024),
    "Fabruary 2026" in theScore Bet's report (February 2026, missed by the text parser) and
    "Augustus 2025" in Plainridge Park's report (read correctly as August 2025).
  * MGM Springfield, April 2025: win printed as "-" (a losing month carried over), so the parser
    skipped it; added with win, taxable revenue and tax of zero.
After the corrections every operator's months add up exactly to the TOTAL line in its report
(checks.py tests this).

Outputs:
  data/monthly.csv     one row per operator and month, with operator group and hold
  extracts/*.csv       the tables the Tableau workbook reads
"""
from pathlib import Path
import pandas as pd

HERE = Path(__file__).resolve().parent
DATA, EXT = HERE / "data", HERE / "extracts"
LAST = pd.Timestamp("2026-09-01")
GROUPS = {"DraftKings": "DraftKings", "FanDuel": "FanDuel", "Fanatics": "Fanatics", "BetMGM": "BetMGM"}
GROUP_ORDER = ["DraftKings", "FanDuel", "Fanatics", "BetMGM", "Other online"]

raw = pd.read_csv(DATA / "raw_mgc_sports_wagering.csv")
corr = []


def relabel(op, printed, fixed, handle=None, why=""):
    mask = (raw.operator == op) & (raw.month == printed)
    if handle is not None:
        mask &= raw.handle.round(2) == handle
    assert mask.sum() == 1, (op, printed)
    raw.loc[mask, "month"] = fixed
    corr.append({"operator": op, "printed": printed, "used": fixed, "reason": why})


for op in ["Fanatics", "FanDuel", "theScore Bet"]:
    relabel(op, "July 2027", "July 2026", why="year misprinted; row sits between June and August 2026")
relabel("Caesars", "May 2023", "May 2024", handle=20070448.98,
        why="year misprinted; row sits between April and June 2024")
raw.loc[len(raw)] = ["theScore Bet", 3, "February 2026", 18287160.92, 1693528.23, 1648455.47, 329689.09,
                     "printed as Fabruary 2026"]
corr.append({"operator": "theScore Bet", "printed": "Fabruary 2026", "used": "February 2026",
             "reason": "month misspelt, so the parser missed the row; values copied from the report"})
raw.loc[len(raw)] = ["MGM Springfield", 1, "April 2025", 1628538.30, 0.0, 0.0, 0.0,
                     "win printed as '-' (losing month carried over)"]
corr.append({"operator": "MGM Springfield", "printed": "April 2025", "used": "April 2025",
             "reason": "win printed as '-', so the parser missed the row; added with zero win and tax"})
corr.append({"operator": "Plainridge Park Casino", "printed": "Augustus 2025", "used": "August 2025",
             "reason": "month misspelt; read correctly by the parser"})
pd.DataFrame(corr).to_csv(DATA / "corrections.csv", index=False)

d = raw.copy()
d["date"] = pd.to_datetime(d.month, format="%B %Y")
assert not d.duplicated(["operator", "date"]).any()
d["channel"] = d.category.map({1: "Retail (casino sportsbooks)", 3: "Online"})
d["group"] = d.operator.map(GROUPS).fillna("Other online")
d.loc[d.category == 1, "group"] = "Retail"
d["year"], d["month_num"] = d.date.dt.year, d.date.dt.month
d["quarter"] = d.date.dt.to_period("Q").astype(str)
d["in_jan_to_sep"] = (d.month_num <= 9).astype(int)
d["hold"] = d.win / d.handle
d = d.sort_values(["category", "operator", "date"])
d[["operator", "category", "channel", "group", "date", "year", "quarter", "month_num", "in_jan_to_sep",
   "handle", "win", "taxable_agswr", "tax", "hold", "note"]].to_csv(DATA / "monthly.csv", index=False,
                                                                     date_format="%Y-%m-%d")

on = d[d.category == 3]
EXT.mkdir(exist_ok=True)

# 1. Quarterly share of online handle and of gross gaming revenue (win), by operator group.
q = on.groupby(["quarter", "group"])[["handle", "win"]].sum()
# Fill quarters before an operator launched with zero, so every line starts in 2023 Q1.
q = q.reindex(pd.MultiIndex.from_product([sorted(on.quarter.unique()), GROUP_ORDER],
                                         names=["quarter", "group"]), fill_value=0.0).reset_index()
tot = q.groupby("quarter")[["handle", "win"]].transform("sum")
q["handle_share"], q["win_share"] = q.handle / tot.handle, q.win / tot.win
q["group_order"] = q.group.map({g: i for i, g in enumerate(GROUP_ORDER, 1)})
q["quarter_start"] = pd.PeriodIndex(q.quarter, freq="Q").start_time
q.to_csv(EXT / "quarterly_share.csv", index=False, float_format="%.6f", date_format="%Y-%m-%d")

# 2. January to September share by operator, 2024 against 2026 (like for like: 2026 ends in September).
js = on[on.in_jan_to_sep == 1].groupby(["year", "operator"])[["handle", "win"]].sum()
js_share = js.handle / js.handle.groupby(level=0).transform("sum")
chg = (js_share.loc[2026] - js_share.loc[2024]).rename("share_change").reset_index()
chg["share_2024"] = chg.operator.map(js_share.loc[2024])
chg["share_2026"] = chg.operator.map(js_share.loc[2026])
chg["group"] = chg.operator.map(GROUPS).fillna("Other online")
chg = chg.sort_values("share_change", ascending=False)
chg.to_csv(EXT / "share_change.csv", index=False, float_format="%.6f")

# 3. Monthly online handle and win by calendar month, one line per year (seasonality and growth).
m = on.groupby(["year", "month_num"])[["handle", "win"]].sum().reset_index()
m["month_name"] = pd.to_datetime(m.month_num, format="%m").dt.strftime("%b")
m["year_label"] = m.year.astype(str)
m.to_csv(EXT / "monthly_market.csv", index=False, float_format="%.2f")

# 4. Hold (win as a share of handle) by operator, January to September 2026.
h = js.loc[2026].reset_index()
h["hold"] = h.win / h.handle
h["handle_share"] = h.handle / h.handle.sum()
h["group"] = h.operator.map(GROUPS).fillna("Other online")
h = h.sort_values("hold", ascending=False)
h.to_csv(EXT / "hold_2026.csv", index=False, float_format="%.6f")

# 5. KPI cards.
j26, j25 = on[(on.year == 2026)], on[(on.year == 2025) & (on.in_jan_to_sep == 1)]
dk = js_share.loc[2026]["DraftKings"]
fan = js_share.loc[2026]["Fanatics"]
kpi = pd.DataFrame([
    (1, "Online handle, Jan to Sep 2026", j26.handle.sum() / 1e9, f"${j26.handle.sum() / 1e9:,.2f}B",
     f"{j26.handle.sum() / j25.handle.sum() - 1:+.1%} on 2025"),
    (2, "Online revenue (win)", j26.win.sum() / 1e6, f"${j26.win.sum() / 1e6:,.0f}M",
     f"{j26.win.sum() / j25.win.sum() - 1:+.1%} on 2025"),
    (3, "DraftKings share of handle", dk, f"{dk:.1%}", f"{js_share.loc[2024]['DraftKings']:.1%} in 2024"),
    (4, "Fanatics share of handle", fan, f"{fan:.1%}", f"{js_share.loc[2024]['Fanatics']:.1%} in 2024"),
    (5, "State tax since launch", d.tax.sum() / 1e6, f"${d.tax.sum() / 1e6:,.0f}M", "all operators"),
], columns=["kpi_order", "kpi", "value", "display", "detail"])
kpi.to_csv(EXT / "kpi.csv", index=False, float_format="%.6f")

print(kpi[["kpi", "display", "detail"]].to_string(index=False))
print(chg.round(4).to_string(index=False))
print(h.round(4).to_string(index=False))
