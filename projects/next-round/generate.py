"""Generate the fictional venture dataset for the "next round" project.

Everything here is invented. A fixed seed makes the CSVs reproducible:
    python3 generate.py
writes data/companies.csv, data/investors.csv, data/stages.csv and data/rounds.csv.

How it works: each company starts with a seed round, then is simulated month by
month until the snapshot date. Every month it can raise its next round, be
acquired, or shut down. The chance of raising depends on the stage, a company
quality score and the funding market of that calendar year, so cohorts that need
to raise in a cold market graduate less often.
"""
from pathlib import Path
import numpy as np
import pandas as pd

SEED = 20261101
SNAPSHOT = pd.Timestamp("2026-09-30")
rng = np.random.default_rng(SEED)
OUT = Path(__file__).resolve().parent / "data"
OUT.mkdir(exist_ok=True)

STAGES = [(1, "Seed"), (2, "Series A"), (3, "Series B"), (4, "Series C"), (5, "Series D+")]
# Monthly chance of raising the next round, for a company of average quality.
BASE_HAZARD = {1: 0.031, 2: 0.033, 3: 0.030, 4: 0.026}
# Funding market by calendar year (1.0 is a normal year).
MARKET = {2014: 0.95, 2015: 1.0, 2016: 0.95, 2017: 1.0, 2018: 1.05, 2019: 1.05,
          2020: 1.15, 2021: 1.65, 2022: 0.85, 2023: 0.55, 2024: 0.65, 2025: 0.78, 2026: 0.85}
# Round size multiplier by year (valuations rose into 2021, then reset).
SIZE = {2014: 0.80, 2015: 0.85, 2016: 0.90, 2017: 0.95, 2018: 1.00, 2019: 1.08,
        2020: 1.15, 2021: 1.55, 2022: 1.30, 2023: 1.05, 2024: 1.10, 2025: 1.15, 2026: 1.18}
MEDIAN_SIZE = {1: 2.8, 2: 11.0, 3: 28.0, 4: 55.0, 5: 100.0}  # $M in a normal year
SEEDS_PER_YEAR = {2014: 70, 2015: 80, 2016: 85, 2017: 95, 2018: 105, 2019: 110,
                  2020: 115, 2021: 175, 2022: 130, 2023: 95, 2024: 90, 2025: 85}
SECTORS = ["Fintech", "Cybersecurity", "Health IT", "Enterprise SaaS",
           "Climate Tech", "AI Infrastructure", "Consumer"]
SECTOR_P = [0.20, 0.14, 0.15, 0.20, 0.10, 0.09, 0.12]
REGIONS = ["Boston", "Bay Area", "New York", "Other US"]
REGION_P = [0.30, 0.30, 0.20, 0.20]

SYL_A = ["Ari", "Bel", "Cor", "Dax", "Eno", "Fen", "Gal", "Hal", "Ira", "Jun", "Kel", "Lum",
         "Mor", "Nov", "Ost", "Pel", "Quin", "Ros", "Sol", "Tor", "Ulm", "Ven", "Wex", "Zan"]
SYL_B = ["ora", "ex", "ium", "ly", "io", "ent", "ara", "on", "is", "um", "ix", "ova", "eta", "ar"]
SUFFIX = ["", " Labs", " AI", " Health", " Pay", " Systems", " Cloud", " Bio", " Data", ""]


def company_names(n):
    names = set()
    while len(names) < n:
        names.add(rng.choice(SYL_A) + rng.choice(SYL_B) + rng.choice(SUFFIX))
    return sorted(names)


def build_investors():
    first = ["Harbor", "Beacon", "Granite", "Charles", "Summit", "Northline", "Atlas", "Copper",
             "Lantern", "Meridian", "Pilot", "Sterling", "Juniper", "Ridge", "Tidewater", "Elm",
             "Foundry", "Keystone", "Orchard", "Quarry"]
    second = ["Ventures", "Capital", "Partners", "Growth", "Fund"]
    rows, names = [], set()
    types = (["Venture Capital"] * 30 + ["Corporate Venture"] * 8 +
             ["Angel Group"] * 6 + ["Growth Equity"] * 8)
    for i, t in enumerate(types, start=1):
        while True:
            nm = f"{rng.choice(first)} {rng.choice(second)}"
            if nm not in names:
                names.add(nm)
                break
        rows.append({"investor_id": f"I{i:03d}", "investor_name": nm, "investor_type": t,
                     "hq_region": rng.choice(REGIONS, p=REGION_P)})
    return pd.DataFrame(rows)


