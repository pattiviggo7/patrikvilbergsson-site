"""Stage 6 chart set for the reports, one-pagers and decks (PNG at 200 dpi plus SVG).

Every chart is drawn from the approved engines through comparison/compare.py, so a figure in a chart is the
same figure as in the workbooks. Titles state the finding. Colours: NEE navy, DUK gold, neutral slate.

    python3 shared/charts.py        writes charts/*.png and charts/*.svg and charts/chart_data.json
"""
import json, os, sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "charts")
sys.path.insert(0, os.path.join(ROOT, "comparison"))
import compare as C  # noqa: E402

NAVY, GOLD, SLATE, GREY, LIGHT, RED = "#101B2B", "#C5A46D", "#263B54", "#8A8F98", "#E8E4DA", "#9B3D3D"
COL = {"NEE": NAVY, "DUK": GOLD}
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": GREY, "axes.labelcolor": SLATE, "xtick.color": SLATE, "ytick.color": SLATE,
                     "axes.titleweight": "bold", "axes.titlesize": 12, "axes.titlecolor": NAVY, "axes.titlelocation": "left",
                     "svg.fonttype": "none", "text.parse_math": False})
DATA = {}


def save(fig, name, note=None):
    if note:
        fig.text(0.01, 0.01, note, fontsize=7.5, color=GREY, ha="left", va="bottom")
    fig.tight_layout(rect=(0, 0.04 if note else 0, 1, 1))
    for ext in ("png", "svg"):
        fig.savefig(os.path.join(OUT, f"{name}.{ext}"), dpi=200 if ext == "png" else None)
    plt.close(fig)


def football(ax, t, m, price):
    rows = [("DDM", m["ddm"]), ("P/E 2027E", m["pe_value"]), ("Sum of the parts", m["sotp"]),
            ("FCFE DCF (cross check)", m["dcf"]), ("Justified P/B (cross check)", m["pb_value"])]
    for i, (lab, v) in enumerate(rows):
        ax.barh(i, v, color=COL[t] if i < 3 else LIGHT, edgecolor=COL[t], height=0.6)
        ax.text(v, i, f"  ${v:.0f}", va="center", fontsize=9, color=SLATE)
    ax.axvline(price, color=RED, lw=1.5, ls="--")
    ax.text(price, -0.75, f" Price ${price:.2f}", color=RED, fontsize=9)
    ax.set_yticks(range(len(rows)), [r[0] for r in rows])
    ax.set_ylim(len(rows) - 0.5, -1.1)
    ax.set_xlim(0, max(v for _, v in rows) * 1.25)
    return rows


def company_charts(t, R, M):
    o, m = R["base"], M[t]["base"]
    yrs = [2025] + C.YEARS
    # 1. EPS paths
    fig, ax = plt.subplots(figsize=(7, 3.6))
    eps25 = C.inputs(C.NEE if t == "NEE" else C.DUK)["eps_2025"]
    for s, ls in (("bear", ":"), ("base", "-"), ("bull", "--")):
        ax.plot(yrs, [eps25] + [R[s]["eps"][y] for y in C.YEARS], ls=ls, color=COL[t], lw=2 if s == "base" else 1.3, label=s.title())
        ax.text(2030.1, R[s]["eps"][2030], f"${R[s]['eps'][2030]:.2f}", va="center", fontsize=8.5, color=SLATE)
    ax.set_xticks(yrs)
    ax.set_ylabel("Adjusted EPS ($)")
    ax.legend(frameon=False, loc="upper left")
    g = m["eps_cagr_25_30"]
    ax.set_title(f"{t} EPS grows {g:.1%} a year to 2030 in the base case")
    save(fig, f"{t.lower()}_eps", "2025 reported (non-GAAP); 2026 guidance; 2027 to 2030 model estimates.")
    DATA[f"{t.lower()}_eps"] = {s: {y: R[s]["eps"][y] for y in C.YEARS} for s in C.SCEN}
    # 2. football field
    fig, ax = plt.subplots(figsize=(7, 3.4))
    rows = football(ax, t, m, m["price"])
    ax.set_title(f"{t} worth ${m['fv_low']:.0f} to ${m['fv_high']:.0f} (base ${m['fair_value']:.0f}) vs ${m['price']:.0f} price", fontsize=11)
    ax.set_xlabel("Value per share ($), base case")
    save(fig, f"{t.lower()}_football", "Primary methods (dark) weighted 30% DDM, 40% P/E, 30% sum of the parts. Price: close 18 Dec 2026.")
    DATA[f"{t.lower()}_football"] = dict(rows)
    # 3. leverage
    fig, ax = plt.subplots(figsize=(7, 3.4))
    ax.bar(C.YEARS, [o["debt"][y] / 1000 for y in C.YEARS], color=COL[t], alpha=0.85)
    ax.set_ylabel("Debt ($bn)")
    ax2 = ax.twinx()
    ax2.plot(C.YEARS, [o["debt_to_ebitda"][y] for y in C.YEARS], color=RED, marker="o")
    ax2.set_ylabel("Debt / EBITDA (x)", color=RED)
    ax2.spines["right"].set_visible(True)
    ax2.set_ylim(0, 7)
    ax.set_title(f"{t} debt reaches ${o['debt'][2030] / 1000:.0f}bn by 2030 at {o['debt_to_ebitda'][2030]:.1f}x EBITDA")
    save(fig, f"{t.lower()}_leverage", "Base case model estimates. EBITDA: segment proxy (see methodology).")
    DATA[f"{t.lower()}_leverage"] = {y: [o["debt"][y], o["debt_to_ebitda"][y]] for y in C.YEARS}
    # 4. earnings mix
    fig, ax = plt.subplots(figsize=(7, 3.4))
    if t == "NEE":
        a = [o["fpl_ni"][y] / 1000 for y in C.YEARS]
        b = [o["neer_ni"][y] / 1000 for y in C.YEARS]
        ax.bar(C.YEARS, a, color=NAVY, label="FPL (regulated)")
        ax.bar(C.YEARS, b, bottom=a, color=GREY, label="NEER (contracted and merchant)")
        ax.set_title(f"NEER supplies {1 - m['reg_share_2027']:.0%} of 2027E segment earnings")
    else:
        a = [o["eui_ni"][y] / 1000 for y in C.YEARS]
        b = [o["gas_ni"][y] / 1000 for y in C.YEARS]
        ax.bar(C.YEARS, a, color=GOLD, label="Electric utilities (after Brookfield's share)")
        ax.bar(C.YEARS, b, bottom=a, color=SLATE, label="Gas utilities")
        ax.set_title("Duke's earnings are all rate regulated; growth comes from rate base")
    ax.set_ylabel("Net income ($bn)")
    ax.legend(frameon=False, loc="upper left", fontsize=8.5)
    save(fig, f"{t.lower()}_mix", "Base case model estimates; corporate and parent costs not shown.")
    DATA[f"{t.lower()}_mix"] = {y: [a[i], b[i]] for i, y in enumerate(C.YEARS)}


