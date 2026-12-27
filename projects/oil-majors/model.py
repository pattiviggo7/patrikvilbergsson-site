"""US oil majors: which long run oil price does each share price need? (ExxonMobil, Chevron, ConocoPhillips)

One free cash flow model for three companies. Each starts from management's own cash flow plan at management's own
planning price, haircuts the growth in that plan, and moves cash flow away from the planning price with the
sensitivity to Brent. Because cash flow is linear in the oil price, the long run Brent price that makes the model
equal to the share price has a closed form: no goal seek.

    python3 model.py
"""
import csv, os

HERE = os.path.dirname(os.path.abspath(__file__))
COS = ["XOM", "CVX", "COP"]
NAMES = {"XOM": "ExxonMobil", "CVX": "Chevron", "COP": "ConocoPhillips"}
SCEN = ["bear", "base", "bull"]
YEARS = list(range(2027, 2036))
PLAN = [2027, 2028, 2029, 2030]


def rows():
    with open(os.path.join(HERE, "data", "inputs.csv")) as f:
        return list(csv.DictReader(f))


_ROWS = rows()


def inputs(co, scen="base", **over):
    d = {r["key"]: float(r[scen]) for r in _ROWS if r["company"] in ("ALL", co)}
    for k, v in over.items():
        assert k in d, k
        d[k] = v
    return d


def plan_cfo(co, I, y, capex):
    """Operating cash flow at the company's own planning price, after the delivery haircut."""
    if co == "XOM":    # growth in operating cash flow, straight line 2024 to 2030
        return I["base_cf"] + I["delivery"] * I["plan_growth"] * (y - 2024) / 6
    if co == "CVX":    # free cash flow compounds from 2025
        return I["base_cf"] * (1 + I["delivery"] * I["plan_growth"]) ** (y - 2025) + capex
    steps = {2027: 2 / 7, 2028: 3 / 7, 2029: 1.0, 2030: 1.0}   # COP: $1bn a year, then Willow
    f = I["base_cf"] + I["delivery"] * I["plan_growth"] * steps[y]
    return f * ((1 + I["infl"]) if y == 2030 else 1) + capex


def run(co, scen="base", **over):
    I = inputs(co, scen, **over)
    o = {"I": I, "co": co, "scen": scen}
    brent = {2027: I["brent_2027"], 2028: I["brent_2028"]}
    for y in (2029, 2030):
        brent[y] = I["brent_lr"] * (1 + I["infl"]) ** (y - 2026)
    ref = {y: I["ref_price"] * (1 + I["ref_infl"]) ** (y - I["ref_year"]) for y in PLAN}
    capex = {y: I["capex_2027"] if y == 2027 else I["capex_lt"] for y in PLAN}
    sens = {y: I["sens"] * (1 + I["sens_g"]) ** (y - 2026) for y in PLAN}
    base = {y: plan_cfo(co, I, y, capex[y]) for y in PLAN}
    wind = {y: I["windfall_2027"] if y == 2027 else 0.0 for y in PLAN}
    cfo = {y: base[y] + sens[y] * (brent[y] - ref[y]) + wind[y] for y in PLAN}
    iat = I["interest"] * (1 - I["tax"])
    capex = {y: v * (1 + I["overrun"]) for y, v in capex.items()}
    fcf = {y: cfo[y] - capex[y] for y in PLAN}
    fcff = {y: fcf[y] + iat for y in PLAN}
    for y in range(2031, 2036):
        fcff[y] = fcff[y - 1] * (1 + I["g2"])
    # discount rate
    mcap = I["price"] * I["shares"]
    ke = I["rf"] + I["beta"] * I["erp"]
    wd = I["debt"] / (I["debt"] + mcap)
    wacc = (1 - wd) * ke + wd * I["kd"] * (1 - I["tax"])
    wacc += I["wacc_shift"]
    df = {y: (1 + wacc) ** -(y - 2026) for y in YEARS}
    tv = fcff[2035] * (1 + I["g_term"]) / (wacc - I["g_term"])
    pv_plan = sum(fcff[y] * df[y] for y in PLAN)
    pv_fade = sum(fcff[y] * df[y] for y in range(2031, 2036))
    pv_tv = tv * df[2035]
    ev = pv_plan + pv_fade + pv_tv
    nci = max(I["nci_book"], 15 * I["nci_earn"])
    eq = ev - (I["debt"] - I["cash"]) - nci
    fv = eq / I["shares"]
    # value of one more real dollar of long run Brent, per share (closed form)
    m2030 = sum(((1 + I["g2"]) ** (y - 2030)) * df[y] for y in range(2031, 2036)) + \
        (1 + I["g2"]) ** 5 * (1 + I["g_term"]) / (wacc - I["g_term"]) * df[2035]
    slope = (sens[2029] * (1 + I["infl"]) ** 3 * df[2029] +
             sens[2030] * (1 + I["infl"]) ** 4 * (df[2030] + m2030)) / I["shares"]
    implied = I["brent_lr"] + (I["price"] - fv) / slope
    be = {y: ref[y] - (base[y] + wind[y] - capex[y]) / sens[y] for y in PLAN}   # Brent at which free cash flow is zero
    o.update(brent=brent, ref=ref, capex=capex, sens=sens, plan=base, windfall=wind, cfo=cfo, fcf=fcf, fcff=fcff, mcap=mcap,
             ke=ke, wd=wd, wacc=wacc, df=df, tv=tv, pv_plan=pv_plan, pv_fade=pv_fade, pv_tv=pv_tv, ev=ev, nci=nci,
             net_debt=I["debt"] - I["cash"], equity=eq, fair_value=fv, upside=fv / I["price"] - 1, slope=slope, m2030=m2030,
             implied=implied, breakeven=be, fcf_yield_2030=fcf[2030] / mcap, tv_share=pv_tv / ev,
             ev_market=mcap + I["debt"] - I["cash"] + nci)
    return o


