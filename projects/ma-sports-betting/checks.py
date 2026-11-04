"""Independent reconciliation and robustness checks for the Massachusetts sports betting project.

    python3 build.py && python3 checks.py

Part 1: every operator's months add up to the TOTAL line printed in its Gaming Commission report.
Part 2: every figure on the page and in the Tableau extracts, recomputed from the raw file with
        the csv module (its own month corrections, no pandas, no code shared with build.py).
Part 3: attacks on each finding.
Ends with "All checks tie." or exits with an error.
"""
from pathlib import Path
from collections import defaultdict
from datetime import datetime
import csv
import sys

HERE = Path(__file__).resolve().parent
fails = []


def check(label, ours, theirs, tol=1e-4):  # extracts store shares to 6 decimals
    ok = abs(float(ours) - float(theirs)) <= tol * max(1.0, abs(float(theirs)))
    if not ok:
        fails.append(label)
    print(f"{'OK  ' if ok else 'FAIL'} {label:<66} python={float(ours):<18,.4f} model={float(theirs):,.4f}")


def claim(label, ok, detail=""):
    if not ok:
        fails.append(label)
    print(f"{'OK  ' if ok else 'FAIL'} {label} {detail}")


# ------------------------------------------------------------------ read the raw file, own fixes
FIX = {("Fanatics", "July 2027"): "July 2026", ("FanDuel", "July 2027"): "July 2026",
       ("theScore Bet", "July 2027"): "July 2026"}
rows = []
with open(HERE / "data/raw_mgc_sports_wagering.csv", newline="") as fh:
    for r in csv.DictReader(fh):
        m = FIX.get((r["operator"], r["month"]), r["month"])
        if r["operator"] == "Caesars" and m == "May 2023" and r["handle"] == "20070448.98":
            m = "May 2024"
        rows.append({"op": r["operator"], "cat": int(r["category"]), "d": datetime.strptime(m, "%B %Y"),
                     "handle": float(r["handle"]), "win": float(r["win"]), "tax": float(r["tax"]),
                     "agswr": float(r["taxable_agswr"])})
rows.append({"op": "theScore Bet", "cat": 3, "d": datetime(2026, 2, 1), "handle": 18287160.92,
             "win": 1693528.23, "tax": 329689.09, "agswr": 1648455.47})
rows.append({"op": "MGM Springfield", "cat": 1, "d": datetime(2025, 4, 1), "handle": 1628538.30,
             "win": 0.0, "tax": 0.0, "agswr": 0.0})

print("== Part 1: months add up to each report's TOTAL line")
with open(HERE / "data/mgc_report_totals.psv") as fh:
    for t in csv.DictReader(fh, delimiter="|"):
        mine = [r for r in rows if r["op"] == t["operator"]]
        months = [r["d"] for r in mine]
        claim(f"{t['operator']}: no duplicate months", len(months) == len(set(months)), f"({len(months)} months)")
        for col, key in [("handle", "handle"), ("win", "win"), ("tax", "tax"), ("taxable_agswr", "agswr")]:
            check(f"{t['operator']}: {col} total", sum(r[key] for r in mine), float(t[col]), 1e-9)

# Every operator reports every month from its launch to September 2026, with no gaps.
for op in sorted({r["op"] for r in rows}):
    ds = sorted(r["d"] for r in rows if r["op"] == op)
    gaps = [(a, b) for a, b in zip(ds, ds[1:]) if (b.year - a.year) * 12 + b.month - a.month != 1]
    claim(f"{op}: continuous months {ds[0]:%b %Y} to {ds[-1]:%b %Y}", not gaps and ds[-1] == datetime(2026, 9, 1))

# ------------------------------------------------------------------ part 2: figures
online = [r for r in rows if r["cat"] == 3]


def sums(filter_fn, key):
    out = defaultdict(float)
    for r in online:
        if filter_fn(r):
            out[r["op"]] += r[key]
    return out


def jan_sep(year):
    return lambda r: r["d"].year == year and r["d"].month <= 9


print("\n== Part 2: headline figures")
h26, h25, h24 = (sums(jan_sep(y), "handle") for y in (2026, 2025, 2024))
w26, w25, w24 = (sums(jan_sep(y), "win") for y in (2026, 2025, 2024))
kpi = {r["kpi"]: float(r["value"]) for r in csv.DictReader(open(HERE / "extracts/kpi.csv"))}
check("Online handle Jan to Sep 2026 ($B)", sum(h26.values()) / 1e9, kpi["Online handle, Jan to Sep 2026"])
check("Online revenue (win) Jan to Sep 2026 ($M)", sum(w26.values()) / 1e6, kpi["Online revenue (win)"])
check("DraftKings share of handle, Jan to Sep 2026", h26["DraftKings"] / sum(h26.values()),
      kpi["DraftKings share of handle"])
check("Fanatics share of handle, Jan to Sep 2026", h26["Fanatics"] / sum(h26.values()),
      kpi["Fanatics share of handle"])
check("State tax since launch, all operators ($M)", sum(r["tax"] for r in rows) / 1e6, kpi["State tax since launch"])
g26 = sum(h26.values()) / sum(h25.values()) - 1
g25 = sum(h25.values()) / sum(h24.values()) - 1
print(f"     Handle growth, Jan to Sep: 2025 {g25:+.1%}, 2026 {g26:+.1%}; "
      f"revenue growth 2026 {sum(w26.values()) / sum(w25.values()) - 1:+.1%}")

