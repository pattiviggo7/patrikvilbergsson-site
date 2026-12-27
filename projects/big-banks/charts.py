"""Inline SVG charts for the bank pages and PDF reports. The shared pieces (axes, bridge, ranges) come from the oil charts;
the four below are the bank ones. Every number drawn goes through Doc.n() or Doc.s(), so the number trace covers the charts too."""
import importlib.util, os

_p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "oil-majors", "charts.py")
_s = importlib.util.spec_from_file_location("oil_charts", _p)
O = importlib.util.module_from_spec(_s)
_s.loader.exec_module(O)
esc, svg_open, _t, _axis_x, bridge, ranges = O.esc, O.svg_open, O._t, O._axis_x, O.bridge, O.ranges
pc = lambda v: f"{v:.0%}"  # noqa: E731


def board(d, cid, title, desc, rows):
    """rows: [(bank, average, target low, target high, needed)]: one line per bank on a common return axis."""
    L, R, T, lo, hi = 160, 690, 46, 0.06, 0.24
    B = T + len(rows) * 58
    X = lambda v: L + (v - lo) / (hi - lo) * (R - L)  # noqa: E731
    s = svg_open(B + 28, cid, title, desc)
    s += (f'<circle class="dot short" style="--i:0;--dy:0px" cx="{L + 6}" cy="12" r="6"/>' + _t(L + 18, 16, "Average 2016 to 2025") +
          f'<rect class="dot" style="--i:0;--dy:0px" x="{L + 172}" y="6" width="18" height="12" rx="2"/>' + _t(L + 196, 16, "Target") +
          f'<circle class="dot big" style="--i:0;--dy:0px" cx="{L + 264}" cy="12" r="7"/>' + _t(L + 278, 16, "Needed by the share price"))
    s += _axis_x(d, X, lo, hi, 0.03, T - 10, B, pc)
    for i, (nm, avg, tl, th, need) in enumerate(rows):
        y = T + 24 + i * 58
        s += _t(L - 14, y + 5, esc(nm), "lbl", "end") + f'<line class="grid" x1="{X(min(avg, need)):.1f}" x2="{X(max(th, need)):.1f}" y1="{y}" y2="{y}"/>\n'
        s += f'<rect class="dot" style="--i:{i};--dy:0px" x="{X(tl) - 4:.1f}" y="{y - 9}" width="{X(th) - X(tl) + 8:.1f}" height="18" rx="2"><title>{esc(nm)}: target</title></rect>\n'
        s += f'<circle class="dot short" style="--i:{i};--dy:0px" cx="{X(avg):.1f}" cy="{y}" r="6"><title>{esc(nm)}: average {d.n(avg, "pct")}</title></circle>\n'
        s += f'<circle class="dot big" style="--i:{i};--dy:0px" cx="{X(need):.1f}" cy="{y}" r="8"><title>{esc(nm)}: needed</title></circle>\n' + _t(X(need), y - 14, d.n(need, "pct"), "lbl big", "middle", i)
    return s + "</svg>"


def gaps(d, cid, title, desc, rows, names):
    """rows: [(test, [gap in points per bank])] against a zero line that is each bank's own target."""
    L, R, T, lo, hi = 262, 690, 34, -8, 10
    B = T + len(rows) * 27 + 4
    X = lambda v: L + (v - lo) / (hi - lo) * (R - L)  # noqa: E731
    s = svg_open(B + 46, cid, title, desc)
    x = 160
    for nm, cls in names:
        s += (f'<circle class="{cls}" style="--i:0;--dy:0px" cx="{x + 6}" cy="12" r="6"/>') + _t(x + 18, 16, esc(nm))
        x += 34 + 7.6 * len(nm)
    s += _axis_x(d, X, lo, hi, 2, T - 4, B, lambda v: f"{v:+.0f}" if v else "0")
    s += f'<line class="axis" x1="{X(0):.1f}" x2="{X(0):.1f}" y1="{T - 4}" y2="{B}"/>\n' + _t(X(0), B + 38, "Needed return less the middle of the bank's own target, points", anchor="middle")
    for i, (lab, vals) in enumerate(rows):
        y = T + 12 + i * 27
        s += _t(L - 12, y + 4, esc(lab), anchor="end")
        for v, (nm, cls) in zip(vals, names):
            s += f'<circle class="{cls}" style="--i:{i};--dy:0px" cx="{X(v * 100):.1f}" cy="{y}" r="6"><title>{esc(nm)}: {d.n(v, "pp")}, {esc(lab)}</title></circle>\n'
    return s + "</svg>"


