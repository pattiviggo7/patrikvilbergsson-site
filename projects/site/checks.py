"""Site checks for the redesign. Run from the repo root: python3 projects/site/checks.py

Every figure on the home page must also appear on the page it links to, the home page
counts must match the Projects and Tools pages, every thumbnail must exist, be WebP under
100 KB and carry alt text, and no page may use dashes as punctuation. Recruiter view figures
must appear on the pages they link to, every local link and download must exist, and the
Eversource live price check must use the memo's fair values. Every indexable page carries
sharing tags, and the sitemap matches the indexable pages.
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
# Every tool has exactly one card on Home, either featured or in the tools row
tool_pages = sorted(re.findall(r'href="([a-z-]+\.html)"', "".join(re.findall(r'class="row" data-tool=.*?</h3>', tools, re.S))))
home_cards = re.findall(r'<a class="app" href="([a-z-]+\.html)"', home) + re.findall(r'<h3><a href="([a-z-]+\.html)"', "".join(re.findall(r'<article class="feature">.*?</article>', home, re.S)))
check("Home shows each tool once", len(set(tool_pages)) == n_tool and all(home_cards.count(t) == 1 for t in set(tool_pages)), ", ".join(tool_pages))
check("Home features four projects", home.count('<article class="report">') == 4)

# 2. Filter button counts match the categories
cats = re.findall(r'data-category="(\w+)"', projects)
for cat, n in re.findall(r'data-filter="(\w+)"[^>]*>[^<]*<span>(\d+)</span>', projects):
    want = len(cats) if cat == "all" else cats.count(cat)
    check(f"Filter count '{cat}'", int(n) == want, f"{n} vs {want}")

# 3. Every project and tool appears on the home page
linked = set(re.findall(r'class="row"[^>]*>\s*<a class="thumb" href="([^"]+)"', projects + tools))
home_links = set(re.findall(r'<a (?:class="[^"]*" )?href="([^"#]+\.html)"', home))
check("Home links every project and tool", linked <= home_links, ", ".join(sorted(linked - home_links)))

# 4. Every figure in a home row or the featured block appears on the page it links to
blocks = re.findall(r'<li class="row">.*?</li>', home, re.S)
blocks += re.findall(r'<article class="report">.*?</article>', home, re.S)
blocks += re.findall(r'<a class="app[^"]*" href=.*?</a>', home, re.S)
blocks += re.findall(r'<li><a href="[a-z-]+\.html"><b class="num">.*?</li>', home, re.S)
blocks += re.findall(r'<div><dt>[^<]*</dt><dd>.*?</dd></div>', home.split('class="ledger"')[1].split('</section>')[0], re.S)
features = re.findall(r'<article class="feature">.*?</article>', home, re.S)
check("Home has three featured projects", len(features) == 3)
blocks += [f + ' href="utilities.html"' for f in features]  # the utilities page rounds the bear and bull values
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

# Company logos: each has a source line, and a page that shows one says there is no affiliation
logo_sources = open(os.path.join(ROOT, "img/logos/SOURCES.md"), encoding="utf-8").read()
for f in sorted(os.listdir(os.path.join(ROOT, "img/logos"))):
    if f != "SOURCES.md": check(f"img/logos/{f} has a source", f"`{f}`" in logo_sources)
for path in sorted(glob.glob(os.path.join(ROOT, "*.html"))):
    page_html = open(path, encoding="utf-8").read()
    if "img/logos/" in page_html: check(f"{os.path.basename(path)}: says the companies are not affiliated", "do not endorse it" in page_html)

# 5. Thumbnails: exist, WebP, under 100 KB, alt text, size attributes
for p in pages:
    for tag in re.findall(r"<img[^>]*>", read(p)):
        src = re.search(r'src="([^"]+)"', tag).group(1)
        alt = re.search(r'alt="([^"]*)"', tag)
        check(f"{p}: {src} has alt text", bool(alt and (alt.group(1).strip() or src.startswith("img/photos/"))))  # background photos are decorative
        check(f"{p}: {src} has width and height", "width=" in tag and "height=" in tag)
        if src.startswith("img/"):
            ok = os.path.exists(src) and src.endswith((".webp", ".svg")) and os.path.getsize(src) < 100_000
            check(f"{p}: {src} is WebP or SVG under 100 KB", ok, f"{os.path.getsize(src) if os.path.exists(src) else 'missing'} bytes")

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

def hidden(path):
    """True when .vercelignore keeps this file off the live site (the plain patterns it uses: names and folders)."""
    for pat in read(".vercelignore").splitlines():
        pat = pat.strip()
        if not pat or pat.startswith("#"): continue
        rooted, name = pat.startswith("/") or "/" in pat.strip("/"), pat.strip("/")
        if path == name or path.startswith(name + "/") or (not rooted and name in path.split("/")): return True
    return False

# 8. Every local link and download on every page points to a file that exists
for p in pages:
    for href in re.findall(r'href="([^"#:?]+)(?:#[^"]*)?"', read(p)):
        if href.startswith(("http", "mailto", "/")) or href.endswith(".css"): continue
        check(f"{p}: link {href} exists", os.path.exists(href))
        check(f"{p}: link {href} is deployed", not hidden(href), "excluded by .vercelignore")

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

# 9b. The shared header and footer are the same on every page, and every photo names its source
import shell
for p in pages:
    h = read(p)
    check(f"{p}: shared header and footer", shell.apply(p[:-5], h) == h, "run projects/site/shell.py")
sources = read("img/photos/SOURCES.md")
for ph in sorted(os.listdir("img/photos")):
    if ph.endswith(".webp"):
        check(f"Photo {ph} has a source", f"`{ph}`" in sources)
        check(f"Photo {ph} is under 100 KB", os.path.getsize(f"img/photos/{ph}") < 100_000)

# 9c. The fair value bars on the home cards are the ones on the utilities page
hub = read("utilities.html")
for name, f in (("NextEra", features[0]), ("Duke", features[1])):
    for style in re.findall(r'style="(left:[^"]+)"', f):
        check(f"Home {name} bar {style}", style in hub or style.replace("left:", "--to:") in hub)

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

# 11. Sharing and search: every indexable page has a canonical URL, a favicon and a social card
#     whose image exists; the sitemap lists exactly the indexable pages; robots.txt and 404 exist.
SITE = "https://patrikvilbergsson.com"
SHARE_EXEMPT = {"whoop.html"}  # edited in its own project branch; gets its tags there
indexable = [p for p in pages if p != "404.html" and 'name="robots" content="noindex"' not in read(p)]
for p in pages:
    if p in SHARE_EXEMPT: continue
    h = read(p)
    check(f"{p}: favicon linked", 'rel="icon" href="/favicon.svg"' in h and 'rel="apple-touch-icon"' in h)
for p in indexable:
    if p in SHARE_EXEMPT: continue
    h, slug = read(p), p[:-5]
    url = SITE + ("/" if slug == "index" else "/" + slug)
    check(f"{p}: canonical is {url}", f'<link rel="canonical" href="{url}">' in h)
    check(f"{p}: og:url matches canonical", f'<meta property="og:url" content="{url}">' in h)
    t = re.search(r"<title>(.*?)</title>", h); ot = re.search(r'property="og:title" content="(.*?)"', h)
    check(f"{p}: og:title equals the title", t and ot and t.group(1) == ot.group(1))
    d = re.search(r'name="description" content="(.*?)"', h); od = re.search(r'property="og:description" content="(.*?)"', h)
    check(f"{p}: og:description equals the description", d and od and d.group(1) == od.group(1))
    img = re.search(r'property="og:image" content="' + re.escape(SITE) + r'/(.*?)"', h)
    check(f"{p}: social card image exists", img and os.path.exists(img.group(1)), img and img.group(1))
    check(f"{p}: large card for LinkedIn and X", 'name="twitter:card" content="summary_large_image"' in h)
sm = read("sitemap.xml")
listed = sorted(re.findall(r"<loc>" + re.escape(SITE) + r"/(.*?)</loc>", sm))
want = sorted("" if p == "index.html" else p[:-5] for p in indexable)
check("Sitemap lists exactly the indexable pages", listed == want, f"{listed} vs {want}")
check("robots.txt points to the sitemap", SITE + "/sitemap.xml" in read("robots.txt"))
check("404 page exists and is noindex", os.path.exists("404.html") and 'content="noindex"' in read("404.html"))
check("404 page uses root relative links only", not re.search(r'(?:href|src)="(?!https?:|mailto:|/|#)', read("404.html")))
for f in ("favicon.ico", "favicon.svg", "apple-touch-icon.png"):
    check(f"{f} exists", os.path.exists(f))

# 12. Process page: the check counts and total match projects/site/checks-summary.json, which
#     run_checks.py writes after running every script (CI warns when the summary is out of date).
import json
summary = json.load(open("projects/site/checks-summary.json"))
proc = read("process.html")
for row in summary["projects"]:
    m = re.search(r'data-checks="' + row["slug"] + r'">([\d,]+)<', proc)
    check(f"Process page: {row['name']} shows {row['checks']:,} checks", m and int(m.group(1).replace(",", "")) == row["checks"], m and m.group(1))
    check(f"Process page: {row['name']} links to {row['page']}", f'<a href="{row["page"]}">{row["name"]}</a>' in proc)
m = re.search(r"data-checks-total>([\d,]+) checks", proc)
check("Process page total equals the sum of its rows", m and int(m.group(1).replace(",", "")) == summary["live_total"] == sum(r["checks"] for r in summary["projects"]), m and m.group(1))

failed = [r for r in results if not r[1]]
for name, ok, detail in results:
    if not ok or "-v" in sys.argv:
        print(("PASS " if ok else "FAIL ") + name + (f"  ({detail})" if detail and not ok else ""))
print(f"{len(results) - len(failed)} of {len(results)} checks pass")
sys.exit(1 if failed else 0)
