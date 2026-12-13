"""Site checks for the redesign. Run from the repo root: python3 projects/site/checks.py

Every figure on the home page must also appear on the page it links to, the home page
counts must match the Projects and Tools pages, every thumbnail must exist, be WebP under
100 KB and carry alt text, and no page may use dashes as punctuation. Recruiter view figures
must appear on the pages they link to, every local link and download must exist, and the
Eversource live price check must use the memo's fair values.
"""
import glob, os, re, sys
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.chdir(ROOT)
results = []

def check(name, ok, detail=""):
    results.append((name, ok, detail))

def read(p):
    return open(p, encoding="utf-8").read()

class Text(HTMLParser):
    """Visible text, skipping script, style and svg."""
    def __init__(self):
        super().__init__(); self.skip = 0; self.parts = []
    def handle_starttag(self, tag, a):
        if tag in ("script", "style", "svg", "pre", "code"): self.skip += 1
    def handle_endtag(self, tag):
        if tag in ("script", "style", "svg", "pre", "code") and self.skip: self.skip -= 1
    def handle_data(self, d):
        if not self.skip: self.parts.append(d)

def text(html):
    t = Text(); t.feed(html); return " ".join(" ".join(t.parts).split())

pages = sorted(glob.glob("*.html"))
home, projects, tools = read("index.html"), read("projects.html"), read("tools.html")

# 1. Counts on the home page match the rows on Projects and Tools
n_proj = len(re.findall(r'class="row" data-category=', projects))
n_tool = len(re.findall(r'class="row" data-tool=', tools))
for key, n in (("projects", n_proj), ("tools", n_tool)):
    fb = re.search(r'data-count="%s">(\d+)<' % key, home)
    if fb: check(f"Home {key} count matches its page", int(fb.group(1)) == n, f"{fb.group(1)} vs {n}")
# The home tools heading names the number of tools in words
words = {3: "Three", 4: "Four", 5: "Five", 6: "Six", 7: "Seven"}
check("Home tools heading count matches tools.html", f">{words.get(n_tool, n_tool)} tools you can use" in home, f"{n_tool} tools")
check("Home features four projects", home.count('<article class="report">') == 4)

# 2. Filter button counts match the categories
cats = re.findall(r'data-category="(\w+)"', projects)
for cat, n in re.findall(r'data-filter="(\w+)"[^>]*>[^<]*<span>(\d+)</span>', projects):
    want = len(cats) if cat == "all" else cats.count(cat)
    check(f"Filter count '{cat}'", int(n) == want, f"{n} vs {want}")

# 3. Every project and tool appears on the home page
linked = set(re.findall(r'class="row"[^>]*>\s*<a class="thumb" href="([^"]+)"', projects + tools))
home_links = set(re.findall(r'<a class="(?:thumb|more|app[^"]*)" href="([^"]+)"', home))
check("Home links every project and tool", linked <= home_links, ", ".join(sorted(linked - home_links)))

# 4. Every figure in a home row or the featured block appears on the page it links to
blocks = re.findall(r'<li class="row">.*?</li>', home, re.S)
blocks += re.findall(r'<article class="report">.*?</article>', home, re.S)
blocks += re.findall(r'<a class="app[^"]*" href=.*?</a>', home, re.S)
blocks += re.findall(r'<li><a href="[a-z-]+\.html"><b class="num">.*?</li>', home, re.S)
blocks += re.findall(r'<div><dt>[^<]*</dt><dd>.*?</dd></div>', home.split('class="ledger"')[1].split('</section>')[0], re.S)
note = re.search(r'<p class="note-title".*?</figcaption>', home, re.S).group(0)
blocks.append(note.replace('<a href="hubspot.html">', '<a href="hubspot.html">'))
num_re = re.compile(r'\$?\d[\d,]*(?:\.\d+)?(?:%|x|B|M)?')
for b in blocks:
    targets = sorted(set(re.findall(r'href="([a-z-]+\.html)"', b)))
    body = " ".join(text(read(t)) for t in targets)
    for n in set(num_re.findall(text(b))):
        if n in ("2026", "2025", "2022", "2024", "2021", "2019", "1", "100") or n.endswith(","): continue
        bare = n.rstrip("%xBM").lstrip("$")
        ok = n in body or bare in body
        if not ok and n.endswith("%"):
            # a rounded percentage is fine if the page has the unrounded figure (72.5% shown as 73%)
            ok = any(int(float(v) + 0.5) == float(bare) for v in re.findall(r"(\d+\.\d+)%", body))
        check(f"Home figure {n} found on {', '.join(targets)}", ok)

# 5. Thumbnails: exist, WebP, under 100 KB, alt text, size attributes
for p in pages:
    for tag in re.findall(r"<img[^>]*>", read(p)):
        src = re.search(r'src="([^"]+)"', tag).group(1)
        alt = re.search(r'alt="([^"]*)"', tag)
        check(f"{p}: {src} has alt text", bool(alt and alt.group(1).strip()))
        check(f"{p}: {src} has width and height", "width=" in tag and "height=" in tag)
        if src.startswith("img/"):
            ok = os.path.exists(src) and src.endswith(".webp") and os.path.getsize(src) < 100_000
            check(f"{p}: {src} is WebP under 100 KB", ok, f"{os.path.getsize(src) if os.path.exists(src) else 'missing'} bytes")

