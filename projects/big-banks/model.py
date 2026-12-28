"""The four big US banks: which return on equity does each share price need? (JPMorgan, Bank of America, Wells Fargo, Citigroup)

A bank cannot be valued on free cash flow: debt is its raw material and lending is its capital spending. So the model starts from
tangible common equity and adds the value today of profit above the cost of that equity (residual income). Value is a straight
line in the long run return on tangible common equity (ROTCE), so the return that makes value equal the share price has a closed
form: no goal seek.

    python3 model.py
"""
import csv, os

HERE = os.path.dirname(os.path.abspath(__file__))
COS = ["JPM", "BAC", "WFC", "C"]
NAMES = {"JPM": "JPMorgan Chase", "BAC": "Bank of America", "WFC": "Wells Fargo", "C": "Citigroup"}
SHORT = {"JPM": "JPMorgan", "BAC": "Bank of America", "WFC": "Wells Fargo", "C": "Citigroup"}
SCEN = ["bear", "base", "bull"]
YEARS = [2027, 2028, 2029, 2030, 2031]
FED_TAX = 0.21


def read(name):
    with open(os.path.join(HERE, "data", name)) as f:
        return list(csv.DictReader(f))


_ROWS = read("inputs.csv")


def rows():
    return _ROWS


def inputs(co, scen="base", **over):
    d = {r["key"]: float(r[scen]) for r in _ROWS if r["company"] in ("ALL", co)}
    for k, v in over.items():
        assert k in d or k == "lr", k
        d[k] = v
    return d


def rule(I):
    """Long run ROTCE: halfway between what the bank has done for ten years and what it says it will do."""
    return (I["avg"] + (I["t_lo"] + I["t_hi"]) / 2) / 2 + I["lr_shift"]


def run(co, scen="base", **over):
    I = inputs(co, scen, **over)
    g, tce0 = I["g"], I["tbvps"] * I["shares"]
    lr = I["lr"] if "lr" in I else rule(I)
    ke = I["rf"] + I["beta"] * I["erp"] + I["ke_shift"] + I["dy"]
    nii_move = I["nii_up"] * I["dy"] * 100 if I["dy"] >= 0 else -I["nii_dn"] * I["dy"] * 100
    # 2027 from its parts
    pretax = I["nii"] + I["fees"] - I["exp"] - I["prov"]
    common = pretax * (1 - I["tax"]) - I["pref"]
    begin = {y: tce0 * (1 + g) ** (y - 2027) for y in YEARS}
    avg = {y: b * (1 + g / 2) for y, b in begin.items()}
    r0 = common / avg[2027]
    shock = nii_move * (1 - I["tax"]) / avg[2027]      # a rate move changes the return in every year
    path = {y: r0 + (lr - r0) * (y - 2027) / 4 + shock for y in YEARS}
    earn = {y: path[y] * avg[y] for y in YEARS}
    extra = {y: earn[y] - ke * begin[y] for y in YEARS}  # profit above the cost of equity
    df = {y: (1 + ke) ** -(y - 2026) for y in YEARS}
    pv = sum(extra[y] * df[y] for y in YEARS)
    end = begin[2031] * (1 + g)
    gr = g + I["fade"]                                  # growth of the excess profit after 2031
    ann = (1 + g / 2) * end / (ke - gr) * df[2031]      # value today of one unit of ROTCE after 2031
    pv_tv = (path[2031] * (1 + g / 2) - ke) * end / (ke - gr) * df[2031]
    spare = max(0.0, I["cet1"] - I["req"] - 0.01) * I["rwa"]
    pay = I["excess"] * spare * (1 - I["cash_yield"] / (ke - g))
    normal = pretax * 2.25                              # nine quarters of base case profit before tax
    hit = (normal - I["fed_pretax"]) * (1 - FED_TAX)
    eq = tce0 + pv + pv_tv + pay - I["stress"] * hit
    fv = eq / I["shares"]
    slope = (sum((y - 2027) / 4 * avg[y] * df[y] for y in YEARS) + ann) / I["shares"]   # dollars a share for a ROTCE of 100%
    implied = path[2031] + (I["price"] - fv) / slope
    return {"I": I, "co": co, "scen": scen, "lr": lr, "ke": ke, "tce0": tce0, "pretax": pretax, "common": common, "r2027": path[2027], "path": path,
            "begin": begin, "earn": earn, "extra": extra, "df": df, "ann": ann, "nii_move": nii_move, "pv": pv, "pv_tv": pv_tv, "spare": spare, "pay": pay, "hit": hit, "hit_ps": hit / I["shares"],
            "equity": eq, "fair_value": fv, "upside": fv / I["price"] - 1, "slope": slope / 100, "implied": implied, "mcap": I["price"] * I["shares"],
            "ptbv": I["price"] / I["tbvps"], "target": (I["t_lo"] + I["t_hi"]) / 2, "eps2027": common / I["shares"], "pe2027": I["price"] / (common / I["shares"]),
            "tv_share": pv_tv / eq, "end": end}


def implied_return(co, lr=None):
    """The yearly return the price offers if the bank earns lr for good (base rule when lr is None)."""
    I = inputs(co)
    lo, hi = -0.045, 0.10
    kw = {} if lr is None else {"lr": lr}
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if run(co, ke_shift=mid, **kw)["fair_value"] > I["price"] else (lo, mid)
    return run(co, ke_shift=(lo + hi) / 2)["ke"]


