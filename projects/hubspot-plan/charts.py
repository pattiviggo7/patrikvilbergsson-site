"""Draw the charts and tables on hubspot-plan.html from the Python engine (fpa.py).

    python3 fpa.py && python3 build_model.py && python3 checks.py && python3 charts.py

Each block replaces the text between <!-- chart:NAME --> (or table:NAME) and its closing
marker in the page. Styles come from style.css, so the charts follow the light and dark themes.
"""
from pathlib import Path
import re

import fpa

HERE = Path(__file__).resolve().parent
PAGE = HERE.parent.parent / "hubspot-plan.html"
R = fpa.results()
SC = fpa.run_scenarios()


def svg(name, w, h, title, desc, body):
    return (f'<svg class="chart" viewBox="0 0 {w} {h}" role="img" aria-labelledby="{name}-t {name}-d">\n'
            f'<title id="{name}-t">{title}</title>\n<desc id="{name}-d">{desc}</desc>\n' + "\n".join(body) + "\n</svg>")


def M(v, dp=1):
    return f"{'-' if v < 0 else ''}${abs(v) / 1000:,.{dp}f}M"


# ------------------------------------------------------------------ 1. customers and ARPC paths
def paths():
    W, H = 720, 330
    panels = [("customers_end", "Customers", 280000, 340000, 10000, lambda v: f"{v / 1000:.0f}K",
               fpa.START["customers"], [a["customers_end"] for a in R["actual"]]),
              ("arpc", "Revenue per customer (USD, annualised)", 11500, 12300, 200, lambda v: f"${v:,.0f}",
               fpa.START["arpc"], [a["arpc_reported"] for a in R["actual"]])]
    body = []
    styles = {"Worst": "stroke:var(--ink-soft);stroke-dasharray:4 4", "Base": "stroke:var(--blue)", "Best": "stroke:var(--ink-soft)"}
    for p, (key, title, lo, hi, step, fmt, start, actual) in enumerate(panels):
        x0, x1, y0, y1 = 70 + p * 360, 310 + p * 360, 40, 290

        def X(i):
            return x0 + i * (x1 - x0) / 4

        def Y(v):
            return y1 - (v - lo) / (hi - lo) * (y1 - y0)
        body.append(f'<text class="axis-label" x="{x0 - 60}" y="18">{title}</text>')
        v = lo
        while v <= hi + 1e-9:
            body.append(f'<line class="{"axis" if v == lo else "grid"}" x1="{x0}" x2="{x1}" y1="{Y(v):.1f}" y2="{Y(v):.1f}"/>')
            body.append(f'<text class="tick" x="{x0 - 8}" y="{Y(v) + 4:.1f}" text-anchor="end">{fmt(v)}</text>')
            v += step
        for i, q in enumerate(["Q4 25", "Q1 26", "Q2 26", "Q3 26", "Q4 26"]):
            body.append(f'<text class="tick" x="{X(i):.1f}" y="{y1 + 18}" text-anchor="middle">{q}</text>')
        for name in ("Worst", "Base", "Best"):
            vals = [start] + [r[key] for r in SC[name]]
            pts = " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(vals))
            body.append(f'<polyline class="line" style="{styles[name]};stroke-width:1.8" points="{pts}"><title>{name} case</title></polyline>')
            body.append(f'<text class="lbl" x="{X(4) + 6:.1f}" y="{Y(vals[-1]) + 4:.1f}">{name}</text>')
        vals = [start] + actual
        pts = " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(vals))
        body.append(f'<polyline class="line actual" pathLength="1" points="{pts}"/>')
        for i, v in enumerate(vals[1:], start=1):
            body.append(f'<circle class="mark" cx="{X(i):.1f}" cy="{Y(v):.1f}" r="5"><title>Q{i} 2026 reported: {fmt(v) if key == "arpc" else f"{v:,.0f}"}</title></circle>')
        last = actual[-1]
        if key == "customers_end":
            body.append(f'<text class="lbl big" x="{X(3) + 8:.1f}" y="{Y(last) + 22:.1f}">{last:,.0f}</text>')
        else:
            body.append(f'<text class="lbl big" x="{X(3):.1f}" y="{Y(last) - 12:.1f}" text-anchor="middle">${last:,.0f}</text>')
    a3 = R["actual"][2]
    return svg("ch1", W, H, "Customers tracked the worst case, revenue per customer the best case",
               f"Two line charts, end of 2025 to end of 2026. Left: customers. The base case adds 10,192 a quarter; HubSpot reported "
               f"{a3['customers_end']:,.0f} customers at the end of Q3 2026, close to the worst case path of 311,206. Right: average subscription "
               f"revenue per customer. HubSpot reported ${a3['arpc_reported']:,.0f} in Q3 2026, level with the best case path of $12,037.", body)


