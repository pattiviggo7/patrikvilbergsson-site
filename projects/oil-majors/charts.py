"""Inline SVG charts for the oil pages and the PDF reports, in the site's chart style (classes in style.css).

Every number drawn goes through Doc.n() or Doc.s(), so the number trace in checks.py covers the charts too."""
import html

esc = html.escape
W = 720


def svg_open(h, cid, title, desc):
    return (f'<svg class="chart" viewBox="0 0 {W} {h}" role="img" aria-labelledby="{cid}-t {cid}-d">\n'
            f'<title id="{cid}-t">{esc(title)}</title>\n<desc id="{cid}-d">{esc(desc)}</desc>\n')


def _t(x, y, s, cls="tick", anchor="start", i=None):
    st = f' style="--i:{i}"' if i is not None else ""
    return f'<text class="{cls}"{st} x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}">{s}</text>\n'


def _axis_x(d, X, lo, hi, step, T, B, fmt):
    s, v = "", lo
    while v <= hi + 1e-9:
        s += f'<line class="grid" x1="{X(v):.1f}" x2="{X(v):.1f}" y1="{T}" y2="{B}"/>\n' + _t(X(v), B + 18, d.s(fmt(v), "axis"), anchor="middle")
        v += step
    return s


def strip(d, cid, title, desc, market, needs):
    """Oil prices on one line: what the market pays by date (above) and what each share price needs (below)."""
    L, R, lo, hi = 40, 690, 62, 92
    X = lambda v: L + (v - lo) / (hi - lo) * (R - L)  # noqa: E731
    H = 96 + 62 + 34 * len(needs)
    mid = 92
    s = svg_open(H, cid, title, desc)
    s += _t(L, 16, "What the futures market pays, by delivery", "axis-label")
    for i, (lab, v) in enumerate(market):
        s += f'<circle class="dot" style="--i:{i};--dy:0px" cx="{X(v):.1f}" cy="{mid}" r="7"><title>{esc(lab)}</title></circle>\n'
        s += _t(X(v), mid - 28, esc(lab), anchor="middle") + _t(X(v), mid - 13, d.n(v, "usd0"), "lbl", "middle", i)
    s += f'<line class="axis" x1="{L}" x2="{R}" y1="{mid}" y2="{mid}"/>\n'
    y0 = mid + 46
    s += _t(L, mid + 24, "Long run price each share price needs, 2026 dollars", "axis-label")
    for k, (lab, v) in enumerate(needs):
        y = y0 + k * 34
        s += f'<circle class="dot big" style="--i:{4 + k};--dy:0px" cx="{X(v):.1f}" cy="{y}" r="8"><title>{esc(lab)}</title></circle>\n'
        s += _t(X(v) + 14, y + 5, f"{esc(lab)} {d.n(v, 'usd0')}", "lbl big", "start", 4 + k)
    return s + "</svg>"


def dots(d, cid, title, desc, rows, names, lo, hi, step):
    """rows: [(label, [v1, v2, v3])]: one dot per company, the last series is the emphasised one."""
    L, R, T = 236, 690, 34
    B = T + len(rows) * 27 + 4
    X = lambda v: L + (v - lo) / (hi - lo) * (R - L)  # noqa: E731
    s = svg_open(B + 28, cid, title, desc)
    x = L
    for nm, cls in names:
        s += f'<circle class="{cls}" style="--i:0;--dy:0px" cx="{x + 6}" cy="12" r="6"/>' + _t(x + 18, 16, esc(nm))
        x += 36 + 7.4 * len(nm)
    s += _axis_x(d, X, lo, hi, step, T - 4, B, lambda v: f"${v:.0f}")
    for i, (lab, vals) in enumerate(rows):
        y = T + 12 + i * 27
        s += _t(L - 12, y + 4, esc(lab), anchor="end")
        s += f'<line class="grid" x1="{X(min(vals)):.1f}" x2="{X(max(vals)):.1f}" y1="{y}" y2="{y}"/>\n'
        for v, (nm, cls) in zip(vals, names):
            s += f'<circle class="{cls}" style="--i:{i};--dy:0px" cx="{X(v):.1f}" cy="{y}" r="6"><title>{esc(nm)} {d.n(v, "usd0")}, {esc(lab)}</title></circle>\n'
    return s + "</svg>"


