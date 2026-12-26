"""Draws the two line charts on the home page from published project data.

Run from anywhere: python3 projects/site/home_charts.py
It rewrites the lines between the <!-- chart:... --> markers in index.html. checks.py imports
build() and fails if index.html no longer matches the data.

Positions are percentages of the chart box, so one drawing fits every screen width.
"""
import csv, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def rows(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        return list(csv.DictReader(f))

def scale(v0, v1, p0, p1):
    return lambda v: round(p0 + (v - v0) / (v1 - v0) * (p1 - p0), 2)

def points(xs, ys):
    return " ".join(f"{x * 10:.1f},{y * 10:.1f}" for x, y in zip(xs, ys))

def line(cls, xs, ys):
    return f'<polyline class="{cls}" pathLength="1" vector-effect="non-scaling-stroke" points="{points(xs, ys)}"/>'

def area(xs, top, bottom):
    pts = points(xs, top) + " " + points(xs[::-1], bottom[::-1])
    return f'<polygon class="gap" points="{pts}"/>'

def label(cls, x, y, big, small):
    return (f'<i class="dot {cls}" style="left:{x}%;top:{y}%"></i>\n'
            f'<p class="end {cls}" style="left:{x}%;top:{y}%"><b>{big}</b> {small}</p>')

def svg(*parts):
    return '<svg viewBox="0 0 1000 1000" preserveAspectRatio="none" aria-hidden="true" focusable="false">' + "".join(parts) + "</svg>"

def year(x, y):
    return f'<span class="yr" style="left:{x}%">{y}</span>'

def hubspot(x0, x1):
    d = [r for r in rows("projects/hubspot/data/kpi_10k.csv") if int(r["year"]) >= 2019]
    base = next(r for r in d if r["year"] == "2022")
    cust, arpc = (([float(r[k]) / float(base[k]) * 100 for r in d]) for k in ("customers", "avg_subscription_revenue_per_customer_usd"))
    x = scale(2019, 2025, x0, x1)
    y = scale(min(cust), max(cust), 88, 12)
    xs = [x(int(r["year"])) for r in d]
    cy, ay = [y(v) for v in cust], [y(v) for v in arpc]
    return "\n".join([
        svg(area(xs[3:], cy[3:], ay[3:]), line("ln second", xs, ay), line("ln main", xs, cy)),
        label("main", xs[-1], cy[-1], f"+{cust[-1] - 100:.0f}%", "customers"),
        label("second", xs[-1], ay[-1], f"+{arpc[-1] - 100:.0f}%", "revenue per customer"),
        year(xs[0], 2019) + year(xs[3], 2022) + year(xs[-1], 2025)])

def whoop():
    d = rows("projects/whoop/data/paths.csv")
    need, pace = ([float(r["members"]) for r in d if r["series"].startswith(s)] for s in ("Needed", "Today"))
    x, y = scale(2025, 2030, 0, 76), scale(0, max(need), 100, 6)
    xs = [x(v) for v in range(2025, 2031)]
    ny, py = [y(v) for v in need], [y(v) for v in pace]
    return "\n".join([
        svg(area(xs, ny, py), line("ln second", xs, py), line("ln main", xs, ny)),
        label("main", xs[-1], ny[-1], f"{need[-1]:.1f}M", "members needed to justify the price"),
        label("second", xs[-1], py[-1], f"{pace[-1]:.1f}M", "members at today's pace"),
        year(xs[0], 2025) + year(xs[-1], 2030)])

def build():
    return {"hubspot": hubspot(31, 85), "whoop": whoop()}

def current(html, name):
    m = re.search(rf"<!-- chart:{name} -->\n(.*?)\n<!-- /chart:{name} -->", html, re.S)
    return m and m.group(1)

if __name__ == "__main__":
    p = os.path.join(ROOT, "index.html")
    html = open(p, encoding="utf-8").read()
    for name, body in build().items():
        old = current(html, name)
        if old is None: raise SystemExit(f"index.html has no chart:{name} markers")
        html = html.replace(f"<!-- chart:{name} -->\n{old}\n", f"<!-- chart:{name} -->\n{body}\n")
    open(p, "w", encoding="utf-8").write(html)
    print("Home charts written")
