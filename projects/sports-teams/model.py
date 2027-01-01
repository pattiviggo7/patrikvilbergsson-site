"""Listed sports teams: what does each share price say the team is worth, and how long a wait for a sale would explain the gap?

Turned round, a share price gives the value of the team inside the company: market value, plus debt, less cash and property.
Published estimates are what a whole team might fetch. A holder of the shares cannot sell the team, so the estimate is moved
back from an assumed sale date: it grows at g until then and is discounted at r. Solved backwards, that gives the wait each
price assumes.

    python3 model.py
"""
import csv, math, os
from statistics import median

HERE = os.path.dirname(os.path.abspath(__file__))
COS = ["MSGK", "MSGR", "BATRK", "MANU"]
NAMES = {"MSGK": "New York Knicks", "MSGR": "New York Rangers", "BATRK": "Atlanta Braves", "MANU": "Manchester United"}
SHORT = {"MSGK": "Knicks", "MSGR": "Rangers", "BATRK": "Braves", "MANU": "Man United"}
SCEN = ["bear", "base", "bull"]


def read(name):
    with open(os.path.join(HERE, "data", name), encoding="utf-8") as f:
        return list(csv.DictReader(f))


_ROWS = read("inputs.csv")


def rows():
    return _ROWS


def inputs(co, scen="base", **over):
    d = {r["key"]: float(r[scen]) for r in _ROWS if r["company"] in ("ALL", co)}
    for k, v in over.items():
        assert k in d, k
        d[k] = v
    return d


def run(co, scen="base", **over):
    I = inputs(co, scen, **over)
    r = I["rf"] + I["beta"] * I["erp"] + I["shift"]
    step = (1 + I["g"]) / (1 + r)                       # what one more year of waiting leaves of a team's value
    mcap = I["price"] * I["shares"]
    implied = mcap + I["debt"] - I["cash"] - I["property"]
    now = I["team"] * step ** I["wait"]
    fv = (now + I["property"] - I["debt"] + I["cash"]) / I["shares"]
    return {"I": I, "r": r, "step": step, "mcap": mcap, "implied": implied, "gap": implied / I["team"] - 1, "team_now": now,
            "fair_value": fv, "upside": fv / I["price"] - 1, "wait": math.log(implied / I["team"]) / math.log(step),
            "sold_today": (I["team"] + I["property"] - I["debt"] + I["cash"]) / I["shares"]}


def results():
    return {c: {s: run(c, s) for s in SCEN} for c in COS}


def estimates():
    """{company: {publisher: value}}"""
    out = {c: {} for c in COS}
    for r in read("estimates.csv"):
        out[r["company"]][r["publisher"]] = float(r["value"])
    return out


def deals():
    return [{**r, "price": float(r["price"]), "forbes": float(r["forbes"]), "over": float(r["price"]) / float(r["forbes"]) - 1} for r in read("deals.csv")]


def deal_premium():
    return median(d["over"] for d in deals())


def history():
    """MSG Sports, owner of both New York teams until October 2026, against Forbes's latest values at each date."""
    out = []
    for r in read("history.csv"):
        ev = float(r["market_value"]) + float(r["debt"]) - float(r["cash"])
        f = float(r["forbes_knicks"]) + float(r["forbes_rangers"])
        out.append({"date": r["date"], "implied": ev, "forbes": f, "gap": ev / f - 1})
    E = estimates()
    a, b = run("MSGK")["implied"] + run("MSGR")["implied"], E["MSGK"]["Forbes"] + E["MSGR"]["Forbes"]
    return out + [{"date": "2026-12-31", "implied": a, "forbes": b, "gap": a / b - 1}]


def tests():
    E = estimates()
    pick = lambda f: {c: {"team": f(list(E[c].values()))} for c in COS}  # noqa: E731
    same = lambda **k: {c: k for c in COS}  # noqa: E731
    lo, hi = (next(float(r[s]) for r in _ROWS if r["key"] == "property" and r["company"] == "BATRK") for s in ("bear", "bull"))
    return [
        ("Base case", same()),
        ("Discount rate 1 point lower", same(shift=-0.01)),
        ("Discount rate 1 point higher", same(shift=0.01)),
        ("Team values grow 4% a year", same(g=0.04)),
        ("Team values grow 6% a year", same(g=0.06)),
        ("Forbes's value for every team", {c: {"team": E[c]["Forbes"]} for c in COS}),
        ("CNBC's value for every team", {c: {"team": E[c]["CNBC"]} for c in COS}),
        ("Lowest published value", pick(min)),
        ("Highest published value", pick(max)),
        ("Low value for the Braves' property", {**same(), "BATRK": {"property": lo}}),
        ("High value for the Braves' property", {**same(), "BATRK": {"property": hi}}),
        ("United's unpaid transfer fees as debt", {**same(), "MANU": {"debt": inputs("MANU")["debt"] + 416 * 1.3279}}),
    ]


def robustness():
    return [{"name": n, **{c: run(c, **o[c])["wait"] for c in COS}} for n, o in tests()]


if __name__ == "__main__":
    for c, R in results().items():
        b = R["base"]
        print(f"{c:6} implied {b['implied']:7.0f} vs {b['I']['team']:6.0f} ({b['gap']:+.1%}) wait {b['wait']:.1f} sold today {b['sold_today']:.1f} r {b['r']:.2%}",
              " ".join(f"{s} {o['fair_value']:.2f} ({o['upside']:+.1%})" for s, o in R.items()))
    for t in robustness():
        print(f"{t['name']:40}", *(f"{c} {t[c]:5.1f}" for c in COS))
    for d in deals():
        print(d["team"], d["agreed"], f"{d['over']:+.1%}")
    print("median", deal_premium())
    for h in history():
        print(h["date"], f"{h['implied']:.0f} {h['forbes']:.0f} {h['gap']:+.1%}", "wait", round(math.log(1 + h["gap"]) / math.log(run("MSGK")["step"]), 1))
