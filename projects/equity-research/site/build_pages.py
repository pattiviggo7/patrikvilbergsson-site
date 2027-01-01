"""Writes the Equity Research hub (equity-research.html, every sector) and the utilities pages: utilities.html, nextera.html,
duke.html, nee-vs-duk.html. The oil pages come from projects/oil-majors/site/build_pages.py, which runs first.

Every figure on these pages comes from the approved engines (through comparison/compare.py) or from a sourced file,
formatted with Doc.n() or registered with Doc.s() / Doc.st(), exactly as in the PDF reports. checks_pages.py extracts
every number from each page and fails on any figure that is not registered.

    python3 projects/equity-research/site/build_pages.py
"""
import csv, html, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ER = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(ER))
sys.path.insert(0, os.path.join(ER, "reports"))
from lib import Doc  # noqa: E402
from common import C, SCEN  # noqa: E402
import build_nextera, build_duke  # noqa: E402

YEARS = C.YEARS
SITE = "https://patrikvilbergsson.com"
esc = html.escape

# ------------------------------------------------------------------ page shell (header and footer as on every page)
sys.path.insert(0, os.path.join(REPO, "projects", "site"))
import shell  # noqa: E402


def head(title, desc, slug, img):
    url = f"{SITE}/{slug}"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url}">
<link rel="icon" href="/favicon.ico" sizes="32x32">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<meta name="theme-color" content="#F9F5EC">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Patrik Vilbergsson">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE}/img/social/{img}.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{esc(title.split(' | ')[0])}, by Patrik Vilbergsson">
<meta name="twitter:card" content="summary_large_image">
<link rel="preload" href="fonts/hanken-grotesk.woff2" as="font" type="font/woff2" crossorigin>
<script>document.documentElement.classList.add("js");try{{if(localStorage.getItem("theme")==="dark")document.documentElement.setAttribute("data-theme","dark")}}catch(e){{}}</script>
<link rel="preload" href="fonts/newsreader-display.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="style.css">
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
{shell.header(slug)}

<main id="main">
"""


PHOTOS = {"NEE": ["wind-wide"], "DUK": ["pylons-wide"], "both": ["wind", "pylons"], "hub": ["tower-1800"]}
SIZES = {"wind-wide": (1500, 1130), "pylons-wide": (1500, 1130), "wind": (900, 1000), "pylons": (800, 1000), "tower-1800": (1500, 1020)}


def cover(key):
    """The opening of a report: a photo on the right (sources in img/photos/SOURCES.md), the text on the left."""
    imgs = "".join(f'<img src="img/photos/{p}.webp" alt="" width="{SIZES[p][0]}" height="{SIZES[p][1]}">' for p in PHOTOS[key])
    return f'<section class="hero photo">\n<div class="cover-photo">{imgs}</div>\n'


def foot(note, dash=True):
    return f"""</main>

