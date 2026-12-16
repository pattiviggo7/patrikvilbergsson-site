"""WHOOP reverse valuation: what has to be true for WHOOP to be worth $10.1B?

    python3 whoop.py      writes data/*.csv (inputs, paths, scenarios, sensitivity, peers, payback)

The model, in plain words:
  * Members grow in a straight line from 2.5M (end 2025) to N in 2030 (the same number of net
    new members each year), then growth slows from 15% in 2031 to 3% in 2035, and 3% after that.
  * Revenue = revenue per member x average members in the year.
  * Every new member costs an up front amount (free strap plus marketing). New members =
    net growth + members replacing those who left (churn x members at the start of the year).
  * Free cash flow = (revenue x (gross margin - operating costs %) - new members x up front cost)
    x (1 - tax). Tax is applied to losses too (a simple tax credit) so the value is a straight
    line in N, which lets the model solve N exactly with two runs.
  * Value = cash flows 2026 to 2035 discounted at the discount rate, plus a terminal value
    at the end of 2035 growing at 3% a year.
  * Target: $10.1B post money less the $575M of new cash = $9.525B of business value.
  * N solves value(N) = target. Because value is a straight line in N, N = 2.5 + (target -
    value(2.5)) / (value(3.5) - value(2.5)).
"""
from pathlib import Path
import csv
import math

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"

# ----------------------------------------------------------------- public facts
POST_MONEY = 10_100.0      # USD M, Series G, 31 Mar 2026 (WHOOP, 2026a)
RAISED = 575.0             # USD M, same release
TARGET = POST_MONEY - RAISED   # business value the cash flows must support
BOOKINGS = 1_100.0         # USD M run rate, end 2025 (WHOOP, 2026a)
MEMBERS_0 = 2.5            # M members (WHOOP, 2026a)
VAL_2021 = 3_600.0         # USD M, 2021 Series F
PACE_DAYS = 232            # 31 Mar 2026 (2.5M, WHOOP, 2026a) to 18 Nov 2026 (3.5M, Landi, 2026)
PACE_ADDS = 1.0 / (PACE_DAYS / 365.25)   # M net adds a year, about 1.57M
REPORTED = [(2025 + 3.25 / 12, 3.0, "3.0M, Jul 2026"), (2025 + 7.6 / 12, 3.5, "3.5M, Nov 2026")]

ARPM_0 = BOOKINGS / MEMBERS_0          # 440 USD: a ceiling, prepaid bookings run ahead of revenue
MULT_0 = POST_MONEY / BOOKINGS         # 9.18x

YEARS = list(range(2026, 2036))
FADE = {2031: 0.15, 2032: 0.12, 2033: 0.09, 2034: 0.06, 2035: 0.03}
G_TERM = 0.03
TAX = 0.21

# ----------------------------------------------------------------- estimates: low / base / high
# (value for the base case first; the scenario table sets bear and bull)
BASE = dict(price=360.0, churn=0.25, gm=0.65, cac=220.0, opex=0.25, r=0.12)
SCEN = {
    "Bear": dict(price=300.0, churn=0.32, gm=0.58, cac=260.0, opex=0.28, r=0.12),
    "Base": dict(BASE),
    "Bull": dict(price=440.0, churn=0.18, gm=0.72, cac=160.0, opex=0.20, r=0.12),
}


def path(n2030):
    """Members at the end of each year 2025..2035 for a 2030 count of n2030 (M)."""
    m = {2025: MEMBERS_0}
    for t in range(2026, 2031):
        m[t] = MEMBERS_0 + (n2030 - MEMBERS_0) * (t - 2025) / 5
    for t in range(2031, 2036):
        m[t] = m[t - 1] * (1 + FADE[t])
    return m


def run(n2030, p):
    """Year by year cash flows and value (USD M) for a 2030 member count."""
    m = path(n2030)
    rows, value = [], 0.0
    for i, t in enumerate(YEARS, start=1):
        avg = (m[t - 1] + m[t]) / 2
        churned = p["churn"] * m[t - 1]
        new = m[t] - m[t - 1] + churned
        rev = p["price"] * avg
        gp = rev * p["gm"]
        acq = p["cac"] * new
        opx = rev * p["opex"]
        pre = gp - acq - opx
        fcf = pre * (1 - TAX)
        df = 1 / (1 + p["r"]) ** i
        value += fcf * df
        rows.append(dict(year=t, members=m[t], new=new, churned=churned, revenue=rev, gross_profit=gp,
                         acquisition=acq, opex=opx, pretax=pre, fcf=fcf, df=df, pv=fcf * df))
    # terminal: 2036 grows at G_TERM; members at start of 2036 = m[2035]
    m35 = m[2035]
    avg36 = m35 * (1 + G_TERM / 2)
    new36 = G_TERM * m35 + p["churn"] * m35
    fcf36 = (p["price"] * avg36 * (p["gm"] - p["opex"]) - p["cac"] * new36) * (1 - TAX)
    tv = fcf36 / (p["r"] - G_TERM)
    pv_tv = tv * rows[-1]["df"]
    return dict(rows=rows, pv_flows=value, tv=tv, pv_tv=pv_tv, value=value + pv_tv, fcf36=fcf36)


