"""Inline SVG charts for the sports teams page, in the site's chart style. Shared parts come from the oil charts.
Every number drawn goes through Doc.n() or Doc.s(), so the number trace covers the charts too."""
import importlib.util, os

_s = importlib.util.spec_from_file_location("oil_charts", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "oil-majors", "charts.py"))
O = importlib.util.module_from_spec(_s)
_s.loader.exec_module(O)
esc, svg_open, _t, _axis_x = O.esc, O.svg_open, O._t, O._axis_x


def values(d, cid, title, desc, rows):
    """rows: [(team, implied, low, middle, high, gap)], $ millions: the price's team value against the published range."""
    L, R, T, lo, hi = 92, 690, 50, 2000, 14000
    B = T + len(rows) * 58
    X = lambda v: L + (v - lo) / (hi - lo) * (R - L)  # noqa: E731
    s = svg_open(B + 28, cid, title, desc)
    s += (f'<circle class="dot big" style="--i:0;--dy:0px" cx="{L + 7}" cy="12" r="7"/>' + _t(L + 22, 16, "Inside the share price") +
          f'<rect class="dot short" style="--i:0;--dy:0px" x="{L + 190}" y="6" width="26" height="12" rx="2"/>' + _t(L + 224, 16, "Published values, lowest to highest"))
    s += _axis_x(d, X, lo, hi, 2000, T - 12, B, lambda v: f"${v / 1000:.0f}bn")
    for i, (nm, imp, a, m, b, gap) in enumerate(rows):
        y = T + 30 + i * 58
        s += _t(L - 14, y + 5, esc(nm), "lbl", "end")
        s += f'<rect class="dot short" style="--i:{i};--dy:0px" x="{X(a):.1f}" y="{y - 9}" width="{max(3, X(b) - X(a)):.1f}" height="18" rx="2"><title>{esc(nm)}: published values</title></rect>\n'
        s += f'<line class="axis" x1="{X(m):.1f}" x2="{X(m):.1f}" y1="{y - 13}" y2="{y + 13}"/>\n'
        s += f'<circle class="dot big" style="--i:{i};--dy:0px" cx="{X(imp):.1f}" cy="{y}" r="8"><title>{esc(nm)}: inside the share price</title></circle>\n'
        s += _t(X(imp), y - 15, d.n(imp, "bn"), "lbl big", "middle", i) + _t(X(b) + 10, y + 5, d.n(gap, "spct"), "lbl", "start", i)
    return s + "</svg>"


def deals(d, cid, title, desc, rows, mid):
    """rows: [(label, over)] as bars either side of Forbes's value."""
    L, R, T, lo, hi = 262, 660, 20, -0.1, 0.5
    B = T + len(rows) * 30 + 4
    X = lambda v: L + (v - lo) / (hi - lo) * (R - L)  # noqa: E731
    s = svg_open(B + 46, cid, title, desc) + _axis_x(d, X, lo, hi, 0.1, T - 6, B, lambda v: f"{v:+.0%}" if abs(v) > 1e-9 else "0%")
    s += f'<line class="axis" x1="{X(0):.1f}" x2="{X(0):.1f}" y1="{T - 6}" y2="{B}"/>\n'
    for i, (lab, v) in enumerate(rows):
        y, (a, b) = T + i * 30, sorted((X(0), X(v)))
        s += _t(L - 12, y + 15, esc(lab), anchor="end") + f'<rect class="dot" style="--i:{i};--dy:0px" x="{a:.1f}" y="{y + 2}" width="{b - a:.1f}" height="18" rx="2"><title>{esc(lab)}</title></rect>\n'
        s += _t(max(b, X(mid) if abs(b - X(mid)) < 50 else b) + 7, y + 16, d.n(v, "spct"), "lbl", "start", i)
    s += f'<line class="line naive" pathLength="1" x1="{X(mid):.1f}" x2="{X(mid):.1f}" y1="{T - 6}" y2="{B}"/>\n'
    return s + _t((L + R) / 2, B + 38, "Price paid against Forbes's latest value before the deal. Dashed: the median", anchor="middle") + "</svg>"


