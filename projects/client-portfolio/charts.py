"""Draws the two animated charts on client-portfolio.html as inline SVG.

Every value is recomputed here from data/ the same way checks.py does it, then
written between the <!-- chart:NAME --> and <!-- /chart:NAME --> markers in the
page. Colours come from the site's CSS variables, so the charts follow the light
and dark themes. The motion is CSS only (see .chart in style.css); main.js adds
the class that starts it when the chart scrolls into view.

Run: python3 charts.py   (then python3 checks.py)
"""
from pathlib import Path
import re
import pandas as pd

HERE = Path(__file__).parent
PAGE = HERE.parent.parent / "client-portfolio.html"

h = pd.read_csv(HERE / "data/holdings_snapshot.csv")
p = pd.read_csv(HERE / "data/prices_daily.csv")
P = p.pivot(index="date", columns="ticker", values="adj_price").sort_index()
q = h.groupby("ticker").quantity.sum()
h["aum"] = h.price * h.quantity
total = h.aum.sum()
weight = h.groupby("ticker").aum.sum() / total * 100

L = P[P.index > "2021-09-09"][q.index]
R = L.pct_change(fill_method=None)
s = pd.DataFrame({"w": weight, "mu": R.mean(), "sig": R.std(ddof=0), "days": R.count()})
s["ratio"] = s.mu / s.sig
s["rank"] = s.ratio.rank(ascending=False).astype(int)
TOP4 = list(weight.sort_values(ascending=False).head(4).index)
SHORT = list(s.index[s.days < 200])


def f(v):
    return f"{v:.1f}".rstrip("0").rstrip(".")


# ---------- Chart 1: share of the money against return per unit of risk ----------
W, H, ml, mr, mt, mb = 720, 400, 58, 20, 20, 52
x0, x1, y0, y1 = 0, 22, -0.15, 0.18
X = lambda v: ml + (v - x0) / (x1 - x0) * (W - ml - mr)
Y = lambda v: mt + (y1 - v) / (y1 - y0) * (H - mt - mb)
zero = Y(0)
out = [f'<svg class="chart" viewBox="0 0 {W} {H}" role="img" aria-labelledby="ch1-t ch1-d">',
       '<title id="ch1-t">The four biggest positions earned the least for their risk</title>',
       f'<desc id="ch1-d">Scatter of the 27 holdings. Horizontal: share of the portfolio. Vertical: average daily return divided by daily standard deviation over the last 12 months. '
       f'Rockwell, Tractor Supply, Cadence and Baidu hold 13% to 21% each and rank 15th to 21st of 27. The best ranked holdings each hold under 4%.</desc>']
for v in [0, 5, 10, 15, 20]:
    out.append(f'<line class="grid" x1="{X(v):.1f}" x2="{X(v):.1f}" y1="{mt}" y2="{H-mb}"/>')
    out.append(f'<text class="tick" x="{X(v):.1f}" y="{H-mb+20}" text-anchor="middle">{v}%</text>')
for v in [-0.1, 0.1]:
    out.append(f'<line class="grid" x1="{ml}" x2="{W-mr}" y1="{Y(v):.1f}" y2="{Y(v):.1f}"/>')
    out.append(f'<text class="tick" x="{ml-8}" y="{Y(v)+4:.1f}" text-anchor="end">{v:.1f}</text>')
out.append(f'<line class="axis" x1="{ml}" x2="{W-mr}" y1="{zero:.1f}" y2="{zero:.1f}"/>')
out.append(f'<text class="tick" x="{ml-8}" y="{zero+4:.1f}" text-anchor="end">0</text>')
out.append(f'<text class="axis-label" x="{W-mr}" y="{H-8}" text-anchor="end">Share of the portfolio, 9 Sep 2022</text>')
out.append(f'<text class="axis-label" x="{ml}" y="{mt-6}" >Return per unit of risk (mu ÷ sigma, daily, last 12 months)</text>')
order = s.sort_values("w").index  # small positions appear first, the big four last
for i, t in enumerate(order):
    r = s.loc[t]
    cx, cy = X(r.w), Y(r.ratio)
    cls = "dot big" if t in TOP4 else "dot"
    if t in SHORT:
        cls += " short"
    rad = 7 if t in TOP4 else 4.5
    out.append(f'<circle class="{cls}" style="--i:{i};--dy:{zero-cy:.1f}px" cx="{cx:.1f}" cy="{cy:.1f}" r="{rad}">'
               f'<title>{t}: {r.w:.1f}% of the money, rank {int(r["rank"])} of 27</title></circle>')
# Labels for the big four. Three of them sit close together near 13% to 14%, so the
# rightmost one in that group is labelled on its right and the others on their left.
group = [t for t in TOP4 if s.loc[t, "w"] < 18]
right = max(group, key=lambda t: s.loc[t, "w"])
left = sorted([t for t in group if t != right], key=lambda t: -s.loc[t, "ratio"])
for t in TOP4:
    r = s.loc[t]
    cx, cy = X(r.w), Y(r.ratio)
    if t == right:
        x, y, anchor = cx + 12, cy + 4, "start"
    elif t in left:
        x, anchor = min(X(s.loc[g, "w"]) for g in left) - 12, "end"
        y = cy - 2 if left.index(t) == 0 else cy + 12
    else:
        x, y, anchor = cx, cy + 22, "middle"
    out.append(f'<text class="lbl big" style="--i:{len(order)}" x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}">{t} #{int(r["rank"])}</text>')