def pairs(d, cid, title, desc, rows, names, top, step, unit):
    """rows: [(label, a, b)] in $ billions: two horizontal bars per row."""
    L, R, T = 170, 640, 30
    B = T + len(rows) * 58
    X = lambda v: L + v / top * (R - L)  # noqa: E731
    s = svg_open(B + 28, cid, title, desc)
    s += _t(L, 14, unit, "axis-label")
    s += _axis_x(d, X, 0, top, step, T - 6, B, lambda v: f"${v:.0f}bn")
    for i, (lab, a, b) in enumerate(rows):
        y = T + 4 + i * 58
        s += _t(L - 12, y + 24, esc(lab), anchor="end")
        for j, (v, cls) in enumerate(((a, "dot big"), (b, "dot"))):
            if v is None:
                continue
            s += f'<rect class="{cls}" style="--i:{2 * i + j};--dy:0px" x="{L}" y="{y + j * 21}" width="{max(1.5, X(v) - L):.1f}" height="18" rx="2"><title>{esc(names[j])}</title></rect>\n'
            s += _t(X(v) + 6, y + j * 21 + 13, f"{esc(names[j])} {d.n(v * 1000, 'bn')}", "lbl", "start", 2 * i + j)
    return s + "</svg>"


def bridge(d, cid, title, desc, steps, price, top, step):
    """steps: [(label, value, kind)] kind 'start', 'add', 'total' or 'part' (a slice of the total, hatched by outline)."""
    L, R, T, B = 56, 640, 30, 268
    Y = lambda v: B - v / top * (B - T)  # noqa: E731
    s = svg_open(312, cid, title, desc)
    s += _t(L, 16, "Dollars a share", "axis-label")
    v = 0
    while v <= top + 1e-9:
        s += f'<line class="grid" x1="{L}" x2="{R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}"/>\n' + _t(L - 8, Y(v) + 4, d.s(f"${v:.0f}", "axis"), anchor="end")
        v += step
    slot, run = (R - L) / len(steps), 0
    for i, (lab, val, kind) in enumerate(steps):
        x, w = L + i * slot + slot * 0.18, slot * 0.64
        lo_ = run if kind == "add" else 0
        if kind == "part":
            lo_ = run - val
        if kind in ("start", "add"):
            run = lo_ + val
        if kind == "total":
            run = val
        cls = {"start": "dot", "add": "dot", "total": "dot big", "part": "dot short"}[kind]
        h = Y(lo_) - Y(lo_ + val)
        s += f'<rect class="{cls}" style="--i:{i * 2};--dy:{h:.0f}px" x="{x:.1f}" y="{Y(lo_ + val):.1f}" width="{w:.1f}" height="{h:.1f}" rx="2"><title>{esc(lab.replace("|", " "))}</title></rect>\n'
        top_, hit = Y(lo_ + val), kind != "part" and -2 < Y(lo_ + val) - Y(price) < 24  # inside the bar when the price line would cross the label
        thin = hit and h < 24  # too thin to hold the label, so it goes below the bar
        s += _t(x + w / 2, Y(lo_) + 17 if thin else top_ + (18 if hit else -7), d.n(val, "usd0"), "lbl" if thin else "lbl in" if hit else "lbl big" if kind == "total" else "lbl", "middle", i * 2)
        for k, part in enumerate(lab.split("|")):
            s += _t(x + w / 2, B + 18 + 15 * k, esc(part), anchor="middle")
    s += f'<line class="line actual" pathLength="1" x1="{L}" x2="{R}" y1="{Y(price):.1f}" y2="{Y(price):.1f}"/>\n'
    s += _t(R + 6, Y(price) - 2, "Price", "lbl big", "start", 8) + _t(R + 6, Y(price) + 13, d.n(price, "usd0"), "lbl big", "start", 8)
    return s + "</svg>"