def dividend_breakeven(o, y):
    """Brent (nominal, year y) at which free cash flow pays the ordinary dividend at today's rate and share count."""
    I = o["I"]
    return o["breakeven"][y] + I["dps"] * I["shares"] / o["sens"][y]


def real(o, brent, y):
    return brent / (1 + o["I"]["infl"]) ** (y - 2026)


def cross_checks(R):
    """Two checks that do not enter the fair value: the peers' multiple and the proved reserves alone."""
    dacf = {c: R[c]["cfo"][2028] + R[c]["I"]["interest"] * (1 - R[c]["I"]["tax"]) for c in COS}
    mult = {c: R[c]["ev_market"] / dacf[c] for c in COS}
    out = {}
    for c in COS:
        o, I = R[c], R[c]["I"]
        peer = sum(mult[k] for k in COS if k != c) / 2
        val = (peer * dacf[c] - o["net_debt"] - o["nci"]) / I["shares"]
        res = (I["std_measure"] - o["net_debt"]) / I["shares"]
        out[c] = {"dacf_2028": dacf[c], "ev_dacf": mult[c], "peer_multiple": peer, "multiple_value": val,
                  "reserves_value": res, "reserves_share": res / I["price"]}
    return out


def backtest(co):
    """Do the plan and the oil sensitivity explain the cash the company actually made? Operating cash flow before working
    capital in 2025 and in 2026 (nine months x 4/3), against the plan year moved to the Brent price of that period."""
    I = inputs(co)
    act = {r["period"]: r for r in read("backtest.csv") if r["company"] == co}
    out = {}
    for y, p in ((2025, "FY2025"), (2026, "9M2026")):
        a = act[p]
        k = 1.0 if y == 2025 else 4 / 3
        cfo, capex = float(a["cfo_ex_wc"]) * k, float(a["capex"]) * k
        extra = float(a["refining_excess"]) * k
        if co == "COP":
            plan = I["base_cf"] + (I["delivery"] * I["plan_growth"] / 7 if y == 2026 else 0) + capex
        else:
            plan = plan_cfo(co, I, y, capex)
        ref = I["ref_price"] * (1 + I["ref_infl"]) ** (y - I["ref_year"])
        sens = I["sens"] * (1 + I["sens_g"]) ** (y - 2026)
        model = plan + sens * (float(a["brent"]) - ref) + extra
        out[y] = {"actual": cfo, "plan": plan, "oil": sens * (float(a["brent"]) - ref), "refining": extra, "model": model, "gap": cfo - model,
                  "gap_pct": cfo / model - 1, "brent": float(a["brent"]), "ref": ref}
    return out


def read(name):
    with open(os.path.join(HERE, "data", name)) as f:
        return list(csv.DictReader(f))


# Each entry changes one judgement for all three companies; the question is whether the order of the implied prices survives.
ROBUST = [
    ("Base case", {}),
    ("Discount rate 1 point lower", {"wacc_shift": -0.01}),
    ("Discount rate 1 point higher", {"wacc_shift": 0.01}),
    ("Plans delivered in full", {"delivery": 1.0}),
    ("60% of planned growth delivered", {"delivery": 0.6}),
    ("Oil sensitivity a third lower", {"sens": lambda v: v * 2 / 3}),
    ("Oil sensitivity a fifth higher", {"sens": lambda v: v * 1.2}),
    ("No growth after 2035", {"g_term": 0.0}),
    ("No refining windfall in 2027", {"windfall_2027": 0.0}),
    ("Same beta for all three (0.80)", {"beta": 0.80}),
    ("Capex runs 10% over guidance", {"overrun": 0.10}),
]


def robustness():
    out = []
    for name, ch in ROBUST:
        row = {"name": name}
        for c in COS:
            I = inputs(c)
            row[c] = run(c, "base", **{k: (v(I[k]) if callable(v) else v) for k, v in ch.items()})["implied"]
        out.append(row)
    return out


