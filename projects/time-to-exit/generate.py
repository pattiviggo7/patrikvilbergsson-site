"""Generate the fictional dataset for "How Long Until the Money Comes Back?".

Fictional Boston venture backed companies, first institutional round 2009 to 2021,
followed quarter by quarter to a snapshot date of 30 September 2026.
Fixed seed, so every run writes identical CSVs. No PitchBook or other licensed data.

How the data is generated (stated on the project page, because it drives the findings):
* Each company starts at Seed (70%) or Series A (30%).
* Every quarter a company may raise its next round, exit (acquisition or IPO) or shut down.
* Exit chances rise with age and stage; shutdown chances rise when a company has gone
  more than 30 months without a new round.
* Calendar effect: exits are more likely in 2020 and 2021 and less likely in 2022 to 2024.
* Exit value = capital raised x a random multiple whose median falls as capital raised rises.
* Smaller exits are less often disclosed, as in real deal databases.

Run: python3 generate.py   (writes data/companies.csv, investors.csv, rounds.csv, outcomes.csv)
"""
from pathlib import Path
import numpy as np
import pandas as pd

SEED = 20261115
SNAPSHOT = pd.Timestamp("2026-09-30")
N_COMPANIES = 900
OUT = Path(__file__).parent / "data"

rng = np.random.default_rng(SEED)

SECTORS = {  # share of companies, exit hazard multiplier
    "Enterprise SaaS": (0.27, 1.10),
    "Fintech": (0.20, 1.00),
    "Health IT": (0.16, 0.90),
    "AI and Data": (0.14, 1.05),
    "Cybersecurity": (0.12, 1.20),
    "Consumer": (0.11, 0.75),
}
STAGES = ["Seed", "Series A", "Series B", "Series C", "Series D+"]
ROUND_MEDIAN = {"Seed": 2.5, "Series A": 10.0, "Series B": 24.0, "Series C": 45.0, "Series D+": 80.0}
P_NEXT = {"Seed": 0.62, "Series A": 0.60, "Series B": 0.55, "Series C": 0.50, "Series D+": 0.45}
EXIT_STAGE = {"Seed": 0.55, "Series A": 0.85, "Series B": 1.05, "Series C": 1.25, "Series D+": 1.40}

PREFIX = ["Harbor", "Beacon", "Granite", "Charles", "Back Bay", "Fenway", "Quincy", "Tremont", "Seaport",
          "Kendall", "Longwood", "Copley", "Esplanade", "Mystic", "Neponset", "Wharf", "Lantern", "Bridge",
          "North End", "Fort Point", "Commonwealth", "Arbor", "Ledger", "Signal", "Vector", "Cobalt",
          "Juniper", "Atlas", "Meridian", "Summit", "Keystone", "Orchard", "Pilot", "Compass", "Anchor"]
SUFFIX = ["Labs", "Systems", "Analytics", "Health", "Pay", "Works", "AI", "Cloud", "Logic", "Security",
          "Data", "Robotics", "Bio IT", "Software", "Networks", "Capital Tech", "Platforms", "Insights",
          "Metrics", "Health Tech", "Finance", "Ops", "Learning", "Identity", "Commerce", "Grid", "Vision",
          "Signals", "Dynamics", "Genomics IT", "Markets", "Mobility", "Supply", "Care", "Studio", "Ledger"]
INVESTORS = ["Redline Ventures", "Clipper Capital", "Tea Party Partners", "Minuteman Ventures", "Bunker Hill Capital",
             "Emerald Necklace VC", "Pru Tower Partners", "Longfellow Ventures", "Zakim Capital", "Duck Boat Ventures",
             "Swan Boat Partners", "Old State Ventures", "Faneuil Capital", "Custom House VC", "Brattle Partners",
             "Harvard Square Seed", "Inman Ventures", "Davis Square Capital", "Assembly Row VC", "Cape Ann Partners",
             "Nantucket Growth", "Berkshire Peak Capital", "Pioneer Valley Ventures", "Blue Hills Partners",
             "Walden Pond Capital", "Concord Bridge VC", "Lexington Green Ventures", "Salem Harbor Capital"]
INV_TYPE = ["Venture Capital"] * 20 + ["Corporate VC"] * 4 + ["Growth Equity"] * 4


def add_months(ts, m):
    y, mo = divmod(ts.month - 1 + m, 12)
    return pd.Timestamp(year=ts.year + y, month=mo + 1, day=min(ts.day, 28))


def calendar_mult(ts):
    y = ts.year
    if y in (2020, 2021):
        return 1.45
    if y in (2022, 2023, 2024):
        return 0.55
    return 1.0


def exit_shape(years):
    # rises with age, flat after year 7
    return min(1.0, (years / 7.0) ** 1.6)


