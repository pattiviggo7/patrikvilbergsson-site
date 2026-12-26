"""Checks for the in-page dashboards. Called from projects/equity-research/checks.py.

1. dash_data.json was built from the current engines: every grid cell is recomputed here, with the levers applied
   independently of build_data.py (inputs edited in a copy of the CSV dictionaries, not through its helper).
2. The base cells equal the approved Stage 3 to 5 outputs (comparison/data/dashboard.json).
3. er_dash.js run in Node returns the engine answer for a spread of settings, and the comparison toggle reproduces
   the Stage 5 break-even (NextEra on Duke's cost of equity).
"""
import json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "comparison"))
import compare as C  # noqa: E402

PE_KEYS = {"NEE": ["pe_mult", "fpl_pe", "neer_pe"], "DUK": ["pe_mult", "eui_pe", "gas_pe"]}
ROE_KEY = {"NEE": "fpl_roe", "DUK": "util_roe"}
MOD = {"NEE": C.NEE, "DUK": C.DUK}


def engine(tk, scen, coe=0.0, pe=0, roe=0.0, rate=0.0):
    mod = MOD[tk]
    base = mod.load_inputs()
    edits = {"coe_premium": coe, ROE_KEY[tk]: roe, "rate_shock": rate, **{k: pe for k in PE_KEYS[tk]}}
    new = {k: dict(v) for k, v in base.items()}
    for k, dv in edits.items():
        new[k][scen] = base[k][scen] + dv
    orig = mod.load_inputs
    mod.load_inputs = lambda: new
    try:
        return mod.run(scen)
    finally:
        mod.load_inputs = orig


def node(js):
    src = os.path.join(HERE, "er_dash.js").replace("\\", "/")
    data = os.path.join(HERE, "dash_data.json").replace("\\", "/")
    prog = f"const E=require('{src}');const D=require('{data}');console.log(JSON.stringify({js}));"
    out = subprocess.run(["node", "-e", prog], capture_output=True, text=True)
    return json.loads(out.stdout) if out.returncode == 0 else None


def run(check):
    D = json.load(open(os.path.join(HERE, "dash_data.json")))
    S5 = json.load(open(os.path.join(ROOT, "comparison", "data", "dashboard.json")))
    L = D["levers"]
    close = lambda a, b, tol=0.002: a is not None and b is not None and abs(a - b) <= tol  # noqa: E731

    # 1. every valuation cell and every 2030 EPS cell
    for tk in ("NEE", "DUK"):
        bad_v = bad_e = n_v = n_e = 0
        for s in ("bear", "base", "bull"):
            g = D[tk]["scen"][s]
            for i, dc in enumerate(L["coe"]):
                for j, dp in enumerate(L["pe"]):
                    o = engine(tk, s, coe=dc, pe=dp)
                    for k, key in (("fv", "fair_value"), ("ddm", "ddm"), ("pe", "pe_value"), ("sotp", "sotp")):
                        n_v += 1
                        bad_v += not close(g["grid"][k][i][j], o[key])
            for i, dr in enumerate(L["roe"]):
                for j, dq in enumerate(L["rate"]):
                    n_e += 1
                    bad_e += not close(g["eps2030"][i][j], engine(tk, s, roe=dr, rate=dq)["eps"][2030], 0.0002)
            b = engine(tk, s)
            check("dashboard EPS path = engine", all(close(g["eps"][k], b["eps"][y], 0.0002) for k, y in enumerate(D["years"])), f"{tk} {s}")
            check("dashboard case fair value = engine", close(g["fv"], b["fair_value"]), f"{tk} {s}")
        check("dashboard valuation grid = engines", bad_v == 0, f"{tk}: {bad_v} of {n_v} cells differ")
        check("dashboard 2030 EPS grid = engines", bad_e == 0, f"{tk}: {bad_e} of {n_e} cells differ")

    # 2. base cells = the approved Stage 5 outputs
    for tk in ("NEE", "DUK"):
        for s in ("bear", "base", "bull"):
            check("dashboard fair value = Stage 5", close(D[tk]["scen"][s]["fv"], S5["scenario_fv"][tk][s]), f"{tk} {s}")
        for m, k in (("ddm", "ddm"), ("pe", "pe_value"), ("sotp", "sotp"), ("dcf", "dcf"), ("pb", "pb_value")):
            check("dashboard methods = Stage 5", close(D[tk]["scen"]["base"]["methods"][m], S5["methods"][tk][k]), f"{tk} {m}")

    # 3. the JavaScript in Node
    probes = [("NEE", "base", 0.0, 0), ("NEE", "bear", 0.005, -2), ("NEE", "bull", -0.01, 3),
              ("DUK", "base", 0.0, 0), ("DUK", "bear", -0.0025, 1), ("DUK", "bull", 0.01, -3)]
    js = "[" + ",".join(f"E.value(D,'{t}','{s}',{c},{p})" for t, s, c, p in probes) + "]"
    res = node(js)
    check("dashboard JS runs in Node", res is not None, "node failed")
    if res:
        for (t, s, c, p), r in zip(probes, res):
            o = engine(t, s, coe=c, pe=p)
            check("dashboard JS value = engine", close(r["fv"], o["fair_value"]) and close(r["upside"], o["fair_value"] / D[t]["price"] - 1, 1e-4), f"{t} {s} {c} {p}")
    res = node("[E.eps2030(D,'NEE','base',-0.005,0.01),E.eps2030(D,'DUK','bear',0.01,-0.005)]")
    if res:
        check("dashboard JS 2030 EPS = engine", close(res[0]["eps"], engine("NEE", "base", roe=-0.005, rate=0.01)["eps"][2030], 0.0002)
              and close(res[1]["eps"], engine("DUK", "bear", roe=0.01, rate=-0.005)["eps"][2030], 0.0002), str(res))
    res = node("[E.compare(D,'base','base',false,0),E.compare(D,'base','base',true,0),E.compare(D,'bear','bull',false,0)]")
    if res:
        b = S5["breakevens"]
        check("dashboard compare base gap = Stage 5", close(res[0]["gap"], S5["matrix"]["base"]["base"] * -1, 1e-4), f"{res[0]['gap']}")
        check("dashboard compare same COE = Stage 5 break-even", close(res[1]["nee"]["fv"], b["nee_fv_same_coe_as_duk"]) and
              close(res[1]["neeUpside"], b["nee_upside_same_coe_as_duk"], 1e-4) and close(res[1]["nee"]["coe"], res[1]["duk"]["coe"], 1e-6), str(res[1]["nee"]))
        check("dashboard compare matrix cell = Stage 5", close(res[2]["gap"], -S5["matrix"]["bear"]["bull"], 1e-4), f"{res[2]['gap']}")
        check("dashboard says Duke offers more value at base", res[0]["favours"] == "DUK", res[0]["favours"])
    res = node("E.compare(D,'base','base',false,%r)" % S5["breakevens"]["relative_move_at_parity"])
    if res:
        check("dashboard price move at parity closes the gap", abs(res["gap"]) < 1e-3, f"{res['gap']}")