def solve(p, target=TARGET):
    v0 = run(MEMBERS_0, p)["value"]
    v1 = run(MEMBERS_0 + 1, p)["value"]
    if v1 <= v0:            # each new member destroys value: no member count works
        return float("inf")
    return MEMBERS_0 + (target - v0) / (v1 - v0)


def momentum_path():
    """Today's pace held: 1.71M net new members a year (1M in 7 months)."""
    return {t: MEMBERS_0 + PACE_ADDS * (t - 2025) for t in range(2025, 2031)}


def unit(p):
    gp_month = p["price"] * p["gm"] / 12
    payback = p["cac"] / gp_month
    life_years = 1 / p["churn"]
    ltv = p["price"] * p["gm"] * life_years
    s = (1 - p["churn"]) ** (1 / 12)          # monthly survival
    cum, month = -p["cac"], 0
    while cum < 0 and month < 600:
        month += 1
        cum += gp_month * s ** (month - 1)     # expected gross profit from one new member
    return dict(gp_month=gp_month, payback=payback, payback_churn_month=month, ltv=ltv,
                ltv_cac=ltv / p["cac"], life=life_years)


# peers: equity value / latest yearly sales (or bookings)
PEERS = [
    dict(company="Oura (private, Oct 2025)", value=11_000.0, sales=1_000.0, kind="Private round",
         note="About $11B round; expected 2025 sales above $1B (Jin, 2025)"),
    dict(company="WHOOP (private, Mar 2026)", value=POST_MONEY, sales=BOOKINGS, kind="WHOOP",
         note="$10.1B post money over $1.1B bookings run rate (WHOOP, 2026a)"),
    dict(company="Garmin (listed)", value=230.23 * 192.856206, sales=7_245.519, kind="Listed",
         note="$230.23 share price on 31 Mar 2026 x 192.86M shares; 2025 revenue $7,245.5M (Garmin, 2026a, 2026b; GuruFocus, 2026)"),
    dict(company="Peloton (listed)", value=2_100.0, sales=2_490.8, kind="Listed",
         note="$2.1B market value in April 2026 (Motley Fool, 2026); FY2025 revenue $2,490.8M (Peloton, 2025)"),
]


def peer_multiple(pr):
    return pr["value"] / pr["sales"]


def exit_cross_check(p, multiple):
    """2030 members so that a sale in 2030 at `multiple` x 2030 revenue, discounted, equals target."""
    # 2030 revenue = price x average 2030 members = price x (m2029 + N)/2, m2029 = 2.5 + (N-2.5)*0.8
    # value = multiple * rev2030 / (1+r)^5 -> rev2030 needed
    rev_needed = TARGET * (1 + p["r"]) ** 5 / multiple
    avg_needed = rev_needed / p["price"]
    # avg = (2.5 + 0.8(N-2.5) + N)/2 = (0.5 + 1.8N)/2  -> N = (2 avg - 0.5)/1.8
    return (2 * avg_needed - 0.5) / 1.8