def cash(d, cid, title, desc, hist, fc, payout, top, step, labels=("Free cash flow", "Dividends and buybacks", "Model")):
    """Annual free cash flow, reported then modelled, with cash returned to holders as a line over the reported years. $ billions."""
    L, R, T, B = 60, 700, 48, 270
    n = len(hist) + len(fc)
    lo = min(0, *(v for _, v in hist + fc))
    lo = -step if lo < 0 else 0
    Y = lambda v: B - (v - lo) / (top - lo) * (B - T)  # noqa: E731
    slot = (R - L) / n
    s, labs = svg_open(306, cid, title, desc), ""
    s += (f'<rect class="dot" style="--i:0;--dy:0px" x="{L}" y="6" width="14" height="12" rx="2"/>' + _t(L + 20, 16, esc(labels[0]) + ", reported") +
          f'<rect class="dot big" style="--i:0;--dy:0px" x="{L + 190}" y="6" width="14" height="12" rx="2"/>' + _t(L + 210, 16, "Model, base case"))
    if payout:
        s += f'<line class="line actual" pathLength="1" x1="{L + 340}" x2="{L + 362}" y1="12" y2="12"/>' + _t(L + 368, 16, esc(labels[1]) + ", reported")
    v = lo
    while v <= top + 1e-9:
        s += f'<line class="grid" x1="{L}" x2="{R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}"/>\n' + _t(L - 8, Y(v) + 4, d.s(f"{'-' if v < 0 else ''}${abs(v):.0f}bn", "axis"), anchor="end")
        v += step
    for i, (y, v) in enumerate(hist + fc):
        x, h, big = L + i * slot + slot * 0.14, abs(Y(v) - Y(0)), i >= len(hist)
        s += f'<rect class="dot{" big" if big else ""}" style="--i:{i};--dy:{h:.0f}px" x="{x:.1f}" y="{min(Y(v), Y(0)):.1f}" width="{slot * 0.72:.1f}" height="{max(h, 1):.1f}" rx="2"><title>{y}</title></rect>\n'
        labs += _t(x + slot * 0.36, (Y(v) - 6) if v >= 0 else Y(v) + 14, d.n(v, "d1"), "lbl halo", "middle", i)
        s += _t(x + slot * 0.36, B + 18, f"{y}{'E' if big else ''}", anchor="middle")
    if payout:
        pts = " ".join(f"{L + i * slot + slot * 0.5:.1f},{Y(v):.1f}" for i, v in enumerate(payout))
        s += f'<polyline class="line actual" pathLength="1" points="{pts}"/>\n'
    return s + labs + "</svg>"


def ranges(d, cid, title, desc, rows, price, lo, hi, step, beside=False):
    """rows: [(label, low, high, mark, big)]; a dot when low equals high, its label beside it if asked."""
    L, R, T = 236, 684, 26
    B = T + len(rows) * 50
    X = lambda v: L + (v - lo) / (hi - lo) * (R - L)  # noqa: E731
    s = svg_open(B + 28, cid, title, desc) + _axis_x(d, X, lo, hi, step, T - 6, B, lambda v: f"${v:.0f}")
    for i, (lab, a, b, mark, big) in enumerate(rows):
        y, cls = T + 6 + i * 50, "dot big" if big else "dot"
        s += _t(L - 14, y + 14, esc(lab), anchor="end")
        if abs(b - a) < 0.01:
            s += f'<circle class="{cls}" style="--i:{i};--dy:0px" cx="{X(a):.1f}" cy="{y + 9}" r="7"><title>{esc(lab)}</title></circle>\n' + (_t(X(a) + 13, y + 14, d.n(a, "usd0"), "lbl", "start", i) if beside else _t(X(a), y + 32, d.n(a, "usd0"), "lbl", "middle", i))
            continue
        s += f'<rect class="{cls}" style="--i:{i};--dy:0px" x="{X(a):.1f}" y="{y}" width="{X(b) - X(a):.1f}" height="18" rx="2"><title>{esc(lab)}</title></rect>\n'
        s += _t(X(a), y + 32, d.n(a, "usd0"), "lbl", "middle", i) + _t(X(b), y + 32, d.n(b, "usd0"), "lbl", "middle", i)
        if mark is not None:
            s += f'<line stroke="var(--paper)" stroke-width="3" x1="{X(mark):.1f}" x2="{X(mark):.1f}" y1="{y - 1}" y2="{y + 19}"/>\n' + _t(X(mark), y + 32, d.n(mark, "usd0"), "lbl big", "middle", i)
    s += f'<line class="line actual" pathLength="1" x1="{X(price):.1f}" x2="{X(price):.1f}" y1="{T - 6}" y2="{B}"/>\n' + _t(X(price), 12, f"Price {d.n(price, 'usd')}", "lbl big", "middle", 8)
    return s + "</svg>"