def waits(d, cid, title, desc, rows, names):
    """rows: [(test, [years per team])]; one mark per team."""
    L, R, T, lo, hi = 282, 690, 44, 0, 18
    B = T + len(rows) * 29 + 2
    X = lambda v: L + (min(max(v, lo), hi) - lo) / (hi - lo) * (R - L)  # noqa: E731
    shape = [lambda x, y, i, t: f'<circle class="dot big" style="--i:{i};--dy:0px" cx="{x:.1f}" cy="{y}" r="7"><title>{t}</title></circle>\n',
             lambda x, y, i, t: f'<circle class="dot" style="--i:{i};--dy:0px" cx="{x:.1f}" cy="{y}" r="5"><title>{t}</title></circle>\n',
             lambda x, y, i, t: f'<rect class="dot" style="--i:{i};--dy:0px" x="{x - 5:.1f}" y="{y - 5}" width="10" height="10" rx="1"><title>{t}</title></rect>\n',
             lambda x, y, i, t: f'<circle class="dot short" style="--i:{i};--dy:0px" cx="{x:.1f}" cy="{y}" r="7"><title>{t}</title></circle>\n']
    s, x = svg_open(B + 46, cid, title, desc), 20
    for nm, f in zip(names, shape):
        s += f(x, 12, 0, esc(nm)) + _t(x + 13, 16, esc(nm))
        x += 46 + 7.4 * len(nm)
    s += _axis_x(d, X, lo, hi, 3, T - 8, B, lambda v: f"{v:.0f}")
    for i, (lab, vs) in enumerate(rows):
        y = T + 12 + i * 29
        s += _t(L - 14, y + 4, esc(lab), anchor="end")
        for f, v, nm in zip(shape, vs, names):
            s += f(X(v), y, i, f"{esc(nm)}: {d.n(max(v, 0), 'd1')}")
    return s + _t((L + R) / 2, B + 38, "Years until a sale that each share price assumes", anchor="middle") + "</svg>"


def history(d, cid, title, desc, rows):
    """rows: [(label, implied, forbes, gap)] as paired columns."""
    L, R, T, B, hi = 56, 700, 40, 290, 18000
    Y = lambda v: B - v / hi * (B - T)  # noqa: E731
    slot = (R - L) / len(rows)
    s = svg_open(334, cid, title, desc)
    s += f'<rect class="dot short" style="--i:0;--dy:0px" x="{L}" y="4" width="12" height="12" rx="2"/>' + _t(L + 20, 15, "Forbes, both teams") + f'<rect class="dot big" style="--i:0;--dy:0px" x="{L + 170}" y="4" width="12" height="12" rx="2"/>' + _t(L + 190, 15, "Inside the share price, with the gap")
    for v in range(0, hi + 1, 6000):
        s += f'<line class="{"axis" if v == 0 else "grid"}" x1="{L}" x2="{R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}"/>\n' + _t(L - 8, Y(v) + 4, d.s(f"${v / 1000:.0f}bn", "axis"), anchor="end")
    for i, (lab, imp, f, gap) in enumerate(rows):
        x, w = L + i * slot + slot * 0.12, slot * 0.36
        for j, (v, cls) in enumerate(((f, " short"), (imp, " big"))):
            s += f'<rect class="dot{cls}" style="--i:{i * 2 + j};--dy:{B - Y(v):.0f}px" x="{x + j * (w + 3):.1f}" y="{Y(v):.1f}" width="{w:.1f}" height="{B - Y(v):.1f}" rx="2"><title>{esc(lab)}</title></rect>\n'
        s += _t(x + w * 1.5 + 3, Y(imp) - 7, d.n(gap, "pct0"), "lbl big", "middle", i * 2 + 1) + _t(x + w + 1, B + 20, d.st(lab, "history.csv"), anchor="middle")
    return s + "</svg>"