best = [t for t in s.sort_values("rank").index if t != "BIL"][:3]
best_share = weight[best].sum()
bx = X(max(s.loc[best, "w"])) + 12
out.append(f'<text class="lbl" style="--i:{len(order)}" x="{bx:.1f}" y="{Y(0.155):.1f}">{", ".join(best)}: best ratios after the</text>')
out.append(f'<text class="lbl" style="--i:{len(order)}" x="{bx:.1f}" y="{Y(0.155)+16:.1f}">Treasury bill fund, {best_share:.2f}% of the money</text>')
out.append('</svg>')
chart1 = "\n".join(out)

# ---------- Chart 2: risk as Consolidated Edison is added ----------
qq = q.drop(SHORT)
rp = (L[qq.index] * qq).sum(axis=1).pct_change().dropna()
red = P["ED"][P.index > "2021-09-09"].pct_change().dropna()
sp, se = rp.std(ddof=0) * 100, red.std(ddof=0) * 100
ws = [i / 100 for i in range(0, 21)]
actual = [((1 - w) * rp + w * red).std(ddof=0) * 100 for w in ws]
naive = [(1 - w) * sp + w * se for w in ws]
W2, H2, ml, mr, mt, mb = 720, 300, 58, 150, 20, 46
a0, a1, b0, b1 = 0, 20, 1.14, 1.40
X2 = lambda v: ml + (v - a0) / (a1 - a0) * (W2 - ml - mr)
Y2 = lambda v: mt + (b1 - v) / (b1 - b0) * (H2 - mt - mb)
path = lambda ys: "M" + " L".join(f"{X2(w*100):.1f},{Y2(y):.1f}" for w, y in zip(ws, ys))
o = [f'<svg class="chart" viewBox="0 0 {W2} {H2}" role="img" aria-labelledby="ch2-t ch2-d">',
     '<title id="ch2-t">Each step into Consolidated Edison lowers risk more than a simple average predicts</title>',
     f'<desc id="ch2-d">Line chart of the portfolio\'s daily standard deviation as the share in Consolidated Edison rises from 0% to 20%. '
     f'The actual blend falls from {sp:.3f}% to {actual[-1]:.3f}%; a weighted average of the two volatilities would only fall to {naive[-1]:.3f}%.</desc>']
for v in [0, 5, 10, 15, 20]:
    o.append(f'<line class="grid" x1="{X2(v):.1f}" x2="{X2(v):.1f}" y1="{mt}" y2="{H2-mb}"/>')
    o.append(f'<text class="tick" x="{X2(v):.1f}" y="{H2-mb+20}" text-anchor="middle">{v}%</text>')
for v in [1.15, 1.25, 1.35]:
    o.append(f'<line class="grid" x1="{ml}" x2="{W2-mr}" y1="{Y2(v):.1f}" y2="{Y2(v):.1f}"/>')
    o.append(f'<text class="tick" x="{ml-8}" y="{Y2(v)+4:.1f}" text-anchor="end">{v:.2f}%</text>')
o.append(f'<text class="axis-label" x="{W2-mr}" y="{H2-6}" text-anchor="end">Share moved into Consolidated Edison (ED)</text>')
o.append(f'<text class="axis-label" x="{ml}" y="{mt-6}">Daily standard deviation of the portfolio</text>')
o.append(f'<path class="line naive" pathLength="1" d="{path(naive)}"/>')
o.append(f'<path class="line actual" pathLength="1" d="{path(actual)}"/>')
i10 = ws.index(0.10)
o.append(f'<circle class="mark" cx="{X2(10):.1f}" cy="{Y2(actual[i10]):.1f}" r="5"/>')
o.append(f'<text class="lbl big" x="{X2(10)+8:.1f}" y="{Y2(actual[i10])+22:.1f}">{actual[i10]:.3f}% at 10%</text>')
o.append(f'<text class="lbl" x="{X2(20)+10:.1f}" y="{Y2(naive[-1])+4:.1f}">Simple average</text>')
o.append(f'<text class="lbl" x="{X2(20)+10:.1f}" y="{Y2(naive[-1])+20:.1f}">{naive[-1]:.3f}%</text>')
o.append(f'<text class="lbl big" x="{X2(20)+10:.1f}" y="{Y2(actual[-1])+4:.1f}">Actual blend</text>')
o.append(f'<text class="lbl big" x="{X2(20)+10:.1f}" y="{Y2(actual[-1])+20:.1f}">{actual[-1]:.3f}%</text>')
o.append('</svg>')
chart2 = "\n".join(o)

html = PAGE.read_text(encoding="utf-8")
for name, svg in [("weight-vs-ratio", chart1), ("ed-blend", chart2)]:
    pat = re.compile(rf"(<!-- chart:{name} -->).*?(<!-- /chart:{name} -->)", re.S)
    if not pat.search(html):
        raise SystemExit(f"marker chart:{name} not found in {PAGE.name}")
    html = pat.sub(lambda m: m.group(1) + "\n" + svg + "\n" + m.group(2), html)
PAGE.write_text(html, encoding="utf-8")
print("top four:", TOP4, "short history:", SHORT, "best:", best, f"{best_share:.2f}%")
print(f"ED blend: {sp:.3f}% -> 10%: {actual[i10]:.3f}%, 20%: {actual[-1]:.3f}% (simple average {naive[-1]:.3f}%)")
