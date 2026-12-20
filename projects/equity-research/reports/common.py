"""Sections shared by the NextEra and Duke reports: history, forecast, valuation, scenarios, peers, assumptions."""
import csv, os, sys

from lib import NUM as NUMRE, ROOT, esc

sys.path.insert(0, os.path.join(ROOT, "comparison"))
import compare as C  # noqa: E402

SCEN = C.SCEN
YEARS = C.YEARS
SD = os.path.join(ROOT, "shared", "data")


def db_rows(t):
    db = {(r["ticker"], r["period"]): r for r in csv.DictReader(open(os.path.join(SD, "database.csv")))}
    disc = {(r["ticker"], r["period"], r["metric"]): r["value"] for r in csv.DictReader(open(os.path.join(SD, "company_disclosures.csv")))}
    return db, disc


def history(d, t):
    db, disc = db_rows(t)
    per = [f"FY{y}" for y in range(2021, 2026)] + ["9M2026"]
    g = lambda p, k: (float(db[(t, p)][k]) if db[(t, p)][k] not in ("", None) else None)
    src = f"{t} 10-K and 10-Q XBRL (Stage 2 database)"
    lines = [("Revenue ($m)", "revenue", 1e6, "m"), ("Operating income ($m)", "operating_income", 1e6, "m"),
             ("Net income to common ($m)", "ni_common", 1e6, "m"), ("Diluted EPS, GAAP ($)", "eps_diluted", 1, "x"),
             ("Dividends declared per share ($)", "dps_declared", 1, "x"), ("Operating cash flow ($m)", "cfo", 1e6, "m"),
             ("Capital expenditure ($m)", "capex", 1e6, "m"), ("Total debt ($m)", "total_debt", 1e6, "m"),
             ("Shareholders' equity ($m)", "equity", 1e6, "m")]
    rows = []
    for lab, k, sc, kind in lines:
        r = [lab]
        for p in per:
            v = g(p, k) if (t, p) in db else None
            r.append(d.n(v / sc, kind, src) if v is not None else "")
        rows.append(r)
    r = ["Adjusted EPS ($), company basis"]
    for p in per:
        v = disc.get((t, p.replace("9M2026", "9M2026"), "adjusted_eps"))
        if t == "NEE" and p == "9M2026":
            v = sum(float(disc[(t, f"Q{q} 2026", "adjusted_eps")]) for q in (1, 2, 3))
        r.append(d.n(float(v), "x", "company earnings releases") if v not in (None, "") else "")
    rows.insert(4, r)
    return d.table(["", "2021", "2022", "2023", "2024", "2025", "9M 2026"], rows)


def forecast_table(d, o, t, lines):
    head = ["", "2025A", "2026E", "2027E", "2028E", "2029E", "2030E"]
    rows = []
    for lab, key, kind, first in lines:
        r = [lab, d.n(first, kind) if first is not None else ""]
        for y in YEARS:
            v = o[key][y] if isinstance(o[key], dict) else None
            r.append(d.n(v, kind) if v is not None else "")
        rows.append(r)
    return d.table(head, rows)


def valuation_table(d, o, I):
    P = I["price"]
    rows = []
    for lab, k, w in (("Three stage dividend discount model", "ddm", I["w_ddm"]), ("Forward P/E on 2027E EPS", "pe_value", I["w_pe"]),
                      ("Sum of the parts on 2027E earnings", "sotp", I["w_sotp"])):
        rows.append([lab, d.n(o[k], "usd"), d.n(w, "pct0"), d.n(o[k] / P - 1, "spct")])
    rows.append(["Weighted fair value", d.n(o["fair_value"], "usd"), d.n(1.0, "pct0"), d.n(o["upside"], "spct")])
    for lab, k in (("FCFE DCF (cross check)", "dcf"), ("Justified P/B with sustainable growth (cross check)", "pb_value")):
        rows.append([lab, d.n(o[k], "usd"), "", d.n(o[k] / P - 1, "spct")])
    return d.table(["Method", "Value per share", "Weight", "vs price"], rows, tot=[3])


def coe_table(d, I, o):
    rows = [["10 year Treasury yield, 18 Dec 2026", d.n(I["rf"], "pct2", "U.S. Treasury"), "Market"],
            [f"Beta (Power industry {d.s('0.48', 'Damodaran (2026a)')}, Blume adjusted)", d.n(I["beta"], "x", "Damodaran"), "Assumption"],
            ["Implied equity risk premium, 1 Dec 2026", d.n(I["erp"], "pct2", "Damodaran"), "Market"],
            ["Company premium", d.n(I["coe_premium"], "pct2"), "Assumption"],
            ["Cost of equity", d.n(o["coe"], "pct2"), "Estimate"],
            ["Return implied by today's price in the same DDM", d.n(o["implied_coe"], "pct2"), "Estimate"]]
    return d.table(["Building block", "Value", "Label"], rows, num_from=1, tot=[4])


