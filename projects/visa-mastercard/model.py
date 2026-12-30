"""Visa and Mastercard: how much faster does Mastercard have to grow to be worth its price as much as Visa is?

Both companies are valued the same way: revenue grows at one rate for five years, fades to the long run rate by year ten, and
turns into cash at today's operating margin. The model is then solved backwards for the growth each share price needs. The
difference between the two answers is the lead Mastercard's price needs, and it barely moves when the shared assumptions do.

    python3 model.py
"""
import csv, os

HERE = os.path.dirname(os.path.abspath(__file__))
COS = ["V", "MA"]
NAMES = {"V": "Visa", "MA": "Mastercard"}
SCEN = ["bear", "base", "bull"]
N = 10


def read(name):
    with open(os.path.join(HERE, "data", name)) as f:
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


def growth(g, gt, hold):
    """Growth in years 1 to 10: g while it holds, then a straight line that reaches gt in year ten."""
    return [g if t <= hold else g + (gt - g) * (t - hold) / (N - hold) for t in range(1, N + 1)]


def run(co, scen="base", **over):
    I = inputs(co, scen, **over)
    r = I["rf"] + I["beta"] * I["erp"] + I["shift"]
    m0 = 1 - I["opex"] / I["rev"]
    gs = growth(I["g"], I["gt"], I["hold"])
    rev, margin, fcf, df, x = [], [], [], [], I["rev"]
    for t, g in enumerate(gs, 1):
        x *= 1 + g
        rev.append(x)
        margin.append(m0 + I["dm"] * min(t, 5) / 5 - I["legal"])
        fcf.append(x * margin[-1] * (1 - I["tax"]) * I["conv"])
        df.append((1 + r) ** -(t - 0.5))
    pv = sum(f * d for f, d in zip(fcf, df))
    tv = fcf[-1] * (1 + I["gt"]) / (r - I["gt"]) * df[-1]
    ev = (pv + tv) * (1 + r) ** I["roll"]
    eq = ev - I["debt"] + I["cash"]
    return {"I": I, "r": r, "m0": m0, "gs": gs, "rev": rev, "margin": margin, "fcf": fcf, "df": df, "pv": pv, "tv": tv, "ev": ev, "equity": eq,
            "fair_value": eq / I["shares"], "upside": eq / I["shares"] / I["price"] - 1, "mcap": I["price"] * I["shares"], "tv_share": tv / (pv + tv)}


def solve(f, lo, hi):
    """Root of a rising or falling function by bisection."""
    up = f(hi) > f(lo)
    for _ in range(80):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if (f(m) < 0) == up else (lo, m)
    return (lo + hi) / 2


def needed(co, **over):
    """Five year revenue growth at which fair value equals the share price."""
    p = inputs(co)["price"]
    return solve(lambda g: run(co, g=g, **over)["fair_value"] - p, -0.05, 0.45)


def lead(v=None, m=None):
    return needed("MA", **(m or {})) - needed("V", **(v or {}))


def offered(co, g, **over):
    """The yearly return the share price offers if revenue grows at g for five years."""
    p = inputs(co)["price"]
    base = run(co)["r"]
    s = solve(lambda s: run(co, g=g, shift=s, **over)["fair_value"] - p, 0.045 - base, 0.30 - base)
    return base + s


def breakeven(g, **over):
    """Lead at which both shares offer the same return when Visa grows at g."""
    want = offered("V", g, **over)
    return solve(lambda x: offered("MA", g + x, **over) - want, -0.05, 0.08)


def conversion(co):
    """(Operating cash less capital spending, software and stock pay) over adjusted net income, about three years."""
    R = [r for r in read("cash.csv") if r["company"] == co]
    return sum(float(r["operating_cash"]) - float(r["capex"]) - float(r["software"]) - float(r["stock_pay"]) for r in R) / sum(float(r["adjusted_net_income"]) for r in R)


def legal(co):
    R = [r for r in read("legal.csv") if r["company"] == co]
    return sum(float(r["legal"]) for r in R) / sum(float(r["revenue"]) for r in R)


def tests():
    both = lambda **k: (k, k)  # noqa: E731
    return [
        ("Base case", *both()),
        ("Discount rate 1 point lower", *both(shift=-0.01)),
        ("Discount rate 1 point higher", *both(shift=0.01)),
        ("Growth after year ten of 3%", *both(gt=0.03)),
        ("Growth holds for eight years", *both(hold=8)),
        ("Growth holds for three years", *both(hold=3)),
        ("Each company's own beta", {"beta": 0.77}, {"beta": 0.75}),
        ("Same tax rate for both", {"tax": 0.20}, {"tax": 0.20}),
        ("Past legal costs continue", {"legal": legal("V")}, {"legal": legal("MA")}),
        ("Each company's own cash record", {"conv": conversion("V")}, {"conv": conversion("MA")}),
        ("Mastercard's margin rises 3 points", {}, {"dm": 0.03}),
        ("Visa's margin rises 3 points", {"dm": 0.03}, {}),
    ]


def robustness():
    out = []
    for name, v, m in tests():
        a, b = needed("V", **v), needed("MA", **m)
        out.append({"name": name, "V": a, "MA": b, "lead": b - a})
    return out


def history():
    """Growth over a year ago of revenue in the last four quarters, and Mastercard's lead."""
    Q = read("quarters.csv")
    v, m = [float(q["visa"]) for q in Q], [float(q["mastercard"]) for q in Q]
    out = []
    for i in range(7, len(Q)):
        gv, gm = (sum(s[i - 3:i + 1]) / sum(s[i - 7:i - 3]) - 1 for s in (v, m))
        out.append({"end": Q[i]["quarter_end"], "V": gv, "MA": gm, "lead": gm - gv})
    return out


def cagr(years):
    """Yearly growth of four quarter revenue over the last n years, (Visa, Mastercard)."""
    Q = read("quarters.csv")
    k = 4 * years
    return tuple((sum(float(q[c]) for q in Q[-4:]) / sum(float(q[c]) for q in Q[-4 - k:-k])) ** (1 / years) - 1 for c in ("visa", "mastercard"))


def margin_equal():
    """Rise in Mastercard's margin over five years that would remove the need for any lead."""
    v = needed("V")
    return solve(lambda dm: needed("MA", dm=dm) - v, 0, 0.10)


def results():
    return {c: {s: run(c, s) for s in SCEN} for c in COS}


if __name__ == "__main__":
    for c, R in results().items():
        for s, o in R.items():
            print(f"{c:3}{s:5} FV {o['fair_value']:7.2f} vs {o['I']['price']} ({o['upside']:+.1%}) r {o['r']:.2%} margin {o['m0']:.1%} tv {o['tv_share']:.0%}")
        print("   needs", f"{needed(c):.2%}", "conv", f"{conversion(c):.1%}", "legal", f"{legal(c):.2%}", "offers", f"{offered(c, inputs(c)['g']):.2%}")
    for t in robustness():
        print(f"{t['name']:38} {t['V']:.1%} {t['MA']:.1%} lead {t['lead'] * 100:+.2f}")
    h = history()
    for x in h:
        print(x["end"], f"{x['V']:.1%} {x['MA']:.1%} {x['lead'] * 100:+.1f}")
    print("cagr5", cagr(5), "breakeven", [(g, round(breakeven(g) * 100, 2)) for g in (.08, .11, .14)], "margin", margin_equal(), "implied lead", lead())
    print("same growth 11%", offered("V", .11), offered("MA", .11), "lead 1.6", offered("MA", .126))