# ------------------------------------------------------------------ 2. operating income bridge
def bridge():
    steps = R["bridge"]
    W, H, x0, y0, y1 = 720, 360, 56, 30, 270
    top, bot = 240000, 0

    def Y(v):
        return y1 - (v - bot) / (top - bot) * (y1 - y0)
    body = []
    for v in range(0, 240001, 40000):
        body.append(f'<line class="{"axis" if v == 0 else "grid"}" x1="{x0}" x2="{W - 6}" y1="{Y(v):.1f}" y2="{Y(v):.1f}"/>')
        body.append(f'<text class="tick" x="{x0 - 8}" y="{Y(v) + 4:.1f}" text-anchor="end">${v // 1000}M</text>')
    n = len(steps)
    slot = (W - 6 - x0) / n
    bw = slot * 0.7
    run = 0
    for i, (label, v) in enumerate(steps):
        x = x0 + i * slot + (slot - bw) / 2
        if i in (0, n - 1):
            lo, hi, cls = 0, v, "dot big"
            run = v
        else:
            lo, hi = sorted((run, run + v))
            cls = "dot" if v >= 0 else "dot short"
            run += v
        h = max(Y(lo) - Y(hi), 1.5)
        body.append(f'<rect class="{cls}" style="--i:{i};--dy:0px" x="{x:.1f}" y="{Y(hi):.1f}" width="{bw:.1f}" height="{h:.1f}" rx="2"><title>{label}: {M(v)}</title></rect>')
        txt = M(v) if i in (0, n - 1) else (("+" if v >= 0 else "") + M(v))
        body.append(f'<text class="lbl{" big" if i in (0, n - 1) else ""}" x="{x + bw / 2:.1f}" y="{Y(hi) - 7:.1f}" text-anchor="middle">{txt}</text>')
        words = label.replace("Higher revenue per customer", "Higher price").replace("Services revenue", "Services").replace("Lower gross margin", "Gross margin").replace("Restructuring", "Other").split(" ")
        lines = [" ".join(words[:2]), " ".join(words[2:])] if len(words) > 2 else [" ".join(words[:1]), " ".join(words[1:])]
        for j, t in enumerate(l for l in lines if l):
            body.append(f'<text class="tick" x="{x + bw / 2:.1f}" y="{y1 + 18 + j * 14}" text-anchor="middle">{t}</text>')
    rev = sum(v for k, v in steps[1:4])
    cost = sum(v for k, v in steps[4:-1])
    body.append(f'<text class="lbl" x="{x0 + 1.5 * slot + slot / 2:.1f}" y="{y1 + 58}" text-anchor="middle">Revenue side {M(rev)}</text>')
    body.append(f'<line class="grid" x1="{x0 + slot + 6:.1f}" x2="{x0 + 4 * slot - 6:.1f}" y1="{y1 + 44}" y2="{y1 + 44}"/>')
    body.append(f'<text class="lbl" x="{x0 + 6.5 * slot:.1f}" y="{y1 + 58}" text-anchor="middle">Costs and margin {M(cost)}</text>')
    body.append(f'<line class="grid" x1="{x0 + 4 * slot + 6:.1f}" x2="{x0 + 9 * slot - 6:.1f}" y1="{y1 + 44}" y2="{y1 + 44}"/>')
    desc = "Waterfall from budget to actual GAAP operating income, Q1 to Q3 2026: " + "; ".join(f"{k} {M(v)}" for k, v in steps) + "."
    return svg("ch2", W, H, "Costs and margin, not revenue, explain the profit miss", desc, body)


# ------------------------------------------------------------------ tables
NAMES = {"customers_end": "Customers, end of Q3", "arpc": "Revenue per customer (USD)",
         "subscription_revenue": "Subscription revenue", "services_revenue": "Services revenue",
         "total_revenue": "Total revenue", "gross_profit": "Gross profit", "sales_marketing": "Sales and marketing",
         "research_development": "R&amp;D", "general_admin": "G&amp;A", "other_opex": "Restructuring",
         "operating_income": "Operating income (GAAP)"}