{shell.footer("equity-research", f"© <span data-year>2026</span> Patrik Vilbergsson. {note} Visits are counted anonymously, without cookies.")}
<script src="main.js"></script>
{'<script src="projects/equity-research/dashboards/er_dash.js" defer></script>' if dash else ''}
</body>
</html>
"""


DOCS = "projects/equity-research/docs/"


def kb(path):
    return f"{os.path.getsize(os.path.join(REPO, path)) / 1024:,.0f} KB"


def dl(d, label, path, primary=False, download=False):
    return (f'<a class="btn{" primary" if primary else ""}" href="{path}"{" download" if download else ""}>{label} '
            f'<small>{d.s(kb(path), "file size")}</small></a>')


NEUTRAL = ('<p class="note"><strong>An analytical study, not investment advice.</strong> It gives an estimated fair value '
           'range with its assumptions, not a rating, a recommendation or a price target.</p>')


# ------------------------------------------------------------------ inline SVG charts in the site's chart style
def svg_open(vb, cid, title, desc):
    return (f'<svg class="chart" viewBox="{vb}" role="img" aria-labelledby="{cid}-t {cid}-d">\n'
            f'<title id="{cid}-t">{esc(title)}</title>\n<desc id="{cid}-d">{esc(desc)}</desc>\n')


def lines_chart(d, cid, title, desc, series, fmt, lo, hi, step, axis):
    """series: [(name, {year: v}, kind)] kind 'actual' (accent, animated) or 'naive' (dashed)."""
    W, L, R, T, B = 720, 64, 640, 30, 300
    X = lambda i: L + i * (R - L) / (len(YEARS) - 1)  # noqa: E731
    Y = lambda v: B - (v - lo) / (hi - lo) * (B - T)  # noqa: E731
    s = svg_open(f"0 0 {W} 340", cid, title, desc)
    v = lo
    while v <= hi + 1e-9:
        s += f'<line class="grid" x1="{L}" x2="{R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}"/>\n'
        s += f'<text class="tick" x="{L - 8}" y="{Y(v) + 4:.1f}" text-anchor="end">{d.s(fmt(v), "axis")}</text>\n'
        v += step
    for i, y in enumerate(YEARS):
        s += f'<text class="tick" x="{X(i):.1f}" y="{B + 20}" text-anchor="middle">{y}E</text>\n'
    for k, (name, vals, kind) in enumerate(series):
        pts = " ".join(f"{X(i):.1f},{Y(vals[y]):.1f}" for i, y in enumerate(YEARS))
        s += f'<polyline class="line {kind}" pathLength="1" points="{pts}"/>\n'
        yl = Y(vals[YEARS[-1]])
        s += (f'<text class="lbl{" big" if kind == "actual" else ""}" style="--i:{6 + k}" x="{R + 8}" y="{yl + 4:.1f}">'
              f'{esc(name)} {d.n(vals[YEARS[-1]], "usd")}</text>\n')
    s += f'<text class="axis-label" x="{L}" y="16">{esc(axis)}</text>\n'
    return s + "</svg>"


def group_bars(d, cid, title, desc, cats, series, fmt, top, step, axis):
    """series: [(name, [values], cls)] drawn side by side per category."""
    W, L, R, T, B = 720, 64, 700, 30, 290
    Y = lambda v: B - v / top * (B - T)  # noqa: E731
    s = svg_open(f"0 0 {W} 330", cid, title, desc)
    v = 0
    while v <= top + 1e-9:
        s += f'<line class="grid" x1="{L}" x2="{R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}"/>\n'
        s += f'<text class="tick" x="{L - 8}" y="{Y(v) + 4:.1f}" text-anchor="end">{d.s(fmt(v), "axis")}</text>\n'
        v += step
    slot = (R - L) / len(cats)
    bw = slot * 0.7 / len(series)
    for i, c in enumerate(cats):
        x0 = L + i * slot + slot * 0.15
        for j, (name, vals, cls) in enumerate(series):
            x, val = x0 + j * bw, vals[i]
            h = B - Y(val)
            s += (f'<rect class="dot{" " + cls if cls else ""}" style="--i:{i * len(series) + j};--dy:{h:.1f}px" x="{x:.1f}" '
                  f'y="{Y(val):.1f}" width="{bw - 3:.1f}" height="{h:.1f}" rx="2"><title>{esc(name)} {esc(str(c))}</title></rect>\n')
            s += (f'<text class="lbl" style="--i:{i * len(series) + j}" x="{x + (bw - 3) / 2:.1f}" y="{Y(val) - 6:.1f}" '
                  f'text-anchor="middle">{d.n(val, "usd0" if fmt(1).startswith("$") else "pct0")}</text>\n')
        s += f'<text class="tick" x="{x0 + slot * 0.35:.1f}" y="{B + 20}" text-anchor="middle">{esc(str(c))}</text>\n'
    s += f'<text class="axis-label" x="{L}" y="16">{esc(axis)}</text>\n'
    return s + "</svg>"


def range_chart(d, cid, title, desc, rows, price, lo, hi, step):
    """rows: [(label, low, high, mark, cls)]; a bar from low to high (or a dot when low == high) and a white tick at mark."""
    W, L, R, T = 720, 230, 690, 20
    B = T + len(rows) * 56 + 4
    X = lambda v: L + (v - lo) / (hi - lo) * (R - L)  # noqa: E731
    s = svg_open(f"0 0 {W} {B + 30}", cid, title, desc)
    v = lo
    while v <= hi + 1e-9:
        s += (f'<line class="grid" x1="{X(v):.1f}" x2="{X(v):.1f}" y1="{T}" y2="{B}"/>\n'
              f'<text class="tick" x="{X(v):.1f}" y="{B + 18}" text-anchor="middle">{d.s(f"${v:,.0f}", "axis")}</text>\n')
        v += step
    for i, (lab, a, b, mark, cls) in enumerate(rows):
        y = T + 20 + i * 56
        s += f'<text class="tick" x="{L - 12}" y="{y + 14}" text-anchor="end">{esc(lab)}</text>\n'
        if abs(b - a) < 0.01:
            s += (f'<circle class="dot{" " + cls if cls else ""}" style="--i:{i};--dy:0px" cx="{X(a):.1f}" cy="{y + 10}" r="8">'
                  f'<title>{esc(lab)}</title></circle>\n'
                  f'<text class="lbl" style="--i:{i}" x="{X(a):.1f}" y="{y + 36}" text-anchor="middle">{d.n(a, "usd")}</text>\n')
        else:
            s += (f'<rect class="dot{" " + cls if cls else ""}" style="--i:{i};--dy:0px" x="{X(a):.1f}" y="{y}" width="{X(b) - X(a):.1f}" '
                  f'height="20" rx="2" opacity="0.8"><title>{esc(lab)}</title></rect>\n'
                  f'<text class="lbl" style="--i:{i}" x="{X(a) - 6:.1f}" y="{y + 15}" text-anchor="end">{d.n(a, "usd0")}</text>\n'
                  f'<text class="lbl" style="--i:{i}" x="{X(b) + 6:.1f}" y="{y + 15}">{d.n(b, "usd0")}</text>\n')
            if mark is not None:
                s += (f'<line stroke="var(--paper)" stroke-width="3" x1="{X(mark):.1f}" x2="{X(mark):.1f}" y1="{y - 2}" y2="{y + 22}"/>\n'
                      f'<text class="lbl" style="--i:{i}" x="{X(mark):.1f}" y="{y + 36}" text-anchor="middle">base {d.n(mark, "usd")}</text>\n')
    s += (f'<line class="line actual" pathLength="1" x1="{X(price):.1f}" x2="{X(price):.1f}" y1="{T}" y2="{B}"/>\n'
          f'<text class="lbl big" style="--i:8" x="{X(price) + 6:.1f}" y="{T + 8}">Price {d.n(price, "usd")}</text>\n')
    return s + "</svg>"


def pair_bars(d, cid, title, desc, rows, lo, hi, step, names=("NextEra", "Duke")):
    """rows: [(label, a, b)] percentages; NextEra in the upper bar, Duke in the lower."""
    W, L, R, T = 720, 290, 650, 16
    B = T + len(rows) * 52 + 4
    X = lambda v: L + (v - lo) / (hi - lo) * (R - L)  # noqa: E731
    s = svg_open(f"0 0 {W} {B + 30}", cid, title, desc)
    v = lo
    while v <= hi + 1e-9:
        s += (f'<line class="grid" x1="{X(v):.1f}" x2="{X(v):.1f}" y1="{T}" y2="{B}"/>\n'
              f'<text class="tick" x="{X(v):.1f}" y="{B + 18}" text-anchor="middle">{d.s(f"{round(v, 6) + 0:.0%}", "axis")}</text>\n')
        v += step
    s += f'<line class="axis" x1="{X(0):.1f}" x2="{X(0):.1f}" y1="{T}" y2="{B}"/>\n'
    for i, (lab, a, b) in enumerate(rows):
        y = T + 8 + i * 52
        s += f'<text class="tick" x="{L - 12}" y="{y + 18}" text-anchor="end">{esc(lab)}</text>\n'
        for j, (val, cls, nm) in enumerate(((a, "", names[0]), (b, "big", names[1]))):
            yy = y + j * 18
            x0, x1 = sorted((X(0), X(val)))
            s += (f'<rect class="dot{" " + cls if cls else ""}" style="--i:{i * 2 + j};--dy:0px" x="{x0:.1f}" y="{yy}" '
                  f'width="{max(1.5, x1 - x0):.1f}" height="15" rx="2"><title>{nm}: {esc(lab)}</title></rect>\n')
            tx, anc = (x0 - 6, "end") if val < 0 else (x1 + 6, "start")
            s += f'<text class="lbl{" big" if cls else ""}" style="--i:{i * 2 + j}" x="{tx:.1f}" y="{yy + 12}" text-anchor="{anc}">{d.n(val, "spct")}</text>\n'
    return s + "</svg>"


def fig(cap_strong, cap, svg):
    return (f'<figure class="chart-fig">\n<figcaption><strong>{cap_strong}</strong> {cap}</figcaption>\n'
            f'<div class="chart-scroll">\n{svg}\n</div>\n</figure>\n')


def take(i, h, p):
    return f'<div class="take"><span class="take-n">{i}</span><div><h3>{h}</h3><p>{p}</p></div></div>\n'


def stats(items):
    return '<div class="stats">' + "".join(f"<div><b>{b}</b><span>{s}</span></div>" for b, s in items) + "</div>"


def refs(items):
    return ("<div class='refs'><ul class=\"refs\">" + "".join(f"<li>{esc(x)}</li>" for x in items) + "</ul></div><!--/refs-->")


def brief(rows):
    return ('<h2 style="margin:0 0 1rem">The project in brief</h2>\n<dl class="brief">\n' +
            "".join(f"<div><dt>{a}</dt><dd>{b}</dd></div>\n" for a, b in rows) + "</dl>\n")


def table(head_, rows, num=True):
    h = '<div class="table-wrap"><table><thead><tr>' + "".join(
        f'<th{" class=\"num\"" if i and num else ""}>{esc(x)}</th>' for i, x in enumerate(head_)) + "</tr></thead><tbody>"
    for r in rows:
        h += "<tr>" + "".join(f'<td{" class=\"num\"" if i and num else ""}>{x}</td>' for i, x in enumerate(r)) + "</tr>"
    return h + "</tbody></table></div>"


def how(summary, parts):
    return (f'<details class="how" id="how">\n<summary><b>How I did it</b><small>{summary}</small></summary>\n<div class="how-body">\n'
            + "".join(f'<div class="how-part">\n<h2 style="margin:0 0 .5rem">{t}</h2>\n{b}\n</div>\n' for t, b in parts)
            + "</div>\n</details>\n")


def section(inner, cls="", sid=""):
    return f'<section{f" class=\"{cls}\"" if cls else ""}{f" id=\"{sid}\"" if sid else ""}>\n<div class="wrap">\n{inner}\n</div>\n</section>\n'


TOOLS = ('<div class="meta"><span class="chip">Excel (formula driven models)</span><span class="chip">Python (engines and checks)</span>'
         '<span class="chip">JavaScript</span><span class="chip">SEC EDGAR XBRL</span><span class="chip">DDM, P/E, sum of the parts, DCF</span>'
         '<span class="chip">PowerPoint</span></div>')


def write(stem, d, body):
    path = os.path.join(REPO, stem + ".html")
    open(path, "w", encoding="utf-8").write(body)
    os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
    json.dump(d.reg, open(os.path.join(HERE, "out", stem + ".numbers.json"), "w"), indent=0)
    return path


# ------------------------------------------------------------------ company pages
def company(t, CC):
    M = CC["M"][t]
    R = CC["R_n"] if t == "NEE" else CC["R_d"]
    m, r = M["base"], R["base"]
    mod = C.NEE if t == "NEE" else C.DUK
    I = C.inputs(mod)
    sh = {s["key"]: s for s in CC["shocks"]}
    d = Doc(t)
    n = d.n
    name = "NextEra Energy" if t == "NEE" else "Duke Energy"
    short = "NextEra" if t == "NEE" else "Duke"
    stem = "nextera" if t == "NEE" else "duke"
    file = name.replace(" ", "-")
    model = f"projects/equity-research/{stem}/{stem}_model.xlsx"
    bear, bull = M["bear"], M["bull"]
    eps25 = m["eps_2027"] / (1 + m["eps_cagr_25_30"]) ** 2  # not shown; used for nothing else

    if t == "NEE":
        title = "NextEra Energy: A Great Utility Priced for a Growth Engine It Has to Fund"
        lede = (f"NextEra's price already pays for most of its growth: base fair value is {n(m['fair_value'], 'usd')} against "
                f"{n(m['price'], 'usd')}, because the growth needs {n(m['capex_26_30'], 'bn0')} of capex, {n(m['capex_to_cfo'], 'xx')} operating cash flow.")
        desc = ("Equity research on NextEra Energy (NYSE: NEE) from public SEC filings: FPL and NEER forecast to 2030, funding plan, "
                "dividend discount, P/E and sum of the parts valuation, bear to bull cases and the pending Dominion combination.")
        t1 = (f"FPL is the anchor; NEER supplies {n(1 - m['reg_share_ni_growth'], 'pct0')} of the earnings growth",
              f"Adjusted EPS grows {n(m['eps_cagr_25_30'], 'pct')} a year to {n(r['eps'][2030], 'usd')} in 2030 in the base case. "
              f"The bear case ({n(bear['eps_cagr_25_30'], 'pct')}) cuts NEER delivery and FPL returns; the bull case reaches {n(bull['eps_cagr_25_30'], 'pct')}.")
        t2 = (f"Growth needs {n(m['capex_26_30'], 'bn0')} of capex, {n(m['capex_to_cfo'], 'xx')} operating cash flow",
              f"Debt rises to {n(m['debt_2030'], 'bn0')} by 2030 and new debt and equity equal {n(m['external_to_mcap'], 'pct0')} of today's market value. "
              f"One point on the cost of new and refinanced debt cuts 2030 EPS by {n(abs(sh['rate_100_common']['nee']), 'pct')}.")
    else:
        title = "Duke Energy: Steady Rate Base Growth, Priced Close to What It Is Worth"
        lede = (f"Duke is priced close to its value: base fair value is {n(m['fair_value'], 'usd')} against {n(m['price'], 'usd')}, "
                f"and the main swing factor, North Carolina's allowed return, was settled in November 2026.")
        desc = ("Equity research on Duke Energy (NYSE: DUK) from public SEC filings: six regulated utilities forecast to 2030, "
                "funding plan, dividend discount, P/E and sum of the parts valuation, bear to bull cases and the regulatory calendar.")
        t1 = (f"Earnings grow {n(m['eps_cagr_25_30'], 'pct')} a year, inside the {d.s('5% to 7%', 'DUK guidance')} guidance",
              f"Net plant grows {n(m['ratebase_cagr_25_30'], 'pct')} a year on the {d.s('$103 billion', 'DUK Q3 2026 release')} plan and "
              f"EPS reaches {n(r['eps'][2030], 'usd')} in 2030. Every dollar of earnings is rate regulated.")
        t2 = (f"Capex is {n(m['capex_to_cfo'], 'xx')} operating cash flow, and leverage eases",
              f"Brookfield's stake in Florida, forward equity and units cover most of the equity, so debt / EBITDA falls from "
              f"{n(m['debt_ebitda_2026'], 'xx')} in 2026 to {n(m['debt_ebitda_2030'], 'xx')} in 2030. Half a point less allowed ROE "
              f"cuts 2030 EPS by {n(abs(sh['roe_50']['duk']), 'pct')}: regulators matter more than debt markets.")
    t3 = (f"The price implies a {n(m['implied_coe'], 'pct')} return against a {n(m['coe'], 'pct')} cost of equity",
          f"Dividend discount {n(m['ddm'], 'usd')}, sum of the parts {n(m['sotp'], 'usd')}, P/E {n(m['pe_value'], 'usd')}. "
          f"Bear {n(bear['fair_value'], 'usd')}, bull {n(bull['fair_value'], 'usd')}: upside to the bull case is {n(m['up_down_ratio'], 'x')} times the downside.")

    eps_lo = min(R[s]["eps"][y] for s in SCEN for y in YEARS)
    eps_hi = max(R[s]["eps"][y] for s in SCEN for y in YEARS)
    stp = 0.5 if t == "NEE" else 1.0
    lo_e, hi_e = (int(eps_lo / stp)) * stp, (int(eps_hi / stp) + 1) * stp
    c1 = lines_chart(d, "c1", t1[0], f"Adjusted EPS 2026E to 2030E by case. Base {n(r['eps'][2030], 'usd')} in 2030.",
                     [("Bull", R["bull"]["eps"], "naive"), ("Base", r["eps"], "actual"), ("Bear", R["bear"]["eps"], "naive")],
                     lambda v: f"${v:.2f}", lo_e, hi_e, stp, "Adjusted EPS, dollars a share")
    capex = [r["capex"][y] / 1000 for y in YEARS]
    cfo = [r["cfo"][y] / 1000 for y in YEARS]
    top = 60 if t == "NEE" else 30
    c2 = group_bars(d, "c2", t2[0], f"Capital expenditure against operating cash flow, $ billions, base case, 2026E to 2030E.",
                    [f"{y}E" for y in YEARS], [("Capex", capex, "big"), ("Operating cash flow", cfo, "")],
                    lambda v: f"${v:.0f}bn", top, 10 if t == "NEE" else 5, "$ billions a year, base case")
    lo_v = 10 * int((min(bear["fair_value"], m["ddm"]) - 4) / 10)
    hi_v = 10 * (int(max(bull["fair_value"], m["pe_value"], m["sotp"], m["price"]) / 10) + 1)
    c3 = range_chart(d, "c3", t3[0], f"Value per share under each method against the {n(m['price'], 'usd')} price.",
                     [("Dividend discount", m["ddm"], m["ddm"], None, ""), ("P/E on 2027E", m["pe_value"], m["pe_value"], None, ""),
                      ("Sum of the parts", m["sotp"], m["sotp"], None, ""),
                      ("Fair value range", m["fv_low"], m["fv_high"], m["fair_value"], "big"),
                      ("Bear to bull", bear["fair_value"], bull["fair_value"], None, "")],
                     m["price"], lo_v, hi_v, 10)

    stats_html = stats([(f"{n(m['fv_low'], 'usd0')} to {n(m['fv_high'], 'usd0')}", f"estimated fair value range, base {n(m['fair_value'], 'usd')}"),
                        (n(m["upside"], "spct"), f"base fair value against the {n(m['price'], 'usd')} close on 18 Dec 2026"),
                        (n(m["eps_cagr_25_30"], "pct"), "adjusted EPS growth a year, 2025 to 2030E")])
    downloads = ('<div class="downloads">' + dl(d, "Research report (PDF)", f"{DOCS}{file}-research-report.pdf", True)
                 + dl(d, "One page summary", f"{DOCS}{file}-one-page-summary.pdf") + dl(d, "Excel model", model, download=True)
                 + dl(d, "Slides (PowerPoint)", f"{DOCS}{file}-deck.pptx", download=True)
                 + '<a class="jump" href="#dashboard">Jump to the fair value explorer</a></div>')
    hero = (f'{cover(t)}<div class="wrap stack">\n{shell.logos({"NEE": "nextera", "DUK": "duke"}[t])}\n<p class="eyebrow">Utilities equity research, NYSE: {t}, data to 19 Dec 2026</p>\n'
            f'<h1>{esc(title)}</h1>\n<p class="lede">{lede}</p>\n{stats_html}\n{NEUTRAL}\n{downloads}\n'
            f'<p class="note">Part of a two company study: <a href="nee-vs-duk.html">NextEra or Duke, which pays better for the risk?</a></p>\n</div>\n</section>\n')

    finds = take(1, t1[0], t1[1]) + fig(t1[0] + ".", "Adjusted EPS by case, 2026E to 2030E. The solid line is the base case.", c1)
    finds += take(2, t2[0], t2[1]) + fig(t2[0] + ".", "Capital expenditure (left bar) against operating cash flow, $ billions, base case. The gap is funded with debt and equity.", c2)
    finds += take(3, t3[0], t3[1]) + fig("The price sits " + ("at the top of" if m["upside"] < -0.05 else "inside") + " the value range.",
                                         "Value per share under each weighted method, the fair value range with the base case tick, and the bear to bull spread.", c3)
    if t == "NEE":
        dv = CC["dominion"]["base"]
        finds += take(4, f"Dominion adds {n(dv['accretion'][2028], 'pct')} to 2028 EPS if it closes, but little value",
                      f"The combination is pending (Virginia decides by {d.s('11 Jan 2027', 'NEE Rule 425')}) and is never treated as completed. "
                      f"Weighted at a {n(dv['p_close'], 'pct0')} chance of closing it is worth {n(dv['prob_weighted_effect'], 'susd')} a share; "
                      f"pro forma leverage would be {n(dv['pf_debt_to_ebitda'][2030], 'xx')} in 2030.")
    else:
        finds += take(4, f"North Carolina set {d.s('9.8%', 'NCUC order 16 Nov 2026')} on {d.s('53%', 'NCUC order')} equity from January 2027",
                      f"The rate orders remove the biggest regulatory unknown. Indiana is next: Duke Energy Indiana asked for "
                      f"{d.s('10.2%', 'DEI filing 30 Nov 2026')} on {d.s('54%', 'DEI filing')} equity on {d.s('30 Nov 2026', 'DUK 8-K')}.")
    findings = section('<div class="takes">\n<h2>Key findings</h2>\n' + finds + "</div>")

    dash = section(f'<h2 style="margin:0 0 .5rem">Fair value explorer</h2>\n<p style="max-width:68ch;color:var(--ink-soft)">'
                   f'Pick a case and move the cost of equity, the P/E multiple, the allowed ROE or the cost of new debt. Every value comes from '
                   f'the same model as the report and the Excel workbook, run in advance for each setting.</p>\n'
                   f'<div class="er-dash" data-er-company="{t}"></div>', "band", "dashboard")

    cases = table(["", "Bear", "Base", "Bull"], [
        ["Fair value"] + [n(M[s]["fair_value"], "usd") for s in SCEN],
        ["Against the price"] + [n(M[s]["upside"], "spct") for s in SCEN],
        ["EPS 2027E"] + [n(R[s]["eps"][2027], "usd") for s in SCEN],
        ["EPS growth 2025 to 2030E"] + [n(M[s]["eps_cagr_25_30"], "pct") for s in SCEN],
        ["Debt / EBITDA 2030E"] + [n(R[s]["debt_to_ebitda"][2030], "xx") for s in SCEN],
        ["Cost of equity"] + [n(M[s]["coe"], "pct2") for s in SCEN]])
    roe_key = "fpl_roe" if t == "NEE" else "util_roe"
    roe_txt = "FPL earned ROE" if t == "NEE" else "Utility earned ROE"
    assum = table(["Assumption (base case)", "Value", "Label"], [
        [roe_txt, n(I[roe_key], "pct"), "Assumption"],
        ["Cost of new debt", n(I["new_debt_rate"], "pct"), "Assumption"],
        ["10 year Treasury, 18 Dec 2026", n(I["rf"], "pct2"), "Reported"],
        ["Beta (Blume adjusted)", n(I["beta"], "x"), "Assumption"],
        ["Equity risk premium (Damodaran)", n(I["erp"], "pct2"), "Reported"],
        ["Company premium", n(I["coe_premium"], "pct"), "Assumption"],
        ["Forward P/E on 2027E", n(I["pe_mult"], "x1"), "Assumption"],
        ["Weights: DDM, P/E, sum of the parts", f"{n(I['w_ddm'], 'pct0')}, {n(I['w_pe'], 'pct0')}, {n(I['w_sotp'], 'pct0')}", "Assumption"]])
    B = brief([
        ("Business question", f"Is {name} worth its share price once growth, funding needs, leverage and regulation are priced in?"),
        ("Data", "Public: 10-K and 10-Q filings parsed from SEC XBRL (2021 to Q3 2026), earnings releases, rate orders and "
                 + ("the Dominion merger proxy" if t == "NEE" else "North Carolina and Indiana regulatory filings")
                 + ", Treasury yields, Damodaran betas and risk premium, closing prices on 18 Dec 2026. No licensed data."),
        ("Method", "A segment forecast to 2030, a funding plan with debt as the balancing item, and a fair value from a dividend discount "
                   "model, forward P/E and a sum of the parts, with a DCF and justified price to book as cross checks. Bear, base and bull cases."),
        ("Tools", TOOLS),
        ("What I would do next", "Update the model after the February 2027 fourth quarter results and the "
                                 + ("Virginia and South Carolina merger decisions." if t == "NEE" else "Indiana rate case schedule."))])
    refs_list = (build_nextera.REFS if t == "NEE" else build_duke.REFS)
    parts = [("The cases", cases), ("Main assumptions", assum + '<p class="chart-note">Every input has a bear, base and bull value, a label '
              '(Reported, Guidance, Management forecast or Assumption) and a source in the Excel model and in <code>projects/equity-research/'
              f'{stem}/data/inputs.csv</code>. Fiscal 2026 is a guidance year and is never treated as reported.</p>'),
             ("Reconciliation", "<p>The Python engine and the Excel model are compared line by line in all three cases after LibreOffice "
              "recalculates the workbook. Every number in the report, the deck and this page is traced to the model or to a cited source, "
              "and the explorer's values are recomputed by the engine. See <a href=\"projects/equity-research/METHODOLOGY.md\">the methodology</a>.</p>"),
             ("Sources", refs(refs_list))]
    body = (head(title + " | Patrik Vilbergsson", desc, stem, stem) + hero + findings + dash
            + section(B + how("The cases, the main assumptions, the reconciliation and the sources", parts))
            + foot(f"Data on this page: public SEC filings and releases by {name} and peer utilities, and public market prices. An analytical study, not investment advice."))
    return write(stem, d, body)


# ------------------------------------------------------------------ comparison page
def comparison(CC):
    M = CC["M"]
    nn, dd = M["NEE"]["base"], M["DUK"]["base"]
    be, sh = CC["breakevens"], {s["key"]: s for s in CC["shocks"]}
    pos = sum(1 for a in SCEN for b in SCEN if CC["matrix"][a][b] > 0)
    d = Doc("NEE vs DUK")
    n = d.n
    title = "NextEra or Duke: Which Utility Pays Better for the Risk?"
    desc = ("A side by side study of NextEra Energy and Duke Energy on one method: growth, valuation, capital intensity, leverage, "
            "financing risk and regulation, with bear to bull cases for both. The evidence favours Duke, by a narrow margin.")
    lead = dd["upside"] - nn["upside"]
    lede = (f"The evidence favours Duke, by a narrow margin: Duke trades {n(abs(dd['upside']), 'pct')} above its base fair value and NextEra "
            f"{n(abs(nn['upside']), 'pct')}. Duke suits income and lower risk investors; NextEra suits growth investors who accept NEER and funding risk.")
    stats_html = stats([(f"{n(lead * 100, 'd1')} pts", "Duke's lead in fair value against price, base cases"),
                        (f"{9 - pos} of 9", "pairs of bear, base and bull cases where Duke offers more value for its price"),
                        (n(abs(be["relative_move_at_parity"]), "pct"), "relative price move that would erase Duke's lead")])
    downloads = ('<div class="downloads">' + dl(d, "Comparison report (PDF)", f"{DOCS}NEE-vs-DUK-comparison-report.pdf", True)
                 + dl(d, "One page summary", f"{DOCS}NEE-vs-DUK-one-page-summary.pdf")
                 + dl(d, "Excel comparison", "projects/equity-research/comparison/nee_vs_duk.xlsx", download=True)
                 + dl(d, "Slides (PowerPoint)", f"{DOCS}NEE-vs-DUK-deck.pptx", download=True)
                 + '<a class="jump" href="#dashboard">Jump to the comparison dashboard</a></div>')
    hero = (f'{cover("both")}<div class="wrap stack">\n{shell.logos("nextera", "duke")}\n<p class="eyebrow">Utilities equity research, NEE against DUK, data to 19 Dec 2026</p>\n'
            f'<h1>{esc(title)}</h1>\n<p class="lede">{lede}</p>\n{stats_html}\n{NEUTRAL}\n{downloads}\n'
            f'<p class="note">Company pages: <a href="nextera.html">NextEra Energy</a> and <a href="duke.html">Duke Energy</a>. '
            f'All coverage: <a href="equity-research.html">Equity research</a>.</p>\n</div>\n</section>\n')

    meth = [("Dividend discount", "ddm"), ("P/E on 2027E", "pe_value"), ("Sum of the parts", "sotp"), ("DCF (check)", "dcf"), ("Price to book (check)", "pb_value")]
    rows = [(lab, nn[k] / nn["price"] - 1, dd[k] / dd["price"] - 1) for lab, k in meth] + [("Weighted fair value", nn["upside"], dd["upside"])]
    closer = sum(1 for lab, k in meth if dd[k] / dd["price"] > nn[k] / nn["price"])
    t1 = (f"Duke offers more value for its price on {closer} of {len(meth)} methods",
          f"Weighted, Duke is {n(dd['upside'], 'spct')} and NextEra {n(nn['upside'], 'spct')}. Even on Duke's cost of equity NextEra is "
          f"{n(be['nee_upside_same_coe_as_duk'], 'spct')}; only justified price to book favours NextEra.")
    c1 = pair_bars(d, "c1", t1[0], "Value under each method against the price, NextEra and Duke, base cases.", rows, -0.25, 0.05, 0.05)
    t2 = ("NextEra grows faster but needs twice the outside money",
          f"EPS grows {n(nn['eps_cagr_25_30'], 'pct')} a year against {n(dd['eps_cagr_25_30'], 'pct')}, but in the bear cases growth is close "
          f"({n(M['NEE']['bear']['eps_cagr_25_30'], 'pct')} against {n(M['DUK']['bear']['eps_cagr_25_30'], 'pct')}). New debt and equity to 2030 equal "
          f"{n(nn['external_to_mcap'], 'pct0')} of NextEra's market value against {n(dd['external_to_mcap'], 'pct0')}.")
    c2 = pair_bars(d, "c2", t2[0], "Growth and funding need, base cases.",
                   [("EPS growth a year, 2025 to 2030E", nn["eps_cagr_25_30"], dd["eps_cagr_25_30"]),
                    ("EPS growth a year, bear case", M["NEE"]["bear"]["eps_cagr_25_30"], M["DUK"]["bear"]["eps_cagr_25_30"]),
                    ("New debt and equity / market value", nn["external_to_mcap"], dd["external_to_mcap"])], 0, 0.7, 0.1)
    keep = [("rate_100_common", "Debt cost +1 point (2030 EPS)"), ("roe_50", d.s("Allowed ROE -0.5 point (2030 EPS)", "Stage 5 shock definition")),
            ("capex_90", "Capex 10% below plan (2030 EPS)"), ("coe_50", d.s("Cost of equity +0.5 point (value)", "Stage 5 shock definition")), ("pe_minus1", "P/E one turn lower (value)")]
    t3 = ("NextEra is exposed to debt markets, Duke to regulators",
          f"One point on debt costs cuts NextEra's 2030 EPS by {n(abs(sh['rate_100_common']['nee']), 'pct')} and Duke's by {n(abs(sh['rate_100_common']['duk']), 'pct')}. "
          f"Half a point less allowed ROE cuts Duke's by {n(abs(sh['roe_50']['duk']), 'pct')} and NextEra's by {n(abs(sh['roe_50']['nee']), 'pct')}.")
    c3 = pair_bars(d, "c3", t3[0], "The same shocks applied to both base cases.", [(lab, sh[k]["nee"], sh[k]["duk"]) for k, lab in keep], -0.07, 0.0, 0.01)
    t4 = (f"The lead is narrow: NextEra draws level at {n(be['nee_price_at_parity'], 'usd')}",
          f"A {n(be['relative_move_at_parity'], 'spct')} move in NextEra's price relative to Duke's, or a market P/E of {n(be['nee_pe_at_parity'], 'x1')} "
          f"on NextEra's 2027E EPS, erases the gap. NextEra leads only when its case is better than Duke's.")
    legend = "In each pair NextEra is the upper bar, Duke the lower."
    finds = (take(1, t1[0], t1[1]) + fig(t1[0] + ".", "Value under each method against the share price, base cases. " + legend, c1)
             + take(2, t2[0], t2[1]) + fig(t2[0] + ".", legend, c2)
             + take(3, t3[0], t3[1]) + fig(t3[0] + ".", "The same shock to both base cases; the debt cost shock uses one definition for both. " + legend, c3)
             + take(4, t4[0], t4[1]))
    findings = section('<div class="takes">\n<h2>Key findings</h2>\n' + finds + "</div>")
    dash = section('<h2 style="margin:0 0 .5rem">Comparison dashboard</h2>\n<p style="max-width:68ch;color:var(--ink-soft)">Pick a case for each '
                   'company, remove NextEra\'s cost of equity premium or move its price, and see which offers more value for its price in every pair of cases.</p>\n'
                   '<div class="er-dash" data-er-compare></div>', "band", "dashboard")
    rows_t = []
    for k, lab, u in (("upside", "Fair value against price", "spct"), ("eps_cagr_25_30", "EPS growth 2025 to 2030E", "pct"),
                      ("div_yield", "Dividend yield 2027E", "pct"), ("pe_2027", "P/E 2027E", "x1"), ("ev_ebitda_2027", "EV / EBITDA 2027E", "x1"),
                      ("capex_to_cfo", "Capex / operating cash flow 2026 to 2030E", "xx"), ("external_to_mcap", "New debt and equity / market value", "pct0"),
                      ("debt_ebitda_2030", "Debt / EBITDA 2030E", "xx"), ("reg_share_2027", "Rate regulated share of earnings 2027E", "pct0"),
                      ("up_down_ratio", "Upside to bull / downside to bear", "x")):
        rows_t.append([lab, n(nn[k], u), n(dd[k], u)])
    reg = [r for r in CC["reg"]] if isinstance(CC["reg"], list) else []
    B = brief([
        ("Business question", "Does NextEra offer a more attractive investment than Duke once growth, valuation, capital intensity, leverage, "
                              "financing risk and regulation are adjusted for? Neither was assumed to be the better one."),
        ("Data", "Public: both companies' SEC filings and releases, rate orders, credit ratings, Treasury yields and Damodaran data; "
                 "nine peer utilities' guidance for context. No consensus estimates or licensed data."),
        ("Method", f"Both approved company models on one method and one pricing date: {d.s('33', 'comparison TABLE')} metrics in all three cases, all nine pairs of cases, "
                   "the same shocks to both, and break-evens. Dominion is shown standalone and pro forma, never as completed."),
        ("Tools", TOOLS),
        ("What I would do next", "Re-run the comparison after the Virginia merger decision and both companies' February 2027 guidance.")])
    parts = [("Side by side, base cases", table(["", "NextEra", "Duke"], rows_t)),
             ("Who each stock suits", f"<p><strong>Duke</strong>: income and lower risk investors. A {n(dd['div_yield'], 'pct')} yield, "
              f"settled North Carolina returns, half the funding need. <strong>NextEra</strong>: growth investors who accept NEER delivery "
              f"and funding risk, for {n(nn['eps_cagr_25_30'], 'pct')} EPS growth.</p>"),
             ("Reconciliation", "<p>The comparison workbook reads both company workbooks; every figure is compared with the Python engines "
              "in matching and mixed cases, and every number on this page is traced to the model or a cited source. "
              "See <a href=\"projects/equity-research/METHODOLOGY.md\">the methodology</a>.</p>"),
             ("Sources", refs(sorted(set(build_nextera.REFS + build_duke.REFS))))]
    body = (head(title + " | Patrik Vilbergsson", desc, "nee-vs-duk", "nee-vs-duk") + hero + findings + dash
            + section(B + how("The side by side table, who each stock suits, the reconciliation and the sources", parts))
            + foot("Data on this page: public SEC filings and releases by NextEra Energy, Duke Energy and peer utilities, and public market prices. An analytical study, not investment advice."))
    return write("nee-vs-duk", d, body)


# ------------------------------------------------------------------ power and utilities, the sector page
def utilities(CC):
    M = CC["M"]
    d = Doc("utilities")
    n = d.n
    title = "US Utilities: Paying for Growth That Has to Be Funded"
    desc = ("Independent equity research on US utilities from public filings: NextEra Energy, Duke Energy, a NextEra versus Duke comparison "
            "and Eversource, with Excel models, reports, slides and interactive dashboards.")

    def bar(t, lo, hi):
        m = M[t]["base"]
        bear, bull, P = M[t]["bear"]["fair_value"], M[t]["bull"]["fair_value"], m["price"]
        p = lambda v: round((v - lo) / (hi - lo) * 100, 2)  # noqa: E731
        return (f'<div class="evbar"><i class="evrange" style="left:{p(bear)}%;width:{round(p(bull) - p(bear), 2)}%"></i>'
                f'<i class="evbase" style="left:{p(m["fair_value"])}%"></i><b class="vdot" style="--from:{p(m["fair_value"])}%;--to:{p(P)}%"></b></div>'
                f'<div class="evlabels"><span style="left:{p(bear)}%">{n(bear, "usd0")}</span><span style="left:{p(m["fair_value"])}%">{n(m["fair_value"], "usd0")} base</span>'
                f'<span class="evprice" style="left:{p(P)}%">{n(P, "usd")} price</span><span style="left:{p(bull)}%">{n(bull, "usd0")}</span></div>')

    nn, dd = M["NEE"]["base"], M["DUK"]["base"]
    cards = f"""<div class="reports">