def comparison_charts(CC):
    M = CC["M"]
    n, d = M["NEE"]["base"], M["DUK"]["base"]
    # 1. method by method gap to price
    labs = [("ddm", "DDM"), ("pe_value", "P/E"), ("sotp", "SOTP"), ("fair_value", "Weighted"), ("dcf", "DCF*"), ("pb_value", "P/B*")]
    fig, ax = plt.subplots(figsize=(7.5, 3.6))
    x = range(len(labs))
    for off, t, mm in ((-0.2, "NEE", n), (0.2, "DUK", d)):
        vals = [mm[k] / mm["price"] - 1 for k, _ in labs]
        ax.bar([i + off for i in x], vals, width=0.4, color=COL[t], label=t)
        for i, v in zip(x, vals):
            ax.text(i + off, v + (0.006 if v >= 0 else -0.006), f"{v:+.0%}", ha="center", va="bottom" if v >= 0 else "top", fontsize=8)
    ax.axhline(0, color=SLATE, lw=0.8)
    lo = min(min(n[k] / n["price"], d[k] / d["price"]) for k, _ in labs) - 1
    ax.set_ylim(lo - 0.04, 0.08)
    ax.set_xticks(list(x), [lab for _, lab in labs])
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    ax.set_ylabel("Value vs price")
    ax.legend(frameon=False)
    ax.set_title("DUK sits closer to fair value on every method but price to book")
    save(fig, "cmp_methods", "Base cases. * cross checks. Prices close 18 Dec 2026.")
    DATA["cmp_methods"] = {k: [n[k] / n["price"] - 1, d[k] / d["price"] - 1] for k, _ in labs}
    # 2. matrix heatmap
    fig, ax = plt.subplots(figsize=(5.4, 3.8))
    mat = [[CC["matrix"][sn][sd] for sd in C.SCEN] for sn in C.SCEN]
    ax.imshow(mat, cmap="RdYlGn", vmin=-0.45, vmax=0.45)
    for i in range(3):
        for j in range(3):
            ax.text(j, i, f"{mat[i][j]:+.0%}", ha="center", va="center", fontsize=11, color=NAVY, fontweight="bold")
    ax.set_xticks(range(3), [f"DUK {s}" for s in C.SCEN])
    ax.set_yticks(range(3), [f"NEE {s}" for s in C.SCEN])
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.set_title("NEE leads only when its case beats DUK's", fontsize=11)
    save(fig, "cmp_matrix", "NEE fair value vs price minus DUK fair value vs price.")
    # 3. shocks
    sh = [s for s in CC["shocks"] if s["key"] != "rate_100"]
    fig, ax = plt.subplots(figsize=(9, 3.8))
    labels = {"rate_100_common": "Debt cost +1 pt\n(2030 EPS)", "coe_50": "Cost of equity +0.5 pt\n(fair value)",
              "roe_50": "Allowed ROE -0.5 pt\n(2030 EPS)", "capex_90": "Capex 10% below plan\n(2030 EPS)",
              "pe_minus1": "Exit P/E -1 turn\n(fair value)"}
    x = range(len(sh))
    for off, t, k in ((-0.2, "NEE", "nee"), (0.2, "DUK", "duk")):
        vals = [s[k] for s in sh]
        ax.bar([i + off for i in x], vals, width=0.4, color=COL[t], label=t)
        for i, v in zip(x, vals):
            ax.text(i + off, v - 0.002, f"{v:.1%}", ha="center", va="top", fontsize=8)
    ax.set_xticks(list(x), [labels[s["key"]] for s in sh], fontsize=8)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    ax.set_ylim(min(min(s["nee"], s["duk"]) for s in sh) * 1.35, 0.005)
    ax.axhline(0, color=SLATE, lw=0.8)
    ax.legend(frameon=False, loc="lower right")
    ax.set_title("NEE is exposed to debt markets; DUK to regulators")
    save(fig, "cmp_shocks", "Equal shocks applied to both base cases; change vs the unshocked base.")
    DATA["cmp_shocks"] = {s["key"]: [s["nee"], s["duk"]] for s in sh}
    # 4. funding need and growth
    fig, axs = plt.subplots(1, 2, figsize=(7.5, 3.4))
    for ax, k, lab, fmt in ((axs[0], "eps_cagr_25_30", "EPS growth 2025 to 2030", "{:.1%}"),
                            (axs[1], "external_to_mcap", "New debt and equity 2026 to 2030\n/ market value", "{:.0%}")):
        vals = [n[k], d[k]]
        ax.bar(["NEE", "DUK"], vals, color=[NAVY, GOLD])
        for i, v in enumerate(vals):
            ax.text(i, v, fmt.format(v), ha="center", va="bottom", fontsize=9)
        ax.set_title(lab, fontsize=10)
        ax.set_yticks([])
        ax.set_ylim(0, max(vals) * 1.25)
        ax.spines["left"].set_visible(False)
    fig.suptitle("NEE's faster growth needs about twice the outside money", x=0.01, ha="left", fontweight="bold", color=NAVY, fontsize=12)
    save(fig, "cmp_growth_funding", "Base cases, model estimates.")
    # 5. scenario ranges
    fig, ax = plt.subplots(figsize=(7.5, 2.8))
    for i, (t, mm) in enumerate((("NEE", M["NEE"]), ("DUK", M["DUK"]))):
        p = mm["base"]["price"]
        lo, ba, hi = (mm[s]["fair_value"] / p - 1 for s in C.SCEN)
        ax.plot([lo, hi], [i, i], color=COL[t], lw=10, solid_capstyle="butt", alpha=0.35)
        ax.plot([ba], [i], "o", color=COL[t], ms=10)
        for v in (lo, ba, hi):
            ax.text(v, i + 0.28, f"{v:+.0%}", ha="center", fontsize=8.5, color=SLATE)
    ax.axvline(0, color=RED, ls="--", lw=1)
    ax.set_yticks([0, 1], ["NEE", "DUK"])
    ax.set_ylim(-0.6, 1.7)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    ax.set_title(f"Upside to bull vs downside to bear: DUK {d['up_down_ratio']:.1f}x, NEE {n['up_down_ratio']:.1f}x")
    save(fig, "cmp_ranges", "Bear, base and bull fair value vs price (close 18 Dec 2026).")
    # 6. Dominion
    dv = CC["dominion"]["base"]
    yrs = [y for y in C.YEARS if dv["pf_eps"][y] is not None]
    fig, ax = plt.subplots(figsize=(7, 3.2))
    ax.plot(C.YEARS, [dv["sa_eps"][y] for y in C.YEARS], color=NAVY, lw=2, label="NEE standalone")
    ax.plot(yrs, [dv["pf_eps"][y] for y in yrs], color=GOLD, lw=2, ls="--", label="Pro forma if Dominion closes")
    for y in yrs:
        ax.text(y, dv["pf_eps"][y] + 0.05, f"{dv['accretion'][y]:+.1%}", ha="center", fontsize=8.5, color=SLATE)
    ax.set_xticks(C.YEARS)
    ax.set_ylabel("EPS ($)")
    ax.legend(frameon=False, loc="upper left")
    ax.set_title(f"Dominion lifts {yrs[0]} EPS {dv['accretion'][yrs[0]]:.1%} but adds only ${abs(dv['prob_weighted_effect']):.2f} a share")
    save(fig, "nee_dominion", "Pending combination; never treated as completed. Base: close end 2027, 80% probability.")


def build():
    os.makedirs(OUT, exist_ok=True)
    CC = C.build()
    company_charts("NEE", CC["R_n"], CC["M"])
    company_charts("DUK", CC["R_d"], CC["M"])
    comparison_charts(CC)
    json.dump(DATA, open(os.path.join(OUT, "chart_data.json"), "w"), indent=1, default=str)
    print("charts:", sorted(f for f in os.listdir(OUT) if f.endswith(".png")))


if __name__ == "__main__":
    build()