def write(name, rows):
    DATA.mkdir(exist_ok=True)
    with open(DATA / name, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


ESTIMATES = [
    # key, label, low, base, high, unit, anchor
    ("price", "Revenue per member a year", 300.0, 360.0, 440.0, "USD",
     "Base = the top plan, $359 a year, standing in for a mix of plans plus lab tests and accessories (WHOOP, 2026c). High = $1.1B bookings / 2.5M members, a ceiling because prepaid bookings run ahead of revenue (WHOOP, 2026a)"),
    ("churn", "Members who leave each year", 0.18, 0.25, 0.32, "share",
     "Peloton connected fitness churn 1.2% to 1.9% a month, about 14% to 21% a year (Peloton, 2025, 2026)"),
    ("gm", "Gross margin", 0.58, 0.65, 0.72, "share",
     "Garmin fitness segment 59.5% (Garmin, 2026a); Peloton subscription 69.1% (Peloton, 2025)"),
    ("cac", "Up front cost per new member (strap plus marketing)", 160.0, 220.0, 260.0, "USD",
     "Estimate: strap about $60 plus marketing; Peloton spends 16.9% of revenue on sales and marketing (Peloton, 2025)"),
    ("opex", "Other operating costs, share of revenue", 0.20, 0.25, 0.28, "share",
     "Garmin operating costs are 32.8% of revenue including advertising (Garmin, 2026a); marketing is counted in the up front cost here"),
    ("r", "Discount rate", 0.10, 0.12, 0.14, "share", "Estimate for a late stage private company; tested at plus and minus 2 points"),
]


def headline():
    n = solve(BASE)
    res = run(n, BASE)
    u = unit(BASE)
    r = BASE["r"]
    rows = res["rows"]
    v2030 = sum(x["fcf"] / (1 + r) ** (x["year"] - 2030) for x in rows if x["year"] > 2030) + res["tv"] / (1 + r) ** 5
    return dict(
        arpm=ARPM_0, multiple=MULT_0, target=TARGET, members_needed=n, times_today=n / MEMBERS_0,
        momentum_2030=momentum_path()[2030], pace_adds=PACE_ADDS, adds_needed=(n - MEMBERS_0) / 5,
        value_check=res["value"], pv_flows=res["pv_flows"], pv_tv=res["pv_tv"], tv_share=res["pv_tv"] / res["value"],
        fcf_margin_2026=rows[0]["fcf"] / rows[0]["revenue"], fcf_margin_2030=rows[4]["fcf"] / rows[4]["revenue"],
        revenue_2030=rows[4]["revenue"], implied_2030_ev_rev=v2030 / rows[4]["revenue"],
        gp_month=u["gp_month"], payback=u["payback"], payback_churn_month=u["payback_churn_month"],
        gross_adds_2030=rows[4]["new"], gross_adds_now=PACE_ADDS + BASE["churn"] * MEMBERS_0,
        cash_burn_2026=rows[0]["fcf"], cum_fcf_low=min(sum(x["fcf"] for x in rows[:k]) for k in range(1, 11)), ltv=u["ltv"], ltv_cac=u["ltv_cac"],
        n_bear=solve(SCEN["Bear"]), n_bull=solve(SCEN["Bull"]),
        n_r_low=solve(dict(BASE, r=BASE["r"] - 0.02)), n_r_high=solve(dict(BASE, r=BASE["r"] + 0.02)),
        n_churn_low=solve(dict(BASE, churn=0.18)), n_churn_high=solve(dict(BASE, churn=0.32)),
        n_gm_low=solve(dict(BASE, gm=0.58)), n_gm_high=solve(dict(BASE, gm=0.72)),
        exit_garmin=exit_cross_check(BASE, peer_multiple(PEERS[2])),
        val_step_up=POST_MONEY / VAL_2021,
    )


def main():
    h = headline()
    for k, v in h.items():
        print(f"{k:22s} {v:,.4f}")
    n = h["members_needed"]
    res = run(n, BASE)
    mom = momentum_path()
    write("model_base.csv", [{k: (round(v, 6) if isinstance(v, float) else v) for k, v in r.items()} for r in res["rows"]])
    paths = []
    for t in range(2025, 2031):
        paths.append(dict(year=t, series="Needed for $10.1B", members=round(path(n)[t], 4)))
        paths.append(dict(year=t, series="Today's pace held", members=round(mom[t], 4)))
    write("paths.csv", paths)
    sc = []
    for k, p in SCEN.items():
        u = unit(p)
        nn = solve(p)
        sc.append(dict(scenario=k, **p, members_needed=round(nn, 4), times_today=round(nn / MEMBERS_0, 4),
                       payback_months=round(u["payback"], 4), ltv_cac=round(u["ltv_cac"], 4),
                       reachable="yes" if 0 < nn <= 40 else "out of reach"))
    write("scenarios.csv", sc)
    grid = []
    for c in (0.15, 0.20, 0.25, 0.30, 0.35):
        for pp in (300.0, 330.0, 360.0, 400.0, 440.0):
            grid.append(dict(churn=c, price=pp, members_needed=round(solve(dict(BASE, churn=c, price=pp)), 4)))
    write("sensitivity.csv", grid)
    write("peers.csv", [dict(company=p["company"], kind=p["kind"], equity_value_musd=round(p["value"], 1),
                             sales_musd=p["sales"], multiple=round(peer_multiple(p), 4), source=p["note"]) for p in PEERS])
    u = unit(BASE)
    pay = u["payback_churn_month"]
    surv = (1 - BASE["churn"]) ** (1 / 12)
    pb = [dict(month=mo, cumulative_cash=round(-BASE["cac"] + u["gp_month"] * sum(surv ** k for k in range(mo)), 4),
               status="Payback month" if mo == pay else ("Paid back" if mo > pay else "Still paying back"))
          for mo in range(0, 25)]
    write("payback.csv", pb)
    write("inputs.csv", [dict(input=lbl, key=k, low=lo, base=b, high=hi, unit=un, type="Estimate", anchor=a)
                          for k, lbl, lo, b, hi, un, a in ESTIMATES])
    write("headline.csv", [{k: round(v, 6) for k, v in h.items()}])
    print("wrote", sorted(p.name for p in DATA.glob("*.csv")))


if __name__ == "__main__":
    main()
