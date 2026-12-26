"""Shared helpers for the Stage 6 reports: number registry, HTML layout in the site's design, PDF printing.

Every number that appears in a report body goes through Doc.n() (a model output, formatted here) or Doc.s()
(a sourced figure typed into the text, with its source). checks_reports.py then extracts every number from
the rendered text and fails if any is not in the registry, so no figure can be typed in untraced.
"""
import html as _html, os, re, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SITE = os.path.dirname(os.path.dirname(ROOT))
FONTS = os.path.join(SITE, "fonts")
CHARTS = os.path.join(ROOT, "charts")

CSS = """
@font-face{font-family:'Plex Sans';src:url('file://%(f)s/ibm-plex-sans-latin-400-normal.woff2');font-weight:400}
@font-face{font-family:'Plex Sans';src:url('file://%(f)s/ibm-plex-sans-latin-600-normal.woff2');font-weight:600 700}
@font-face{font-family:'Plex Mono';src:url('file://%(f)s/ibm-plex-mono-latin-400-normal.woff2');font-weight:400}
@font-face{font-family:'Source Serif';src:url('file://%(f)s/source-serif-4-latin-400-normal.woff2');font-weight:400}
@font-face{font-family:'Source Serif';src:url('file://%(f)s/source-serif-4-latin-600-normal.woff2');font-weight:600 700}
@page{size:Letter;margin:0.62in 0.7in 0.7in;@bottom-left{content:''}}
:root{--navy:#101B2B;--paper:#F3F0E9;--gold:#C5A46D;--slate:#263B54;--ink:#1c232c;--rule:#d9d4ca;--muted:#5b6573}
body{font-family:'Plex Sans',Arial,sans-serif;font-size:9.7pt;line-height:1.45;color:var(--ink);margin:0}
h1,h2,h3{font-family:'Source Serif',Georgia,serif;color:var(--navy);font-weight:600}
h2{font-size:15pt;margin:0 0 6pt;padding-bottom:3pt;border-bottom:1.5px solid var(--gold);break-after:avoid}
h3{font-size:11pt;margin:10pt 0 3pt;break-after:avoid}
p{margin:0 0 6pt} ul{margin:2pt 0 6pt 14pt;padding:0} li{margin:2pt 0}
.sec{page-break-before:always}
.cover{background:var(--navy);color:#F3F0E9;margin:-0.62in -0.7in 0;padding:0.75in 0.7in 0.5in;min-height:9.3in;box-sizing:border-box;page-break-after:always}
.cover h1{color:#F3F0E9;font-size:25pt;line-height:1.15;margin:8pt 0 10pt}
.cover .eye{font-family:'Plex Mono',monospace;font-size:8.5pt;color:var(--gold);letter-spacing:.06em;text-transform:uppercase}
.cover .lede{font-size:11.5pt;line-height:1.45;color:#d9dde3;max-width:6.2in}
.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:10pt;margin:18pt 0}
.stat{border-top:1.5px solid var(--gold);padding-top:6pt}
.stat b{display:block;font-family:'Source Serif',serif;font-size:21pt;color:#fff;font-weight:600}
.stat span{font-size:8.5pt;color:#c4cad3}
.cover table{color:#e8ebef} .cover th{background:#1d2b40;color:#fff} .cover td,.cover th{border-color:#2c3c55}
.cover .small{color:#9aa3af}
table{border-collapse:collapse;width:100%%;font-size:8.6pt;margin:4pt 0 8pt;break-inside:avoid}
th,td{border-bottom:1px solid var(--rule);padding:2.6pt 5pt;text-align:left;vertical-align:top}
th{background:#ebe7de;font-weight:600;color:var(--navy)} td.n,th.n{text-align:right;font-family:'Plex Mono',monospace;font-size:8.3pt}
tr.tot td{font-weight:600;border-top:1px solid var(--slate)}
.lab{font-family:'Plex Mono',monospace;font-size:7.2pt;color:var(--muted)}
.box{background:var(--paper);border-left:3px solid var(--gold);padding:7pt 10pt;margin:6pt 0 9pt;break-inside:avoid}
.box h3{margin-top:0}
.fig{margin:6pt 0 10pt;break-inside:avoid} .fig img{width:100%%} .fig .cap{font-size:7.8pt;color:var(--muted)}
.two{display:grid;grid-template-columns:1fr 1fr;gap:12pt}
.small{font-size:7.8pt;color:var(--muted)}
.find{display:grid;grid-template-columns:22pt 1fr;gap:4pt;margin:5pt 0;break-inside:avoid}
.find .k{font-family:'Source Serif',serif;font-size:15pt;color:var(--gold);font-weight:600;line-height:1}
.refs p{padding-left:18pt;text-indent:-18pt;font-size:8.3pt}
"""