def bar_vs(d, cid, title, desc, rows, now, lo=0.08, hi=0.24):
    """rows: [(year, needed, delivered over the next years or None)], then today's need as the last point."""
    L, R, T, B = 60, 640, 40, 270
    n = len(rows) + 1
    X = lambda i: L + 20 + i * (R - L - 40) / (n - 1)  # noqa: E731
    Y = lambda v: B - (v - lo) / (hi - lo) * (B - T)  # noqa: E731
    s = svg_open(306, cid, title, desc)
    s += (f'<circle class="dot big" style="--i:0;--dy:0px" cx="{L + 6}" cy="12" r="6"/>' + _t(L + 18, 16, "Return the year end price needed") +
          f'<circle class="dot short" style="--i:0;--dy:0px" cx="{L + 262}" cy="12" r="6"/>' + _t(L + 274, 16, "Average earned over the next three years"))
    v = lo
    while v <= hi + 1e-9:
        s += f'<line class="grid" x1="{L}" x2="{R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}"/>\n' + _t(L - 8, Y(v) + 4, d.s(pc(v), "axis"), anchor="end")
        v += 0.04
    pts = [need for _, need, _ in rows] + [now]
    s += '<polyline class="line actual" pathLength="1" points="' + " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(pts)) + '"/>\n'
    for i, v in enumerate(pts):
        lab = rows[i][0] if i < len(rows) else "Now"
        s += f'<circle class="dot big" style="--i:{i};--dy:0px" cx="{X(i):.1f}" cy="{Y(v):.1f}" r="6"><title>{lab}: needed {d.n(v, "pct")}</title></circle>\n' + _t(X(i), B + 20, str(lab), anchor="middle")
        if i < len(rows) and rows[i][2]:
            u = rows[i][2]
            s += f'<circle class="dot short" style="--i:{i};--dy:0px" cx="{X(i):.1f}" cy="{Y(u):.1f}" r="6"><title>{lab}: earned after {d.n(u, "pct")}</title></circle>\n'
    s += _t(X(0), Y(pts[0]) + 22, d.n(pts[0], "pct"), "lbl big", "middle", 0) + _t(X(n - 1) + 12, Y(now) + 4, d.n(now, "pct"), "lbl big", "start", n)
    return s + "</svg>"


def returns(d, cid, title, desc, hist, model, ke, need, top=0.25):
    """Ten years of reported ROTCE as bars, the model's path to 2031, the cost of equity and the return the price needs as lines."""
    L, R, T, B = 50, 618, 42, 268
    n = len(hist) + len(model)
    Y = lambda v: B - v / top * (B - T)  # noqa: E731
    slot = (R - L) / n
    s, labs = svg_open(304, cid, title, desc), ""
    s += (f'<rect class="dot" style="--i:0;--dy:0px" x="{L}" y="6" width="14" height="12" rx="2"/>' + _t(L + 20, 16, "Reported ROTCE") +
          f'<rect class="dot big" style="--i:0;--dy:0px" x="{L + 150}" y="6" width="14" height="12" rx="2"/>' + _t(L + 170, 16, "Model, base case"))
    v = 0
    while v <= top + 1e-9:
        s += f'<line class="grid" x1="{L}" x2="{R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}"/>\n' + _t(L - 8, Y(v) + 4, d.s(pc(v), "axis"), anchor="end")
        v += 0.05
    for i, (y, v) in enumerate(hist + model):
        x, h, big = L + i * slot + slot * 0.12, Y(0) - Y(v), i >= len(hist)
        s += f'<rect class="dot{" big" if big else ""}" style="--i:{i};--dy:{h:.0f}px" x="{x:.1f}" y="{Y(v):.1f}" width="{slot * 0.76:.1f}" height="{h:.1f}" rx="2"><title>{y}: {d.n(v, "pct")}</title></rect>\n'
        labs += _t(x + slot * 0.38, B + 18, f"{y % 100:02d}{'E' if big else ''}", anchor="middle")
    for lab, val in (("Price needs", need), ("Cost of equity", ke)):
        off = 0 if abs(need - ke) > 0.02 else (-16 if val == need else 12)
        s += f'<line class="line actual" pathLength="1" x1="{L}" x2="{R}" y1="{Y(val):.1f}" y2="{Y(val):.1f}"/>\n'
        labs += _t(R + 6, Y(val) - 1 + off, lab, "tick", "start") + _t(R + 6, Y(val) + 14 + off, d.n(val, "pct"), "lbl big", "start", 8)
    return s + labs + "</svg>"