def delivery_needed(co):
    """Share of the growth plan the price needs when the long run oil price is the base $68 (bisection: not linear for Chevron)."""
    I = inputs(co)
    lo, hi = -1.0, 4.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if run(co, "base", delivery=mid)["fair_value"] < I["price"]:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def implied_return(co, brent_lr=None):
    """Discount rate at which the model equals the share price: the return the price offers at the base oil price."""
    I = inputs(co)
    lo, hi = -0.05, 0.10
    kw = {} if brent_lr is None else {"brent_lr": brent_lr}
    for _ in range(80):
        mid = (lo + hi) / 2
        if run(co, "base", wacc_shift=mid, **kw)["fair_value"] > I["price"]:
            lo = mid
        else:
            hi = mid
    return run(co, "base", wacc_shift=(lo + hi) / 2)["wacc"]


def growth_value(co):
    """Value a share of the planned growth still to come (after 2025): base case less the same case with growth stopped at 2025."""
    o, I = run(co), inputs(co)
    if co == "XOM":
        cut = {y: I["delivery"] * I["plan_growth"] * (y - 2025) / 6 for y in PLAN}
    else:
        flat = I["base_cf"]
        cut = {y: o["plan"][y] - I[("capex_2027" if y == 2027 else "capex_lt")] - flat for y in PLAN}
    pv = sum(cut[y] * o["df"][y] for y in PLAN) + cut[2030] * o["m2030"]
    return pv / I["shares"]


def willow_value():
    """ConocoPhillips: value a share of the $4 billion of free cash flow a year planned from Willow in 2029."""
    o, I = run("COP"), inputs("COP")
    step = I["delivery"] * I["plan_growth"] * 4 / 7
    return step * (o["df"][2029] + (1 + I["infl"]) * (o["df"][2030] + o["m2030"])) / I["shares"]


def willow_delay():
    """ConocoPhillips: value a share lost if Willow's first full year moves from 2029 to 2030."""
    o, I = run("COP"), inputs("COP")
    return I["delivery"] * I["plan_growth"] * 4 / 7 * o["df"][2029] / I["shares"]


def tengiz_value(co):
    """Value a share of Tengiz after 2033, when the concession ends: the base case runs it on for ever. Zero cash from 2034 is
    the worst case; the talks are about a payment and a larger state stake."""
    o, I = run(co), inputs(co)
    late = sum((1 + I["g2"]) ** (y - 2030) * o["df"][y] for y in (2034, 2035))
    tail = (1 + I["g2"]) ** 5 * (1 + I["g_term"]) / (o["wacc"] - I["g_term"]) * o["df"][2035]
    return I["tengiz_fcf"] * (late + tail) / I["shares"]


def shocks(co):
    """Change in base fair value a share for each risk, one at a time."""
    b = run(co)["fair_value"]
    f = lambda **k: run(co, "base", **k)["fair_value"] - b  # noqa: E731
    return {"oil": f(brent_lr=60), "rate": f(wacc_shift=0.01), "plan": f(delivery=0.70), "cost": f(overrun=0.10), "wind": f(windfall_2027=0.0)}


def results():
    return {c: {s: run(c, s) for s in SCEN} for c in COS}


if __name__ == "__main__":
    R = results()
    X = cross_checks({c: R[c]["base"] for c in COS})
    for c in COS:
        for s in SCEN:
            o = R[c][s]
            print(f"{c} {s:5} FV {o['fair_value']:7.2f} vs {o['I']['price']:.2f} ({o['upside']:+.1%}) implied LR Brent {o['implied']:.1f} "
                  f"slope {o['slope']:.2f}/$ WACC {o['wacc']:.2%} TV {o['tv_share']:.0%}")
        o = R[c]["base"]
        print("  plan", {y: round(v / 1e3, 1) for y, v in o["plan"].items()}, "cfo", {y: round(v / 1e3, 1) for y, v in o["cfo"].items()},
              "fcf", {y: round(v / 1e3, 1) for y, v in o["fcf"].items()}, "BE", {y: round(v) for y, v in o["breakeven"].items()}, f"y30 {o['fcf_yield_2030']:.1%}")
        lo, hi = run(c, "base", brent_lr=60)["fair_value"], run(c, "base", brent_lr=76)["fair_value"]
        print(f"  $60 to $76: {lo:.1f} to {hi:.1f}  delivery needed {delivery_needed(c):.0%}  cross", {k: round(v, 2) for k, v in X[c].items()})
        print("  dividend breakeven 2028, 2030 real", [round(real(o, dividend_breakeven(o, y), y), 1) for y in (2028, 2030)])
        print(f"  implied return {implied_return(c):.2%} growth value {growth_value(c):.1f}")
        for y, b in backtest(c).items():
            print("  backtest", y, {k: round(v / 1000 if abs(v) > 200 else v, 2) for k, v in b.items()})
    for r in robustness():
        print(f"{r['name']:36} " + " ".join(f"{c} {r[c]:5.1f}" for c in COS))
    print("Willow", round(willow_value(), 2))
    print("Willow delay", round(willow_delay(), 2), "Tengiz after 2033", {c: round(tengiz_value(c), 2) for c in COS})
    print({c: {k: round(v, 1) for k, v in shocks(c).items()} for c in COS})
