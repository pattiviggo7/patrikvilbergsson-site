"""Charts for the write up, drawn from the validated numbers (called by validate.py --report).

1. The inline SVG on portfolio.html (promised against delivered Sharpe ratio), written between the
   <!-- chart:promise --> markers with the site's chart classes, so it follows the light and dark themes.
2. matplotlib figures for the methodology and validation report in docs/img/.
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

NAVY, SLATE, GOLD, ACCENT, SOFT, RULE, BAD, GOOD = "#101B2B", "#263B54", "#C5A46D", "#7D5F2A", "#4B5A6C", "#D8D0BF", "#A3433A", "#2F6B47"
NAMES = {"current": "Your fixed mix", "equal": "Equal weight", "minVol": "Lowest volatility",
         "maxSharpe": "Max Sharpe", "target": "Target 10% volatility", "limited": "Max Sharpe, 25% cap"}
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9.5, "axes.edgecolor": SOFT, "axes.labelcolor": NAVY,
                     "xtick.color": SOFT, "ytick.color": SOFT, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": RULE, "grid.linewidth": 0.6, "figure.dpi": 150, "savefig.bbox": "tight"})


def svg_promise(jb):
    """Dumbbell chart: promised (hollow) and delivered (filled) Sharpe ratio for each strategy."""
    order = ["maxSharpe", "target", "limited", "minVol", "equal", "current"]
    by = {s["key"]: s for s in jb["out"]}
    W, row, L, R, T = 440, 52, 16, 44, 30
    H = T + row * len(order) + 30
    xmax = 1.5
    x = lambda v: L + (W - L - R) * v / xmax  # noqa: E731
    out = [f'<svg class="chart fit" viewBox="0 0 {W} {H}" role="img" aria-labelledby="chp-t chp-d">',
           '<title id="chp-t">Every optimised strategy promised more than it delivered</title>',
           '<desc id="chp-d">Sharpe ratio promised at each January rebalance and delivered, January 1996 to September 2026. ' +
           "; ".join(f"{NAMES[k]}: promised {by[k]['promised']:.2f}, delivered {by[k]['sharpe']:.2f}" for k in order) + '.</desc>']
    for v in np.arange(0, xmax + 1e-9, 0.5):
        out.append(f'<line class="grid" x1="{x(v):.1f}" x2="{x(v):.1f}" y1="{T - 4}" y2="{H - 26}"/>'
                   f'<text class="tick" x="{x(v):.1f}" y="{H - 8}" text-anchor="middle">{v:.1f}</text>')
    out.append(f'<text class="axis-label" x="{L}" y="14">Sharpe ratio: ○ promised, ● delivered</text>')
    for i, k in enumerate(order):
        s = by[k]
        top = T + row * i
        cy = top + 34
        big = k == "maxSharpe"
        out.append(f'<text class="tick" x="{L}" y="{top + 14:.1f}"'
                   f'{" style=&quot;fill:var(--ink);font-weight:600&quot;" if big else ""}>{NAMES[k]}</text>'.replace("&quot;", '"'))
        out.append(f'<line class="axis" x1="{x(s["sharpe"]):.1f}" x2="{x(s["promised"]):.1f}" y1="{cy:.1f}" y2="{cy:.1f}"/>')
        out.append(f'<circle class="dot short" style="--i:{i};--dy:0px" cx="{x(s["promised"]):.1f}" cy="{cy:.1f}" r="6"><title>Promised {s["promised"]:.2f}</title></circle>')
        out.append(f'<circle class="dot{" big" if big else ""}" style="--i:{i + 6};--dy:0px" cx="{x(s["sharpe"]):.1f}" cy="{cy:.1f}" r="6"><title>Delivered {s["sharpe"]:.2f}</title></circle>')
        lx_d, lx_p = x(s["sharpe"]) - 10, x(s["promised"]) + 10
        out.append(f'<text class="lbl{" big" if big else ""}" style="--i:{i + 8}" x="{lx_d:.1f}" y="{cy + 4:.1f}" text-anchor="end">{s["sharpe"]:.2f}</text>')
        out.append(f'<text class="lbl" style="--i:{i + 8}" x="{lx_p:.1f}" y="{cy + 4:.1f}">{s["promised"]:.2f}</text>')
    out.append("</svg>")
    return "\n".join(out)


def inject(html_path, svg):
    s = Path(html_path).read_text()
    a, b = "<!-- chart:promise -->", "<!-- /chart:promise -->"
    i, j = s.index(a) + len(a), s.index(b)
    Path(html_path).write_text(s[:i] + "\n" + svg + "\n" + s[j:])


def make(c, out, html):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    inject(html, svg_promise(c["jb"]))
    keys, labels, mu, S, rf, d, W = c["keys"], c["labels"], c["mu"], c["S"], c["rf"], c["d"], c["W"]
    lab = [labels[k] for k in keys]

    # 1. Efficient frontier with the capital market line and the objectives
    fig, ax = plt.subplots(figsize=(7.2, 4.6))
    rng = np.random.default_rng(1)
    cl = rng.dirichlet(np.ones(len(keys)) * 0.6, 3000)
    ax.scatter(np.sqrt(np.einsum("ij,jk,ik->i", cl, S, cl)), cl @ mu, s=3, color=SOFT, alpha=0.18, lw=0, label="Random mixes")
    fv = [p["vol"] for p in d["frontier"]]
    fr = [p["ret"] for p in d["frontier"]]
    ax.plot(fv, fr, color=SLATE, lw=2.2, label="Efficient frontier")
    ms = d["maxSharpe"]
    xe = max(fv) * 0.75
    ax.plot([0, xe], [rf, rf + (ms["ret"] - rf) / ms["vol"] * xe], ls=":", color=ACCENT, lw=1.2, label="Capital market line")
    for i, k in enumerate(keys):
        v = np.sqrt(S[i, i])
        ax.scatter(v, mu[i], marker="s", s=18, facecolor="white", edgecolor=SOFT, zorder=3)
        ax.annotate(lab[i], (v, mu[i]), xytext=(4, 2), textcoords="offset points", fontsize=7.5, color=SOFT)
    for name, w in W.items():
        v, r = np.sqrt(w @ S @ w), w @ mu
        col = ACCENT if name == "Your portfolio" else SLATE
        ax.scatter(v, r, s=42, color=col, edgecolor="white", zorder=4)
        ax.annotate(name, (v, r), xytext=(6, -11 if name == "Your portfolio" else 4), textcoords="offset points", fontsize=8, color=NAVY, weight="bold")
    ax.set_xlabel("Volatility (a year)")
    ax.set_ylabel("Expected return (a year)")
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1, 0))
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1, 0))
    ax.set_xlim(0, max(np.sqrt(np.diag(S))) * 1.12)
    ax.set_ylim(0, max(mu) * 1.12)
    ax.set_title("Eight asset mix, July 1990 to September 2026: the frontier and four objectives", loc="left", fontsize=10.5, color=NAVY)
    ax.legend(loc="lower right", frameon=False, fontsize=8)
    fig.savefig(out / "frontier.png")
    plt.close(fig)

    # 2. Weights along the frontier
    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    Wf = np.array([p["w"] for p in d["frontier"]]).T
    cols = [SLATE, ACCENT, SOFT, GOOD, NAVY, "#8FA9C6", GOLD, "#9AA5B1"]
    ax.stackplot(fv, Wf, labels=lab, colors=cols[:len(keys)], alpha=0.9)
    ax.axvline(ms["vol"], color=NAVY, ls="--", lw=1)
    ax.text(ms["vol"], 1.02, "Max Sharpe", fontsize=8, ha="center", color=NAVY)
    ax.set_xlabel("Volatility along the frontier")
    ax.set_ylabel("Weight")
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1, 0))
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1, 0))
    ax.set_ylim(0, 1)
    ax.set_xlim(min(fv), max(fv))
    ax.grid(False)
    ax.legend(loc="center left", bbox_to_anchor=(1.01, 0.5), frameon=False, fontsize=7.5)
    fig.savefig(out / "transition-map.png")
    plt.close(fig)

    # 3. Backtest growth after costs
    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    pb = c["pb"]
    style = {"current": (ACCENT, 1.8), "equal": (SOFT, 1.0), "minVol": (SOFT, 1.0), "maxSharpe": (BAD, 1.8),
             "target": (SOFT, 1.0), "limited": (SLATE, 2.0)}
    for k, v in pb.items():
        wealth = 10000 * np.cumprod(1 + v["series"])
        t = v["index"].to_timestamp()
        ax.plot(t, wealth, color=style[k][0], lw=style[k][1])
        ax.annotate(f"{NAMES[k]} ${wealth[-1] / 1000:.0f}k", (t[-1], wealth[-1]), xytext=(4, 0), textcoords="offset points", fontsize=7.5, color=style[k][0], va="center")
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"${v / 1000:.0f}k"))
    ax.set_title("Walk forward backtest: growth of $10,000 after 10 bp trading costs (pandas and SciPy rebuild)", loc="left", fontsize=10, color=NAVY)
    fig.savefig(out / "backtest-growth.png")
    plt.close(fig)

    # 4. Promised against delivered, with the robustness variants
    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    rob = c["robust"]
    ys = np.arange(len(rob))
    ax.scatter([r["maxSharpe"]["promised"] for r in rob], ys, facecolor="white", edgecolor=BAD, s=30, label="Max Sharpe, promised", zorder=3)
    ax.scatter([r["maxSharpe"]["sharpe"] for r in rob], ys, color=BAD, s=30, label="Max Sharpe, delivered", zorder=3)
    ax.scatter([r["limited"]["sharpe"] for r in rob], ys, color=SLATE, marker="D", s=26, label="Capped, delivered", zorder=3)
    ax.scatter([r["equal"]["sharpe"] for r in rob], ys, color=SOFT, marker="|", s=90, label="Equal weight, delivered", zorder=3)
    for i, r in enumerate(rob):
        ax.plot([r["maxSharpe"]["sharpe"], r["maxSharpe"]["promised"]], [i, i], color=RULE, lw=1, zorder=1)
    ax.set_yticks(ys)
    ax.set_yticklabels([r["variant"] for r in rob], fontsize=7.5)
    ax.invert_yaxis()
    ax.set_xlabel("Sharpe ratio")
    ax.legend(loc="lower right", frameon=False, fontsize=7.5)
    ax.set_title("Robustness: the promise beat delivery in every variant", loc="left", fontsize=10, color=NAVY)
    fig.savefig(out / "robustness.png")
    plt.close(fig)

    # 5. Tail risk: monthly returns of the eight asset mix against a normal curve
    fig, ax = plt.subplots(figsize=(7.2, 3.4))
    p = c["R"].loc["1990-07":"2026-09", keys].values @ W["Your portfolio"]
    ax.hist(p, bins=60, density=True, color=SLATE, alpha=0.55)
    xs = np.linspace(p.min(), p.max(), 300)
    from scipy.stats import norm
    ax.plot(xs, norm.pdf(xs, p.mean(), p.std(ddof=1)), color=ACCENT, lw=1.6, label="Normal, same mean and volatility")
    q = np.percentile(p, 5)
    ax.axvline(q, color=NAVY, ls="--", lw=1)
    ax.axvline(p[p <= q].mean(), color=BAD, ls="--", lw=1)
    ax.text(q, ax.get_ylim()[1] * 0.92, f" VaR 95% {-q:.1%}", fontsize=8)
    ax.text(p[p <= q].mean(), ax.get_ylim()[1] * 0.8, f"CVaR 95% {-p[p <= q].mean():.1%} ", fontsize=8, ha="right", color=BAD)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1, 0))
    ax.set_yticks([])
    ax.legend(frameon=False, fontsize=8, loc="upper right")
    ax.set_title("Your eight asset mix: monthly returns, July 1990 to September 2026", loc="left", fontsize=10, color=NAVY)
    fig.savefig(out / "tail-risk.png")
    plt.close(fig)