def main():
    OUT.mkdir(exist_ok=True)
    names = set()
    sector_names = list(SECTORS)
    sector_p = np.array([SECTORS[s][0] for s in sector_names])
    sector_p = sector_p / sector_p.sum()

    investors = pd.DataFrame({
        "investor_id": [f"I{i+1:03d}" for i in range(len(INVESTORS))],
        "investor_name": INVESTORS,
        "investor_type": INV_TYPE,
    })

    companies, rounds, outcomes = [], [], []
    rid = 0
    for i in range(N_COMPANIES):
        cid = f"C{i+1:04d}"
        while True:
            nm = f"{rng.choice(PREFIX)} {rng.choice(SUFFIX)}"
            if nm not in names:
                names.add(nm)
                break
        sector = rng.choice(sector_names, p=sector_p)
        # first institutional round, 2009 to 2021, more companies in later years
        year = int(rng.choice(np.arange(2009, 2022), p=np.linspace(0.6, 1.4, 13) / np.linspace(0.6, 1.4, 13).sum()))
        first = pd.Timestamp(year=year, month=1, day=1) + pd.Timedelta(days=int(rng.integers(0, 365)))
        founded = year - int(rng.choice([0, 1, 1, 2, 2, 3]))
        stage_idx = 0 if rng.random() < 0.70 else 1

        def add_round(date, sidx):
            nonlocal rid
            rid += 1
            st = STAGES[sidx]
            amt = round(float(ROUND_MEDIAN[st] * rng.lognormal(0, 0.45)), 2)
            inv = investors.investor_id.iloc[int(rng.integers(0, len(investors)))]
            rounds.append({"round_id": f"R{rid:05d}", "company_id": cid, "investor_id": inv, "stage": st,
                           "round_date": date.date().isoformat(), "amount_usd_m": amt})
            return amt

        raised = add_round(first, stage_idx)
        last_round = first
        next_gap = int(rng.lognormal(np.log(20), 0.3))  # months to next raise attempt
        stalled = False
        t = first
        outcome, outcome_date = "Private", None
        q = 0
        while True:
            q += 1
            t = add_months(first, 3 * q)
            if t > SNAPSHOT:
                break
            years = 3 * q / 12
            months_since = (t.year - last_round.year) * 12 + (t.month - last_round.month)
            # raise attempt
            if not stalled and months_since >= next_gap and stage_idx < len(STAGES):
                if rng.random() < P_NEXT[STAGES[stage_idx]] * (0.8 if t.year in (2022, 2023) else 1.0):
                    stage_idx = min(stage_idx + 1, len(STAGES) - 1)
                    raised += add_round(t - pd.Timedelta(days=int(rng.integers(0, 80))), stage_idx)
                    last_round = t
                    next_gap = int(rng.lognormal(np.log(22), 0.3))
                    continue
                stalled = True
            h_exit = 0.030 * exit_shape(years) * EXIT_STAGE[STAGES[stage_idx]] * SECTORS[sector][1] * calendar_mult(t)
            h_fail = (0.007 + (0.020 if stalled else 0.0)) if years > 1.5 else 0.003
            u = rng.random()
            if u < h_exit:
                ipo_p = 0.18 if (stage_idx >= 3 and raised > 100) else 0.02
                outcome = "IPO" if rng.random() < ipo_p else "Acquired"
                outcome_date = t - pd.Timedelta(days=int(rng.integers(0, 90)))
                break
            if u < h_exit + h_fail:
                outcome = "Shut Down"
                outcome_date = t - pd.Timedelta(days=int(rng.integers(0, 90)))
                break

        exit_value, disclosed = None, None
        if outcome in ("Acquired", "IPO"):
            mu = np.log(2.6) - 0.30 * np.log(raised / 20.0) + (0.5 if outcome == "IPO" else 0.0)
            mult = float(rng.lognormal(mu, 0.85))
            value = raised * mult
            p_disc = 0.95 if outcome == "IPO" else 1 / (1 + np.exp(-(np.log(value) - np.log(25)) * 1.2))
            disclosed = int(rng.random() < max(0.25, p_disc))
            exit_value = round(value, 1) if disclosed else None

        companies.append({"company_id": cid, "company_name": nm, "sector": sector, "year_founded": founded,
                          "hq_region": "Greater Boston"})
        outcomes.append({"company_id": cid, "outcome": outcome,
                         "outcome_date": outcome_date.date().isoformat() if outcome_date is not None else "",
                         "exit_value_usd_m": exit_value if exit_value is not None else "",
                         "value_disclosed": "" if disclosed is None else disclosed})

    pd.DataFrame(companies).to_csv(OUT / "companies.csv", index=False)
    investors.to_csv(OUT / "investors.csv", index=False)
    pd.DataFrame(rounds).to_csv(OUT / "rounds.csv", index=False)
    pd.DataFrame(outcomes).to_csv(OUT / "outcomes.csv", index=False)
    print(f"{len(companies)} companies, {len(investors)} investors, {len(rounds)} rounds -> {OUT}")


if __name__ == "__main__":
    main()