for r in csv.DictReader(open(HERE / "extracts/share_change.csv")):
    op = r["operator"]
    s24, s26 = h24[op] / sum(h24.values()), h26[op] / sum(h26.values())
    check(f"Share change 2024 to 2026: {op} (points)", (s26 - s24) * 100, float(r["share_change"]) * 100)
for r in csv.DictReader(open(HERE / "extracts/hold_2026.csv")):
    check(f"Hold Jan to Sep 2026: {r['operator']} (%)", w26[r["operator"]] / h26[r["operator"]] * 100,
          float(r["hold"]) * 100)

for r in csv.DictReader(open(HERE / "extracts/monthly_market.csv")):
    y, mth = int(r["year"]), int(r["month_num"])
    check(f"Monthly online handle {y}-{mth:02d} ($M)",
          sum(x["handle"] for x in online if x["d"].year == y and x["d"].month == mth) / 1e6, float(r["handle"]) / 1e6)

GROUPS = {"DraftKings", "FanDuel", "Fanatics", "BetMGM"}
qh, qw = defaultdict(float), defaultdict(float)
for r in online:
    q = f"{r['d'].year}Q{(r['d'].month - 1) // 3 + 1}"
    g = r["op"] if r["op"] in GROUPS else "Other online"
    qh[(q, g)] += r["handle"]
    qw[(q, g)] += r["win"]
for r in csv.DictReader(open(HERE / "extracts/quarterly_share.csv")):
    q, g = r["quarter"], r["group"]
    tot_h = sum(v for (qq, _), v in qh.items() if qq == q)
    tot_w = sum(v for (qq, _), v in qw.items() if qq == q)
    check(f"Quarterly handle share {q} {g} (%)", qh[(q, g)] / tot_h * 100, float(r["handle_share"]) * 100)
    check(f"Quarterly win share {q} {g} (%)", qw[(q, g)] / tot_w * 100, float(r["win_share"]) * 100)

# ------------------------------------------------------------------ part 3: attack the findings
print("\n== Part 3: robustness")
dk_q = {q: qh[(q, "DraftKings")] / sum(v for (qq, _), v in qh.items() if qq == q) for q in {k[0] for k in qh}}
claim("DraftKings held between 48% and 57% of online handle in every quarter since launch",
      all(0.48 <= v <= 0.57 for v in dk_q.values()),
      f"(range {min(dk_q.values()):.1%} to {max(dk_q.values()):.1%})")
dk_w = {y: sums(jan_sep(y), "win")["DraftKings"] / sum(sums(jan_sep(y), "win").values()) for y in (2023, 2024, 2025, 2026)}
claim("Same picture on revenue: DraftKings took about half of online win every year (Jan to Sep)",
      all(0.45 <= v <= 0.56 for v in dk_w.values()), " ".join(f"{y}:{v:.1%}" for y, v in dk_w.items()))
gain = (h26["Fanatics"] / sum(h26.values()) - h24["Fanatics"] / sum(h24.values()))
loss = {op: h24[op] / sum(h24.values()) - h26[op] / sum(h26.values()) for op in ("FanDuel", "DraftKings", "theScore Bet")}
claim("FanDuel lost more share than DraftKings while Fanatics gained, 2024 to 2026 (Jan to Sep)",
      loss["FanDuel"] > loss["DraftKings"] and gain > 0.05,
      f"(Fanatics +{gain:.1%}; FanDuel -{loss['FanDuel']:.1%}, theScore -{loss['theScore Bet']:.1%}, "
      f"DraftKings -{loss['DraftKings']:.1%})")
h23 = sums(jan_sep(2023), "handle")
claim("Holds from 2023 too, not just from 2024 (Fanatics launched May 2023)",
      (h23["FanDuel"] / sum(h23.values()) - h26["FanDuel"] / sum(h26.values())) >
      (h23["DraftKings"] / sum(h23.values()) - h26["DraftKings"] / sum(h26.values())))
claim("Growth slowed sharply: Jan to Sep handle grew under 5% in 2026 after over 10% in 2025",
      g26 < 0.05 and g25 > 0.10, f"({g25:+.1%} then {g26:+.1%})")
for months in (6, 8):
    a = sum(r["handle"] for r in online if r["d"].year == 2026 and r["d"].month <= months)
    b = sum(r["handle"] for r in online if r["d"].year == 2025 and r["d"].month <= months)
    print(f"     Same test with January to month {months}: {a / b - 1:+.1%}")
hhi = sum((v / sum(h26.values()) * 100) ** 2 for v in h26.values())
claim("Market is highly concentrated: HHI on handle above 1,800 (2023 Merger Guidelines threshold)", hhi > 1800,
      f"(HHI {hhi:,.0f})")
retail = sum(r["handle"] for r in rows if r["cat"] == 1) / sum(r["handle"] for r in rows)
claim("Retail casino sportsbooks are under 3% of all handle, so the page looks at online only", retail < 0.03,
      f"({retail:.1%})")
print("NOTE Bally's launched in July 2024 and has under 1% share: shown, but no conclusion drawn from it.")
print("NOTE Monthly hold swings with game results (DraftKings ranged "
      f"{min(r['win'] / r['handle'] for r in online if r['op'] == 'DraftKings'):.1%} to "
      f"{max(r['win'] / r['handle'] for r in online if r['op'] == 'DraftKings'):.1%}), so hold is compared over nine months.")

print("\nAll checks tie." if not fails else f"\n{len(fails)} checks failed: {fails}")
sys.exit(1 if fails else 0)