OWN_BETA = {"JPM": 1.03, "BAC": 1.19, "WFC": 1.24, "C": 1.15}    # StockAnalysis (2026)
ROBUST = [
    ("Base case", {}),
    ("Cost of equity 1 point lower", {"ke_shift": -0.01}),
    ("Cost of equity 1 point higher", {"ke_shift": 0.01}),
    ("Industry beta of 0.76", {"beta": 0.76}),
    ("Each bank's own published beta", {"beta": OWN_BETA}),
    ("Growth of 3%", {"g": 0.03}),
    ("Growth of 5%", {"g": 0.05}),
    ("Excess profit stops growing in 2031", {"fade": -0.04}),
    ("Spare capital paid out at once", {"excess": 1.0}),
    ("Provisions a third higher in 2027", {"prov": lambda v: v * 4 / 3}),
    ("Half of the Fed's severe recession", {"stress": 0.5}),
]


def robustness():
    out = []
    for name, ch in ROBUST:
        row = {"name": name}
        for c in COS:
            I = inputs(c)
            o = run(c, **{k: v(I[k]) if callable(v) else v[c] if isinstance(v, dict) else v for k, v in ch.items()})
            row[c] = o["implied"]
        out.append(row)
    return out


def bar_history(co):
    """The return each year end price needed, with that year's Treasury yield and equity premium, and the average ROTCE of the next
    three years (fewer at the end). Steady state: price / book = (ROTCE - g) / (cost of equity - g). Growth: Treasury less 1 point."""
    I = inputs(co)
    H = [r for r in read("history.csv") if r["company"] == co]
    if not H[0]["mcap"]:
        return []
    mk = {r["year"]: r for r in read("market.csv")}
    roe = {int(r["year"]): float(r["rotce"]) for r in H}
    sh = {}
    out = []
    for r in H:
        y, m = int(r["year"]), mk[r["year"]]
        rf, erp = float(m["treasury"]), float(m["erp"])
        ke, g = rf + I["beta"] * erp, rf - 0.01
        tce = float(r["tce"])
        pb = float(r["mcap"]) / tce
        need = (pb * (ke - g) + g) / (1 + g / 2)
        nxt = [roe[k] for k in range(y + 1, min(y + 4, 2026))]
        out.append({"year": y, "pb": pb, "ke": ke, "need": need, "next": sum(nxt) / len(nxt) if nxt else None, "n": len(nxt), "rotce": roe[y]})
    return out


def peers():
    """Price to tangible book against ROTCE for nine banks, and where the line puts the four."""
    pts = [{"t": r["ticker"], "name": r["name"], "pb": float(r["price"]) / float(r["tbvps"]), "roe": float(r["rotce"])} for r in read("peers.csv")]
    ytd = {r["company"]: float(r["rotce"]) for r in read("ytd.csv")}
    pts = [{"t": c, "name": SHORT[c], "pb": run(c)["ptbv"], "roe": ytd[c]} for c in COS] + pts
    n = len(pts)
    mx, my = sum(p["roe"] for p in pts) / n, sum(p["pb"] for p in pts) / n
    b = sum((p["roe"] - mx) * (p["pb"] - my) for p in pts) / sum((p["roe"] - mx) ** 2 for p in pts)
    a = my - b * mx
    r2 = 1 - sum((p["pb"] - a - b * p["roe"]) ** 2 for p in pts) / sum((p["pb"] - my) ** 2 for p in pts)
    out = {p["t"]: {**p, "line": a + b * p["roe"]} for p in pts}
    for c in COS:
        out[c]["value"] = out[c]["line"] * inputs(c)["tbvps"]
    return {"a": a, "b": b, "r2": r2, "n": n, "pts": out}


def shocks(co):
    """Change in base value a share for each risk, one at a time."""
    b = run(co)["fair_value"]
    I = inputs(co)
    f = lambda **k: run(co, **k)["fair_value"] - b  # noqa: E731
    return {"recession": f(stress=1.0), "roe": f(lr_shift=-0.01), "ke": f(ke_shift=0.01), "up": f(dy=0.01), "down": f(dy=-0.01), "avg": f(lr=I["avg"]), "target": f(lr=(I["t_lo"] + I["t_hi"]) / 2)}


def results():
    return {c: {s: run(c, s) for s in SCEN} for c in COS}


if __name__ == "__main__":
    R = results()
    for c in COS:
        for s in SCEN:
            o = R[c][s]
            print(f"{c:4}{s:5} FV {o['fair_value']:7.2f} vs {o['I']['price']:.2f} ({o['upside']:+.1%}) lr {o['lr']:.1%} needs {o['implied']:.1%} 2027 {o['r2027']:.1%} EPS27 {o['eps2027']:.2f} "
                  f"P/TBV {o['ptbv']:.2f} slope {o['slope']:.2f} ke {o['ke']:.2%} tv {o['tv_share']:.0%} hit {o['hit_ps']:.1f} spare {o['spare']/1000:.0f}bn")
        o = R[c]["base"]
        print("   target", o["target"], f"ret base {implied_return(c):.2%} at target {implied_return(c, o['target']):.2%}", {k: round(v, 1) for k, v in shocks(c).items()})
    for r in robustness():
        print(f"{r['name']:38}", " ".join(f"{c} {r[c]:.1%} ({(r[c] - R[c]['base']['target']) * 100:+.1f})" for c in COS))
    for c in ("JPM", "BAC"):
        for h in bar_history(c):
            print(c, h["year"], f"P/TBV {h['pb']:.2f} need {h['need']:.1%} next {h['next'] or 0:.1%} ({h['n']}) ke {h['ke']:.1%}")
    p = peers()
    print({k: round(p[k], 3) for k in ("a", "b", "r2")}, {t: (round(v["pb"], 2), round(v["line"], 2), round(v.get("value", 0), 1)) for t, v in p["pts"].items()})