<article class="report">
<figure class="viz" aria-label="Duke's lead over NextEra in fair value against price"><p class="viz-head"><b class="num">{n((dd['upside'] - nn['upside']) * 100, 'd1')} pts</b><span>Duke's lead in fair value against price; NextEra grows faster ({n(nn['eps_cagr_25_30'], 'pct')} against {n(dd['eps_cagr_25_30'], 'pct')} a year)</span></p></figure>
<div class="report-body">
{shell.logos("nextera", "duke")}
<p class="eyebrow">Comparison</p>
<h3><a href="nee-vs-duk.html">NextEra or Duke: Which Utility Pays Better for the Risk?</a></h3>
<p class="report-insight">The evidence favours Duke, by a narrow margin: {n(dd['upside'], 'spct')} against fair value versus {n(nn['upside'], 'spct')} for NextEra.</p>
<p class="tech">Excel, Python, JavaScript, SEC filings</p>
<a class="more" href="nee-vs-duk.html">Explore the comparison<span class="arr" aria-hidden="true">→</span></a>
</div>
</article>
<article class="report">
<figure class="viz viz-ev" aria-label="NextEra fair value range, bear to bull, against the price">{bar('NEE', 50, 100)}<p class="vnote">Fair value, bear to bull case</p></figure>
<div class="report-body">
{shell.logos("nextera")}
<p class="eyebrow">Company report</p>
<h3><a href="nextera.html">NextEra Energy: A Great Utility Priced for a Growth Engine It Has to Fund</a></h3>
<p class="report-insight">Base fair value {n(nn['fair_value'], 'usd')} against {n(nn['price'], 'usd')}; growth needs capex of {n(nn['capex_to_cfo'], 'xx')} operating cash flow.</p>
<p class="tech">Excel, Python, SEC filings</p>
<a class="more" href="nextera.html">Explore the report<span class="arr" aria-hidden="true">→</span></a>
</div>
</article>
<article class="report">
<figure class="viz viz-ev" aria-label="Duke fair value range, bear to bull, against the price">{bar('DUK', 90, 160)}<p class="vnote">Fair value, bear to bull case</p></figure>
<div class="report-body">
{shell.logos("duke")}
<p class="eyebrow">Company report</p>
<h3><a href="duke.html">Duke Energy: Steady Rate Base Growth, Priced Close to What It Is Worth</a></h3>
<p class="report-insight">Base fair value {n(dd['fair_value'], 'usd')} against {n(dd['price'], 'usd')}; EPS grows {n(dd['eps_cagr_25_30'], 'pct')} a year, all of it regulated.</p>
<p class="tech">Excel, Python, SEC filings</p>
<a class="more" href="duke.html">Explore the report<span class="arr" aria-hidden="true">→</span></a>
</div>
</article>
<article class="report">
<figure class="viz" aria-label="Eversource base fair value against the price"><p class="viz-head"><b class="num">{d.s('$66', 'Eversource memo')}</b><span>base case fair value, against a {d.s('$72.52', 'Eversource memo')} price</span></p></figure>
<div class="report-body">
{shell.logos("eversource")}
<p class="eyebrow">Thesis memo</p>
<h3><a href="eversource.html">Eversource: Is the Discount to Peers a Bargain or a Growth Gap?</a></h3>
<p class="report-insight">The discount to peers is explained by slower growth; an earlier memo, priced on {d.s('3 Dec 2026', 'Eversource memo')}.</p>
<p class="tech">Excel, Python, SEC filings</p>
<a class="more" href="eversource.html">Explore the memo<span class="arr" aria-hidden="true">→</span></a>
</div>
</article>
</div>"""
    hero = (f'{cover("both")}<div class="wrap stack">\n{shell.logos("nextera", "duke", "eversource")}\n<p class="eyebrow">Equity research on power and utilities, from public filings</p>\n'
            f'<h1>{esc(title)}</h1>\n<p class="lede">NextEra, Duke and Eversource all trade above my base fair value. NextEra grows fastest and needs the most outside money; '
            f'Duke pays slightly better for the risk.</p>\n{NEUTRAL}\n</div>\n</section>\n')
    body = (head(title + " | Patrik Vilbergsson", desc, "utilities", "utilities") + hero
            + section('<h2 style="margin:0 0 1rem">Reports</h2>\n' + cards)
            + section('<h2 style="margin:0 0 .5rem">Sector monitor</h2>\n<p style="max-width:68ch;color:var(--ink-soft)">Nine listed utilities and '
                      'power companies on one pricing date, the rates that drive their cost of capital, and the dated regulatory events after the '
                      'research cutoff.</p>\n<div class="er-dash" data-er-sector></div>', "band", "monitor")
            + section('<p style="max-width:68ch">Every number on these pages is traced to a model output or a cited source. Method and sources: '
                      '<a href="projects/equity-research/METHODOLOGY.md">METHODOLOGY.md</a>. See <a href="equity-research.html">all sectors</a>.</p>')
            + foot("Data on this page: public SEC filings and releases by US utilities, U.S. Treasury yields and public market prices. Analytical studies, not investment advice."))
    return write("utilities", d, body)


# ------------------------------------------------------------------ hub, by sector
SECTORS = [("banks", "Financial services", "big-banks", "rockefeller-wide"), ("oil", "Oil and gas", "oil-majors", "platform-wide"), ("utilities", "Power and utilities", "utilities", "pylons-wide"),
           ("sports", "Sports teams", "sports-teams", "stadium-wide")]
COVERAGE = [os.path.join(REPO, "projects", p, "data", "coverage.json") for p in ("big-banks", "visa-mastercard", "oil-majors", "sports-teams")]  # each written by that project's site/build_pages.py


def covered(CC):
    """One entry per covered company. A new sector adds its coverage.json here, one line in SECTORS and one sentence in SAYS."""
    rows = [r for p in COVERAGE for r in json.load(open(p))]
    view = {"NEE": ("nextera", "NextEra Energy", "Priced for growth it still has to fund"), "DUK": ("duke", "Duke Energy", "Priced close to its value; pays slightly better for the risk")}
    for t, (slug, name, v) in view.items():
        m = CC["M"][t]
        rows.append({"slug": slug, "ticker": t, "name": name, "sector": "utilities", "price": m["base"]["price"], "date": "18 Dec 2026", "base": m["base"]["fair_value"],
                     "bear": m["bear"]["fair_value"], "bull": m["bull"]["fair_value"], "view": v})
    ev = open(os.path.join(REPO, "eversource.html"), encoding="utf-8").read()  # the memo page holds its own published values
    bear, base, bull = (float(x) for x in re.search(r'data-live-price data-bear="([\d.]+)" data-base="([\d.]+)" data-bull="([\d.]+)"', ev).groups())
    rows.append({"slug": "eversource", "ticker": "ES", "name": "Eversource", "sector": "utilities", "price": 72.52, "date": "3 Dec 2026", "base": base, "bear": bear, "bull": bull,
                 "view": "Cheaper than peers because it grows more slowly"})
    return rows


def hub(CC):
    d = Doc("hub")
    n = d.n
    rows = covered(CC)
    title = "Equity Research, by Sector"
    desc = ("Independent equity research by sector from public filings: JPMorgan, Bank of America, Wells Fargo, Citigroup, Visa, Mastercard, ExxonMobil, Chevron, ConocoPhillips, NextEra Energy, Duke Energy, Eversource, the New York Knicks and Rangers, the Atlanta Braves and Manchester United, "
            "each with a fair value range, an Excel model and an interactive tool.")
    o = {r["ticker"]: r for r in rows}
    says = {"banks": (f"JPMorgan's share price needs a {n(o['JPM']['implied'], 'pct0')} return on equity for good. Citigroup's needs {n(o['C']['implied'], 'pct0')}. Visa's and Mastercard's need about {n(o['V']['implied'], 'pct0')} to {n(o['MA']['implied'], 'pct0')} growth a year."),
            "oil": (f"Chevron's share price needs {n(o['CVX']['implied'], 'usd0')} oil for good. ExxonMobil's needs {n(o['XOM']['implied'], 'usd0')}."),
            "utilities": ("NextEra grows fastest and needs the most outside money. Duke pays slightly better for the risk."),
            "sports": (f"The Knicks' share price values the team {n(-o['MSGK']['gap'], 'pct0')} below published estimates. The Braves' leaves almost no gap.")}
    inside = lambda k: sorted((r for r in rows if r["sector"] == k), key=lambda q: -(q["base"] / q["price"]))  # noqa: E731
    LO, HI = -0.7, 0.7
    X = lambda v: round((v - LO) / (HI - LO) * 100, 2)  # noqa: E731

    def bar(r, cls=""):
        """Bear to bull on the shared axis. Every bar is centred on that company's own share price."""
        a, b, c = (r[k] / r["price"] - 1 for k in ("bear", "base", "bull"))
        grow = round((X(0) - X(a)) / (X(c) - X(a)) * 100, 1)  # the bar opens outwards from the price
        return (f'<div class="pl-bar{cls}" role="img" aria-label="{esc(r["name"])}: bear {n(r["bear"], "usd0")}, base {n(r["base"], "usd0")}, bull {n(r["bull"], "usd0")}, share price {n(r["price"], "usd")}">'
                f'<i class="pl-range" style="left:{X(a)}%;width:{round(X(c) - X(a), 2)}%;transform-origin:{grow}% 50%"></i><i class="pl-base" style="left:{X(b)}%"></i>'
                f'<small class="pl-bear" style="right:{round(100 - X(a), 2)}%">{n(r["bear"], "usd0")}</small><small class="pl-bull" style="left:{X(c)}%">{n(r["bull"], "usd0")}</small></div>')

    def line(r):
        gap = r["base"] / r["price"] - 1
        return (f'<li class="pl-row" data-gap="{gap:.4f}">{shell.logos(r.get("logo", r["slug"])) if r.get("logo", r["slug"]) else f"<span class=\"co co-tick\" aria-hidden=\"true\">{r["ticker"]}</span>"}<div class="pl-name"><h3><a href="{r["slug"]}.html">{r["name"]}</a></h3><p>{r["view"]}</p></div>'
                f'{bar(r)}<div class="pl-num"><b>{n(r["base"], "usd0")}</b><small>{n(r["price"], "usd")} price</small></div><div class="pl-gap">{n(gap, "spct")}</div></li>\n')

    groups = "".join(
        f'<section class="pl-group" id="{k}" aria-labelledby="{k}-h"><div class="pl-sector"><img src="img/photos/{ph}.webp" alt="" width="1500" height="1130"{" loading=\"lazy\"" if i else ""}>'
        f'<div><h2 id="{k}-h"><a href="{slug}.html">{lab}</a></h2><p>{says[k]}</p><a class="more" href="{slug}.html">Open the sector</a></div></div>\n'
        f'<ul class="pl-rows">\n{"".join(line(r) for r in inside(k))}</ul></section>\n' for i, (k, lab, slug, ph) in enumerate(SECTORS))
    scale = "".join(f'<span style="left:{X(v)}%"{c}>{t}</span>' for v, t, c in ((-0.5, d.s("-50%", "axis"), ""), (0, "Share price", ' class="pl-zero"'), (0.5, d.s("+50%", "axis"), "")))
    board = ('<section class="pl" id="coverage" aria-label="Every company against its share price">\n<div class="wrap">\n'
             '<div class="pl-views" data-pl-views hidden role="group" aria-label="Arrange the companies"><button type="button" aria-pressed="true" data-view="sector">By sector</button>'
             '<button type="button" aria-pressed="false" data-view="gap">By gap to share price</button></div>\n'
             f'<div class="pl-axis" aria-hidden="true"><div class="pl-cols"><span class="pl-scale">{scale}</span><span class="pl-num">Base case</span><span class="pl-gap">Gap</span></div></div>\n'
             + groups +
             '<div class="pl-group" data-pl-ranked hidden><div class="pl-sector"><div><h2>All sectors together</h2><p>Ordered by the gap between the base case and the share price. '
             'The order follows from each report\'s assumptions, so it is not a list of what to buy.</p></div></div><ul class="pl-rows"></ul></div>\n'
             '<p class="chart-note">Prices of 18 Dec 2026, banks, Visa and Mastercard 24 Dec 2026, Eversource 3 Dec 2026, sports teams 31 Dec 2026. A wider bar means the value depends more on something nobody controls, '
             'such as the oil price, the return on equity investors believe in or the year a team is sold.</p>\n</div>\n</section>\n')
    # the opening explains the chart with one real company: the one whose base case is furthest above its price, so the labels have room
    x = max(rows, key=lambda q: q["base"] / q["price"])
    key = (f'<figure class="pl-key forest"><figcaption>How to read it: {x["name"]}</figcaption>\n<div class="pl-demo"><span class="pl-at price" style="right:{round(100 - X(0), 2)}%">Share price<b>{n(x["price"], "usd")}</b></span>'
           f'<span class="pl-at base" style="left:{X(x["base"] / x["price"] - 1)}%">Base case<b>{n(x["base"], "usd0")}</b></span>{bar(x)}'
           f'<span class="pl-end" style="right:{round(100 - X(x["bear"] / x["price"] - 1), 2)}%">Bear</span><span class="pl-end" style="left:{X(x["bull"] / x["price"] - 1)}%">Bull</span></div>\n'
           '<p>The bar runs from the bear case to the bull case. The dot is the share price and the tick is the base case, on the same scale for every company.</p></figure>')
    hero = ('<section class="hero pl-hero">\n<div class="wrap">\n<div class="stack">\n<h1>What is each share price already paying for?</h1>\n'
            '<p class="lede">Equity research by sector, from public filings. Each report works out what a company has to deliver to be worth its price, then estimates a range of fair value.</p>\n'
            f'<nav class="pl-jump" aria-label="Sectors">{"".join(f"<a href=\"#{k}\">{lab}</a>" for k, lab, *_ in SECTORS)}</nav>\n{NEUTRAL}\n</div>\n{key}\n</div>\n</section>\n')
    steps = brief([("One question", "Start from the one thing the share price depends on: the return on equity for banks, revenue growth for card networks, the oil price for producers, funded growth for utilities, the wait for a sale for sports teams."),
                   ("More than one method", "Use the valuation model that fits the business, then multiples as a check, in bear, base and bull cases."),
                   ("Try to break it", "Change the assumptions and run the models on past years where possible. Drop what does not hold."),
                   ("Trace every number", "Label each figure Reported, Guidance, Market or Assumption, and trace it to a model or a source by a script. Methods: "
                    '<a href="projects/big-banks/METHODOLOGY.md">banks</a>, <a href="projects/visa-mastercard/METHODOLOGY.md">card networks</a>, <a href="projects/oil-majors/METHODOLOGY.md">oil and gas</a>, <a href="projects/equity-research/METHODOLOGY.md">utilities</a>, <a href="projects/sports-teams/METHODOLOGY.md">sports teams</a>.')]).replace("The project in brief", "How I research a company")
    body = (head(title + " | Patrik Vilbergsson", desc, "equity-research", "equity-research") + hero + board + section(steps, "band pl-how")
            + foot("Data on these pages: public SEC filings and releases by the companies covered and public market prices. Analytical studies, not investment advice.", dash=False))
    return write("equity-research", d, body)


def build():
    CC = C.build()
    return [company("NEE", CC), company("DUK", CC), comparison(CC), utilities(CC), hub(CC)]


if __name__ == "__main__":
    for p in build():
        print("wrote", os.path.relpath(p, REPO))
