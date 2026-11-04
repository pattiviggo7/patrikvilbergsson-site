"""Build data.js, the monthly return file the portfolio analyzer reads in the browser.

    python3 build.py

Inputs (committed, public data):
  data/raw_french_monthly_returns.csv
      Monthly total returns in percent, value weighted, July 1990 to September 2026, taken from the
      Kenneth R. French Data Library (French, n.d.) on 4 November 2026:
        us_market   = Mkt-RF + RF from "Fama/French 3 Factors"
        cash        = RF (one month Treasury bill) from the same file
        us_large    = Hi 30 column of "Portfolios Formed on ME" (largest 30% of US stocks by size)
        us_small    = Lo 30 column of the same file (smallest 30%)
        us_value    = Hi 30 column of "Portfolios Formed on BE-ME" (cheapest 30% on book to market)
        us_growth   = Lo 30 column of the same file (most expensive 30%)
        tech ... telecom = columns of "12 Industry Portfolios" (BusEq, Hlth, Money, Enrgy, NoDur,
                      Utils, Shops, Manuf, Telcm)
        dev_ex_us, europe, japan, asia_pac, emerging = Mkt-RF + RF from the Developed ex US, Europe,
                      Japan, Asia Pacific ex Japan and Emerging Markets 3 factor files (US dollars)
  data/raw_fred_treasury_yields.csv
      GS10 and GS2, the monthly 10 and 2 year constant maturity Treasury yields in percent,
      June 1990 to October 2026, from FRED (Board of Governors of the Federal Reserve System, 2026a, 2026b).

Treasury bond returns are not published as a free monthly series, so they are rebuilt from yields:
each month an investor buys a new par bond (coupon = last month's yield, paid twice a year), holds it
for a month, and sells it at this month's yield with one month less to maturity. This is the method
Swinkels (2019) tests against index returns. checks.py recomputes it with Swinkels' duration and
convexity formula, which shares no code with this file.

Output: data.js  (window.PA_DATA)
"""
import json
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"

ASSETS = [
    # key, label, group, source note
    ("us_market", "US stock market", "US stocks", "French: Mkt-RF + RF"),
    ("us_large", "US large companies", "US stocks", "French: largest 30% by size"),
    ("us_small", "US small companies", "US stocks", "French: smallest 30% by size"),
    ("us_value", "US value stocks", "US stocks", "French: highest 30% book to market"),
    ("us_growth", "US growth stocks", "US stocks", "French: lowest 30% book to market"),
    ("tech", "Technology", "US sectors", "French 12 industries: business equipment"),
    ("health", "Healthcare", "US sectors", "French 12 industries: healthcare"),
    ("financials", "Financials", "US sectors", "French 12 industries: finance"),
    ("energy", "Energy", "US sectors", "French 12 industries: energy"),
    ("staples", "Consumer staples", "US sectors", "French 12 industries: consumer nondurables"),
    ("utilities", "Utilities", "US sectors", "French 12 industries: utilities"),
    ("retail", "Retail", "US sectors", "French 12 industries: shops"),
    ("industrials", "Manufacturing", "US sectors", "French 12 industries: manufacturing"),
    ("telecom", "Telecom", "US sectors", "French 12 industries: telephone and television"),
    ("dev_ex_us", "Developed markets ex US", "International stocks", "French: developed ex US market"),
    ("europe", "Europe", "International stocks", "French: Europe market"),
    ("japan", "Japan", "International stocks", "French: Japan market"),
    ("asia_pac", "Asia Pacific ex Japan", "International stocks", "French: Asia Pacific ex Japan market"),
    ("emerging", "Emerging markets", "International stocks", "French: emerging markets"),
    ("bonds_10y", "US Treasury 10 year", "Bonds and cash", "Rebuilt from FRED GS10 yields"),
    ("bonds_2y", "US Treasury 2 year", "Bonds and cash", "Rebuilt from FRED GS2 yields"),
    ("cash", "Cash (T bills)", "Bonds and cash", "French: one month Treasury bill"),
]


def par_bond_return(y0, y1, maturity):
    """One month return on a par bond bought at yield y0 (decimal) and sold at y1."""
    c = y0  # coupon equals the purchase yield, so the bond starts at par (price 100)
    t_left = maturity - 1 / 12
    price, t = 0.0, t_left
    while t > 1e-9:
        price += 100 * c / 2 / (1 + y1 / 2) ** (2 * t)
        t -= 0.5
    price += 100 / (1 + y1 / 2) ** (2 * t_left)
    # Dirty price at the sale includes accrued interest, because coupons are discounted from the
    # remaining cash flow dates, so the total return is simply price / 100 - 1.
    return price / 100 - 1


def main():
    fr = pd.read_csv(DATA / "raw_french_monthly_returns.csv", dtype={"month": str})
    y = pd.read_csv(DATA / "raw_fred_treasury_yields.csv", dtype={"month": str}).set_index("month")
    assert fr.month.is_monotonic_increasing and not fr.month.duplicated().any()
    assert fr.isna().sum().sum() == 0

    bonds = {}
    for col, key, mat in [("gs10", "bonds_10y", 10), ("gs2", "bonds_2y", 2)]:
        out = []
        for m in fr.month:
            prev = (pd.Period(f"{m[:4]}-{m[4:]}", "M") - 1).strftime("%Y%m")
            out.append(100 * par_bond_return(y.loc[prev, col] / 100, y.loc[m, col] / 100, mat))
        bonds[key] = out
    for k, v in bonds.items():
        fr[k] = v

    payload = {
        "first": f"{fr.month.iloc[0][:4]}-{fr.month.iloc[0][4:]}",
        "last": f"{fr.month.iloc[-1][:4]}-{fr.month.iloc[-1][4:]}",
        "n": len(fr),
        "assets": [{"key": k, "label": lab, "group": g, "source": s} for k, lab, g, s in ASSETS],
        "r": {k: [round(float(x), 2) for x in fr[k]] for k, *_ in ASSETS},
    }
    js = ("/* Monthly total returns in percent, built by build.py from the Kenneth R. French Data Library\n"
          "   and FRED Treasury yields. Do not edit by hand. */\n"
          "window.PA_DATA = " + json.dumps(payload, separators=(",", ":")) + ";\n")
    (HERE / "data.js").write_text(js)
    print(f"{payload['n']} months, {payload['first']} to {payload['last']}, {len(ASSETS)} assets, "
          f"{len(js) / 1024:.0f} KB")


if __name__ == "__main__":
    main()