def pick_lead(inv, stage):
    pref = {1: {"Angel Group": 4, "Venture Capital": 3, "Corporate Venture": 0.5, "Growth Equity": 0},
            2: {"Angel Group": 0.3, "Venture Capital": 5, "Corporate Venture": 1, "Growth Equity": 0.2},
            3: {"Angel Group": 0, "Venture Capital": 4, "Corporate Venture": 1.5, "Growth Equity": 1.5},
            4: {"Angel Group": 0, "Venture Capital": 2.5, "Corporate Venture": 1.5, "Growth Equity": 3},
            5: {"Angel Group": 0, "Venture Capital": 1.5, "Corporate Venture": 1.5, "Growth Equity": 4}}[stage]
    w = inv["investor_type"].map(pref).to_numpy(dtype=float)
    return inv["investor_id"].iloc[rng.choice(len(inv), p=w / w.sum())]


def round_size(stage, year):
    return round(float(MEDIAN_SIZE[stage] * SIZE[year] * rng.lognormal(0, 0.45)), 2)


def month_index(ts):
    return ts.year * 12 + ts.month - 1


def from_index(i, day):
    y, m = divmod(i, 12)
    return pd.Timestamp(year=y, month=m + 1, day=1) + pd.Timedelta(days=int(day))


def main():
    inv = build_investors()
    seed_dates = []
    for y, n in SEEDS_PER_YEAR.items():
        start = pd.Timestamp(f"{y}-01-01")
        end = min(pd.Timestamp(f"{y}-12-31"), SNAPSHOT)
        days = rng.integers(0, (end - start).days + 1, n)
        seed_dates += [start + pd.Timedelta(days=int(d)) for d in days]
    seed_dates.sort()
    names = company_names(len(seed_dates))
    rng.shuffle(names)

    companies, rounds = [], []
    snap_i = month_index(SNAPSHOT)
    rid = 0
    for k, seed_dt in enumerate(seed_dates, start=1):
        cid = f"C{k:04d}"
        quality = float(rng.lognormal(-0.08, 0.4))
        founded = seed_dt.year - int(rng.choice([0, 1, 1, 2, 3]))
        stage, last_i, status, status_dt = 1, month_index(seed_dt), "Active", None
        last_post = None

        def add_round(stage_id, dt, deal_type="Equity"):
            nonlocal rid, last_post
            rid += 1
            amt = round_size(stage_id, dt.year)
            post = round(amt / rng.uniform(0.14, 0.26), 1)
            if last_post is not None:
                post = round(max(post, last_post * rng.uniform(0.7, 1.1)), 1)
            last_post = post
            rounds.append({"round_id": f"R{rid:05d}", "company_id": cid, "stage_id": stage_id,
                           "round_date": dt.date().isoformat(), "amount_usd_m": amt,
                           "post_money_usd_m": post, "lead_investor_id": pick_lead(inv, stage_id),
                           "deal_type": deal_type})

        add_round(1, seed_dt)
        for i in range(last_i + 1, snap_i + 1):
            yr = i // 12
            age = i - last_i
            # death risk rises in cold markets and once a company is overdue for a raise
            death = 0.0
            if age >= 12:
                death = 0.004 / MARKET[yr] * (1.8 if age > 30 else 1.0) / quality ** 0.5
            exit_h = 0.0025 * (stage - 1) * quality if stage >= 2 else 0.0004
            raise_h = 0.0
            if stage <= 4 and age >= 6:
                shape = 1.0 if age <= 36 else (0.45 if age <= 60 else 0.0)
                raise_h = BASE_HAZARD[stage] * MARKET[yr] * quality * shape
            u = rng.random()
            if u < death:
                status, status_dt = "Shut Down", from_index(i, rng.integers(0, 28))
                break
            if u < death + exit_h:
                status, status_dt = "Acquired", from_index(i, rng.integers(0, 28))
                rid += 1
                rounds.append({"round_id": f"R{rid:05d}", "company_id": cid, "stage_id": None,
                               "round_date": status_dt.date().isoformat(),
                               "amount_usd_m": round(float((last_post or 10) * rng.uniform(0.6, 2.5)), 1),
                               "post_money_usd_m": None, "lead_investor_id": None,
                               "deal_type": "Acquisition"})
                break
            if u < death + exit_h + raise_h:
                stage += 1
                last_i = i
                add_round(stage, from_index(i, rng.integers(0, 28)))
        companies.append({"company_id": cid, "company_name": names[k - 1],
                          "sector": rng.choice(SECTORS, p=SECTOR_P),
                          "hq_region": rng.choice(REGIONS, p=REGION_P),
                          "year_founded": founded, "status": status,
                          "status_date": status_dt.date().isoformat() if status_dt is not None else None})

    pd.DataFrame(companies).to_csv(OUT / "companies.csv", index=False)
    inv.to_csv(OUT / "investors.csv", index=False)
    pd.DataFrame(STAGES, columns=["stage_id", "stage_name"]).assign(
        stage_order=lambda d: d.stage_id).to_csv(OUT / "stages.csv", index=False)
    r = pd.DataFrame(rounds)
    r["stage_id"] = r["stage_id"].astype("Int64")
    r.to_csv(OUT / "rounds.csv", index=False)
    print(f"{len(companies)} companies, {len(inv)} investors, {len(r)} rounds, snapshot {SNAPSHOT.date()}")


if __name__ == "__main__":
    main()
