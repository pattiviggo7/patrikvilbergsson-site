"""Build sql/prices.sqlite, the historical price store, from the public files in data/.

    python3 build_db.py

The returns are taken from data.js (built by build.py from the Kenneth R. French Data Library and
FRED yields), turned into total return index levels (base 100 in June 1990) and stored as prices.
The optimiser (optimize.py) reads them back through the monthly_returns view, so every Python number
on the page goes through SQL. A round trip check at the end proves nothing is lost.
"""
import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
DB = HERE / "sql" / "prices.sqlite"


def load_payload():
    return json.loads((HERE / "data.js").read_text().split("= ", 1)[1].rstrip(";\n"))


def main():
    p = load_payload()
    months = pd.period_range(p["first"], p["last"], freq="M")
    base = (months[0] - 1).strftime("%Y-%m")
    DB.unlink(missing_ok=True)
    con = sqlite3.connect(DB)
    con.executescript((HERE / "sql" / "schema.sql").read_text())
    con.executemany("INSERT INTO assets VALUES (?,?,?,?,?)",
                    [(a["key"], a["label"], a["group"], a["source"], int(a["key"] == "cash")) for a in p["assets"]])
    rows = []
    for a in p["assets"]:
        r = np.array(p["r"][a["key"]], float) / 100
        lvl = 100 * np.cumprod(1 + r)
        rows.append((a["key"], base, 100.0))
        rows += [(a["key"], m.strftime("%Y-%m"), float(v)) for m, v in zip(months, lvl)]
    con.executemany("INSERT INTO prices VALUES (?,?,?)", rows)
    y = pd.read_csv(HERE / "data/raw_fred_treasury_yields.csv", dtype={"month": str})
    con.executemany("INSERT INTO treasury_yields VALUES (?,?,?)",
                    [(f"{m[:4]}-{m[4:]}", float(a), float(b)) for m, a, b in y[["month", "gs10", "gs2"]].values])
    con.commit()

    # Round trip: returns derived in SQL must equal data.js
    back = pd.read_sql("SELECT asset_key, month, return_pct FROM monthly_returns WHERE return_pct IS NOT NULL", con)
    wide = back.pivot(index="month", columns="asset_key", values="return_pct")
    gap = max(float(np.abs(wide[k].values - np.array(p["r"][k])).max()) for k in p["r"])
    con.execute("VACUUM")
    con.close()
    print(f"{len(rows)} price rows, {len(p['assets'])} assets, {len(wide)} months; "
          f"largest round trip gap {gap:.1e} percentage points; {DB.stat().st_size / 1024:.0f} KB")
    assert gap < 1e-9


if __name__ == "__main__":
    main()