def variance_table():
    out = ['<div class="table-wrap">', '<table class="var-table">',
           '<thead><tr><th>Line, Q1 to Q3 2026</th><th class="num">Budget</th><th class="num">Actual</th><th class="num">Variance</th><th class="num">%</th><th>Reading</th></tr></thead>', "<tbody>"]
    for r in R["variance"]:
        if r["period"] != "YTD (Q1 to Q3)":
            continue
        line = r["line"]
        if line == "customers_end":
            f = lambda v: f"{v:,.0f}"
            var = f"{r['variance']:+,.0f}"
        elif line == "arpc":
            f = lambda v: f"{v:,.0f}"
            var = f"{r['variance']:+,.0f}"
        else:
            f = lambda v: f"{v / 1000:,.1f}"
            var = f"{r['variance'] / 1000:+,.1f}"
        var = var.replace("-", "&minus;")
        read = "Favourable" if r["favourable"] else "Unfavourable"
        cls = "fav" if r["favourable"] else "unfav"
        if r["flag"]:
            read += ' <span class="flag">Flag</span>'
        bold = ' style="font-weight:600"' if line in ("total_revenue", "operating_income") else ""
        out.append(f'<tr{bold}><td>{NAMES[line]}</td><td class="num">{f(r["budget"])}</td><td class="num">{f(r["actual"])}</td>'
                   f'<td class="num">{var}</td><td class="num">{f"{r['variance_pct'] * 100:+.1f}".replace("-", "&minus;")}%</td><td class="{cls}">{read}</td></tr>'.replace("+-", "&minus;"))
    out += ["</tbody>", "</table>", "</div>",
            '<p style="font-size:.95rem;color:var(--ink-soft)">USD millions unless stated. Revenue per customer is year to date subscription revenue over average customers, annualised. '
            'Services revenue (2% of revenue) is the only revenue line flagged; the restructuring line is about $1M a quarter.</p>']
    return "\n".join(out).replace("%</td>", "%</td>").replace(">+-", ">&minus;")


def rolling_table():
    g = {x["period"]: x for x in R["fy_guides"]}
    feb = [x for x in R["fy_guides"] if x["issued"] == "2026-02-11"][0]
    nov = [x for x in R["fy_guides"] if x["issued"] == "2026-11-04"][0]
    q4g = R["q4_guide"]
    lo, hi = min(b["beat_pct"] for b in R["beats"]), max(b["beat_pct"] for b in R["beats"])
    rows = [
        ("Q1 to Q3 2026 revenue, reported", M(R["ytd_actual_revenue"])),
        ("Q4 2026 reforecast (Q3 drivers carried forward)", M(R["rolling_q4"]["total_revenue"])),
        ("<strong>Full year 2026, rolling forecast</strong>", f"<strong>{M(R['rolling_fy_revenue'])}</strong>"),
        ("Q4 2026 guidance (4 November 2026)", f"{M(float(q4g['revenue_low']))} to {M(float(q4g['revenue_high']))}"),
        ("Q4 guidance midpoint plus HubSpot's 2026 beat range (1.6% to 2.5%)", f"{M(q4g['mid'] * (1 + lo))} to {M(q4g['mid'] * (1 + hi))}"),
        ("Full year guidance (4 November 2026)", f"{M(float(nov['revenue_low']))} to {M(float(nov['revenue_high']))}"),
        ("Full year guidance (11 February 2026)", f"{M(float(feb['revenue_low']))} to {M(float(feb['revenue_high']))}"),
        ("My February budget (base case)", M(R["scenarios"]["Base"]["revenue"])),
    ]
    out = ['<div class="table-wrap">', '<table class="text-cells">', '<thead><tr><th>Revenue</th><th class="num">USD</th></tr></thead>', "<tbody>"]
    out += [f'<tr><td>{a}</td><td class="num">{b}</td></tr>' for a, b in rows]
    out += ["</tbody>", "</table>", "</div>"]
    return "\n".join(out)


page = PAGE.read_text()
for kind, name, html in (("chart", "paths", paths()), ("chart", "bridge", bridge()),
                         ("table", "variance", variance_table()), ("table", "rolling", rolling_table())):
    pat = re.compile(rf"(<!-- {kind}:{name} -->\n).*?(<!-- /{kind}:{name} -->)", re.S)
    assert pat.search(page), name
    page = pat.sub(lambda m_: m_.group(1) + html + "\n" + m_.group(2), page)
PAGE.write_text(page)
print("charts written to", PAGE.name)