# 6. Every page: no dashes as punctuation, no Google Fonts, theme toggle present
for p in pages:
    h = read(p); t = text(h)
    # en dashes in APA page ranges (60–70) are correct and allowed
    bad = [m for m in re.findall(r".{0,20}(?:—|–| - ).{0,20}", t) if not re.search(r"\d–\d", m)]
    check(f"{p}: no dashes as punctuation", not bad, " | ".join(bad[:3]))
    check(f"{p}: no Google Fonts", "fonts.googleapis" not in h)
    check(f"{p}: theme toggle", "data-theme-toggle" in h)
    check(f"{p}: no placeholder text", not re.search(r"screenshot pending|placeholder", t, re.I))

# 7. Recruiter view: every figure in a project item appears on the page it links to
rv = read("recruiter.html")
for b in re.findall(r"<li>\s*<span class=\"fig\">.*?</li>", rv, re.S):
    target = re.search(r'href="([a-z-]+\.html)"', b).group(1)
    body = text(read(target))
    for n in set(num_re.findall(text(b))):
        if n in ("1", "2026") or n.endswith(","): continue
        check(f"Recruiter figure {n} found on {target}", n in body or n.lstrip("$") in body)

# 8. Every local link and download on every page points to a file that exists
for p in pages:
    for href in re.findall(r'href="([^"#:?]+)(?:#[^"]*)?"', read(p)):
        if href.startswith(("http", "mailto", "/")) or href.endswith(".css"): continue
        check(f"{p}: link {href} exists", os.path.exists(href))

# 9. Eversource live check uses the same fair values as the memo's table
ev = read("eversource.html")
live = re.search(r'data-live-price data-bear="([\d.]+)" data-base="([\d.]+)" data-bull="([\d.]+)" data-min="([\d.]+)" data-max="([\d.]+)"', ev)
table = re.search(r"Estimated fair value</strong></td><td class=\"num\"><strong>\$([\d.]+)</strong></td><td class=\"num\"><strong>\$([\d.]+)</strong></td><td class=\"num\"><strong>\$([\d.]+)", ev)
check("Eversource live check fair values match the table", live and table and live.groups()[:3] == table.groups(), f"{live and live.groups()} vs {table and table.groups()}")
if live:
    bear, base, bull, lo, hi = map(float, live.groups())
    pos = lambda v: round((v - lo) / (hi - lo) * 100, 2)
    for name, v in (("bear", bear), ("base", base), ("price", 72.52)):
        check(f"Eversource range bar places {name} at {pos(v)}%", f"left:{pos(v)}%" in ev)
    check("Eversource range bar width", f"width:{round(pos(bull) - pos(bear), 2)}%" in ev)
    for k, v in (("base", base), ("bear", bear), ("bull", bull)):
        pct = (v / 72.52 - 1) * 100
        check(f"Eversource fallback {k} wording", f"{abs(pct):.1f}% {'above' if pct >= 0 else 'below'}" in ev)
check("Price function exists", os.path.exists("api/es-price.js"))

# 10. Home featured charts: every position comes from the project's own published data
fp = read("hubspot-plan.html")
def q3(panel_x):
    """Q3 y value of the worst, base, best and reported lines in one hubspot-plan chart panel."""
    out = []
    for pts in re.findall(r'<polyline class="line[^"]*"[^>]*points="([^"]+)"', fp):
        xy = [tuple(map(float, q.split(","))) for q in pts.split()]
        if xy[0][0] == panel_x: out.append(xy[3][1])
    return out
for name, x0 in (("customers", 70.0), ("revenue per customer", 430.0)):
    worst, plan, best, actual = q3(x0)
    pos = lambda y: round(min(100.0, (worst - y) / (worst - best) * 100), 1)
    row = re.search(r'<i class="vplan" style="left:([\d.]+)%"></i><b class="vdot" style="--from:([\d.]+)%;--to:([\d.]+)%"', home[home.index(">Customers<" if name == "customers" else ">Revenue per customer<"):])
    check(f"Home budget chart: {name} plan at {pos(plan)}%", row and float(row.group(1)) == pos(plan) == float(row.group(2)), row and row.groups())
    check(f"Home budget chart: {name} reported at {pos(actual)}%", row and float(row.group(3)) == pos(actual), row and row.groups())
if live:
    evpos = lambda v: round((v - lo) / (hi - lo) * 100, 2)
    for label, v in (("bear", bear), ("base", base), ("price", 72.52), ("bull", bull)):
        check(f"Home Eversource chart places {label} at {evpos(v)}%", f"left:{evpos(v)}%" in home.split('class="viz viz-ev"')[1].split("</figure>")[0])
cp = read("client-portfolio.html")
hits = [i + 1 for i, li in enumerate(re.findall(r"<li[^>]*></li>", home.split('class="cpranks"')[1].split("</ol>")[0])) if "hit" in li]
ranks = sorted(int(r) for r in re.findall(r"(?:Cadence is|Tractor Supply|Baidu|Rockwell) (\d+)(?:th|st)", cp))
check("Home client chart highlights ranks 15, 16, 17, 21 of 27", hits == ranks == [15, 16, 17, 21], f"{hits} vs {ranks}")
check("Home Eversource range width", f"width:{round(evpos(bull) - evpos(bear), 2)}%" in home)
check("Home client chart bar is 61.1%", "--w:61.1%" in home and "together hold 61.1%" in cp)

failed = [r for r in results if not r[1]]
for name, ok, detail in results:
    if not ok or "-v" in sys.argv:
        print(("PASS " if ok else "FAIL ") + name + (f"  ({detail})" if detail and not ok else ""))
print(f"{len(results) - len(failed)} of {len(results)} checks pass")
sys.exit(1 if failed else 0)