def recession(d, cid, title, desc, rows, top=0.35):
    """rows: [(bank, dollars a share, share of price)] as horizontal bars."""
    L, R, T = 160, 600, 12
    B = T + len(rows) * 46
    X = lambda v: L + v / top * (R - L)  # noqa: E731
    s = svg_open(B + 28, cid, title, desc) + _axis_x(d, X, 0, top, 0.05, T - 4, B, pc)
    for i, (nm, usd, sh) in enumerate(rows):
        y = T + 6 + i * 46
        s += _t(L - 14, y + 19, esc(nm), "lbl", "end") + f'<rect class="dot{" big" if i == 0 else ""}" style="--i:{i};--dy:0px" x="{L}" y="{y}" width="{X(sh) - L:.1f}" height="28" rx="2"><title>{esc(nm)}</title></rect>\n'
        s += _t(X(sh) + 8, y + 19, f"{d.n(sh, 'pct0')}, {d.n(usd, 'usd0')} a share", "lbl", "start", i)
    return s + "</svg>"


def scatter(d, cid, title, desc, pts, a, b, focus):
    L, R, T, B, x0, x1, y1 = 60, 690, 24, 300, 0.10, 0.28, 3.5
    X = lambda v: L + (v - x0) / (x1 - x0) * (R - L)  # noqa: E731
    Y = lambda v: B - v / y1 * (B - T)  # noqa: E731
    s = svg_open(344, cid, title, desc) + _t(L, 12, "Price to tangible book", "axis-label") + _t(R, B + 38, "Return on tangible common equity, 2026", "axis-label", "end")
    for k in range(0, 4):
        s += f'<line class="grid" x1="{L}" x2="{R}" y1="{Y(k):.1f}" y2="{Y(k):.1f}"/>\n' + _t(L - 8, Y(k) + 4, d.s(f"{k}x", "axis"), anchor="end")
    for k in range(10, 29, 3):
        s += _t(X(k / 100), B + 18, d.s(f"{k}%", "axis"), anchor="middle")
    s += f'<line class="line actual" pathLength="1" x1="{X(0.11):.1f}" x2="{X(0.27):.1f}" y1="{Y(a + b * 0.11):.1f}" y2="{Y(a + b * 0.27):.1f}"/>\n'
    for i, p in enumerate(pts):
        big = p["t"] in focus
        s += f'<circle class="dot{" big" if big else ""}" style="--i:{i};--dy:0px" cx="{X(p["roe"]):.1f}" cy="{Y(p["pb"]):.1f}" r="7"><title>{esc(p["name"])}</title></circle>\n'
        up = p["pb"] >= p["line"] and p["t"] != "PNC"
        if p["t"] == "USB":
            up = False
        if p["t"] == "PNC":
            up = True
        s += _t(X(p["roe"]) + (-10 if up else 11), Y(p["pb"]) + (-7 if up else 16), esc(p["name"]), "lbl big" if big else "lbl", "end" if up else "start", i)
    return s + "</svg>"