def esc(t):
    return _html.escape(str(t))


class Doc:
    def __init__(self, title):
        self.title = title
        self.reg = {}  # formatted text -> source
        self.parts = []

    # ---------- numbers ----------
    def n(self, v, kind="x", src="model"):
        """Format a model figure and register it. kinds: usd, usd0, pct, pct0, pp, x, x1, m (millions), bn, int, sgn."""
        if v is None:
            return "n/a"
        f = {"usd": lambda: f"${v:,.2f}", "usd0": lambda: f"${v:,.0f}", "usd1": lambda: f"${v:,.1f}",
             "pct": lambda: f"{v:.1%}", "pct0": lambda: f"{v:.0%}", "pct2": lambda: f"{v:.2%}",
             "spct": lambda: f"{v:+.1%}", "pp": lambda: f"{v * 100:+.1f} points",
             "x": lambda: f"{v:.2f}", "x1": lambda: f"{v:.1f}x", "xx": lambda: f"{v:.2f}x",
             "m": lambda: f"{v:,.0f}", "bn": lambda: f"${v / 1000:,.1f}bn", "bn0": lambda: f"${v / 1000:,.0f}bn",
             "int": lambda: f"{v:,.0f}", "d1": lambda: f"{v:,.1f}", "susd": lambda: f"{'+' if v >= 0 else '-'}${abs(v):,.2f}"}[kind]()
        self.reg[f] = src
        return f

    def s(self, text, src):
        """A sourced figure written into the text (for example an allowed ROE from a filing)."""
        self.reg[text] = src
        return text

    def st(self, text, src):
        """Register every number inside a sourced piece of text (a table cell copied from a sourced file)."""
        for tok in NUM.findall(text):
            self.reg[tok] = src
        return esc(text)

    # ---------- layout ----------
    def add(self, h):
        self.parts.append(h)

    def table(self, head, rows, num_from=1, tot=None, cls=""):
        h = "<table class='%s'><tr>" % cls + "".join(
            f"<th class='{'n' if i >= num_from else ''}'>{esc(x)}</th>" for i, x in enumerate(head)) + "</tr>"
        for j, r in enumerate(rows):
            h += f"<tr class='{'tot' if tot and j in tot else ''}'>" + "".join(
                f"<td class='{'n' if i >= num_from else ''}'>{x}</td>" for i, x in enumerate(r)) + "</tr>"
        return h + "</table>"

    def fig(self, name, cap):
        return f"<div class='fig'><img src='file://{CHARTS}/{name}.png'><div class='cap'>{cap}</div></div>"

    def html(self):
        return ("<!doctype html><html><head><meta charset='utf-8'><title>%s</title><style>%s</style></head><body>%s</body></html>"
                % (esc(self.title), CSS % {"f": FONTS}, "\n".join(self.parts)))

    def write(self, stem):
        os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
        hp = os.path.join(HERE, "out", stem + ".html")
        open(hp, "w").write(self.html())
        import json
        json.dump(self.reg, open(os.path.join(HERE, "out", stem + ".numbers.json"), "w"), indent=0)
        pdf = os.path.join(ROOT, "docs", stem + ".pdf")
        os.makedirs(os.path.dirname(pdf), exist_ok=True)
        subprocess.run(["node", os.path.join(HERE, "print_pdf.js"), hp, pdf], check=True)
        return pdf


NUM = re.compile(r"[-+]?\$?\d(?:[\d,]*\d)?(?:\.\d+)?(?:%|x|bn|m)?")


def text_numbers(html_text):
    """Numbers in the visible body text, skipping the references section (accessions, dates of sources)."""
    t = re.sub(r"<div class='refs'>.*?</div><!--/refs-->", " ", html_text, flags=re.S)
    t = re.sub(r"<style>.*?</style>|<img[^>]*>|<span class='lab'>.*?</span>", " ", t, flags=re.S)
    t = _html.unescape(re.sub(r"<[^>]+>", " ", t))
    return NUM.findall(t)