def ddm_grid(d, mod, o, I):
    ks = [o["coe"] + x for x in (-0.01, -0.005, 0, 0.005, 0.01)]
    gs = [I["g_term"] + x for x in (-0.01, -0.005, 0, 0.005, 0.01)]
    rows = []
    for k in ks:
        r = [d.n(k, "pct")]
        for g in gs:
            if mod.__name__ == "nee_model":
                v = mod.ddm_value(o["dps"][2026], o["dps"], I["g2"], g, k)
            else:
                v = mod.ddm_value(o["dps"], I["g2"], g, k)
            r.append(d.n(v, "usd0"))
        rows.append(r)
    return d.table(["Cost of equity \\ terminal growth"] + [d.n(g, "pct") for g in gs], rows)


def pe_grid(d, R, I):
    mults = [I["pe_mult"] + x for x in (-3, -2, -1, 0, 1, 2, 3)]
    rows = []
    for s in SCEN:
        rows.append([f"{s.title()} 2027E EPS {d.n(R[s]['eps'][2027], 'usd')}"] + [d.n(R[s]["eps"][2027] * m, "usd0") for m in mults])
    return d.table(["P/E on 2027E"] + [d.n(m, "x1") for m in mults], rows)


def scenario_table(d, R, I_all, lines):
    rows = []
    for lab, key, kind in lines:
        r = [lab]
        for s in SCEN:
            v = I_all[key][s] if key in I_all else R[s][key]
            r.append(d.n(v, kind))
        rows.append(r)
    return d.table(["", "Bear", "Base", "Bull"], rows)


def peers_table(d):
    prices = {r["ticker"]: float(r["value"]) for r in csv.DictReader(open(os.path.join(SD, "market_inputs.csv"))) if r["item"] == "share_price_close"}
    rows = []
    for p in csv.DictReader(open(os.path.join(SD, "peer_guidance.csv"))):
        px, e6 = prices[p["ticker"]], float(p["eps_2026"])
        e7 = float(p["eps_2027"]) if p["eps_2027"] else None
        g = float(p["lt_growth"]) if p["lt_growth"] else None
        rows.append([p["ticker"], esc(p["group"]), d.n(px, "usd", "close 18 Dec 2026"), d.n(e6, "usd", p["eps_2026_basis"]), d.n(px / e6, "x1"),
                     d.n(e7, "usd", p["eps_2027_basis"]) if e7 else "", d.n(px / e7, "x1") if e7 else "",
                     d.n(g, "pct0", p["lt_growth_basis"]) if g else ""])
    return d.table(["Ticker", "Group", "Price", "2026 EPS", "P/E 2026", "2027 EPS", "P/E 2027", "LT growth"], rows, num_from=2)


def assumptions_table(d, mod):
    rows = []
    for r in csv.DictReader(open(os.path.join(os.path.dirname(mod.__file__), "data", "inputs.csv"))):
        vals = []
        for s in ("bear", "base", "bull"):
            v = float(r[s])
            u = r["unit"]
            f = (f"{v:.2%}" if abs(v) < 1 and v != 0 else f"{v:g}") if u == "%" else f"{v:,.4g}" if abs(v) < 100 else f"{v:,.0f}"
            vals.append(d.s(f, "inputs.csv"))
        for tok in NUMRE.findall(r["description"]):
            d.s(tok, "inputs.csv description")
        rows.append(["<span class='lab'>" + esc(r["key"]) + "</span>", esc(r["description"]), esc(r["unit"])] + vals + [esc(r["label"])])
    return d.table(["Key", "Assumption or input", "Unit", "Bear", "Base", "Bull", "Label"], rows, num_from=3)


def refs(d, items):
    return "<div class='refs'>" + "".join(f"<p>{esc(x)}</p>" for x in items) + "</div><!--/refs-->"


DISCLAIMER = ("Independent student research prepared for a portfolio. It uses public information only (SEC filings, company releases, "
              "U.S. Treasury and Damodaran data, public share price pages) and states an estimated fair value range, not a rating or price target. "
              "It is not investment advice. Figures marked E are estimates; fiscal 2026 is a guidance year and is never treated as reported.")
