"""The header and footer every page shares, in one place.

    python3 projects/site/shell.py          rewrites both on every root HTML page
    python3 projects/site/shell.py --check  fails if a page differs from what this file would write

Each page keeps its own data note in the footer (<p class="foot-note">). 404.html is served from
any depth, so its links start at the root. projects/equity-research/site/build_pages.py uses the
same two functions.
"""
import glob, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RESEARCH = {"equity-research", "nextera", "duke", "nee-vs-duk", "eversource", "utilities", "oil-majors", "exxonmobil", "chevron",
            "conocophillips", "big-banks", "jpmorgan", "bank-of-america", "wells-fargo", "citigroup", "visa-vs-mastercard", "nextera-dominion"}
PROJECTS = {"projects", "tools", "process", "recruiter", "client-portfolio", "first-cheque-to-exit", "follow-the-money",
            "hubspot", "hubspot-plan", "ma-form-d", "ma-sports-betting", "next-round", "research-copilot", "time-to-exit",
            "whoop", "break-even", "compound-interest", "dcf", "explainer", "portfolio"}
MARK = ('<svg class="mark" viewBox="0 0 121 76" aria-hidden="true" focusable="false"><path fill="currentColor" d="M50 21.1Q50 15.9 47.8 '
        '12.4Q45.7 8.8 40.7 6.9Q35.8 5.1 27.3 5.1H15.9L16.1 1.5H35.5Q44.8 1.5 50.4 4Q56.1 6.6 58.7 10.9Q61.3 15.2 61.3 20.5Q61.3 26 58.6 '
        '30.6Q55.9 35.2 50.3 37.9Q44.6 40.7 35.5 40.7H16.1L15.9 37H33.1Q37.9 37 41.7 35.2Q45.6 33.4 47.8 29.9Q50 26.3 50 21.1ZM23.3 '
        '1.5V68.2L31.8 70.4V72H3.5V70.4L12 68.2V5.3L3.5 3.1V1.5ZM52.3 5.4 44.6 3.1V1.5H73.2V3.1L64.2 5.3L88.4 61.1L86.4 61.3L106.7 '
        '5.5L97.6 3.1V1.5H118.1V3.1L110.5 5.6L85.3 72.9H82Z"/></svg>')
MENU = [("projects", "All projects", "Research and models"), ("tools", "Tools", "Calculators you can use"),
        ("process", "Process", "How every number is checked"), ("recruiter", "Recruiter view", "The 60 second version")]


def icon(name, base=""):
    return f'<svg class="ic" aria-hidden="true" focusable="false"><use href="{base}img/icons.svg#{name}"/></svg>'


def header(slug):
    base = "/" if slug == "404" else ""
    here = lambda s: ' aria-current="page"' if s == slug else ""
    group = ' class="in"' if slug in PROJECTS else ""
    research = ' aria-current="page"' if slug == "equity-research" else ' class="in"' if slug in RESEARCH else ""
    menu = "\n".join(f'          <a href="{base}{s}.html"{here(s)}><b>{t}</b><small>{d}</small></a>' for s, t, d in MENU)
    return f"""<header class="site-head">
  <div class="wrap">
    <a class="brand" href="{base or 'index.html'}" aria-label="Patrik Vilbergsson, home">{MARK}<b>Patrik Vilbergsson</b></a>
    <button class="menu-open" type="button" data-menu aria-expanded="false" aria-controls="site-nav">Menu</button>
    <nav class="nav" id="site-nav" aria-label="Main">
      <details class="nav-group">
        <summary{group}>Projects</summary>
        <div class="nav-panel">
{menu}
        </div>
      </details>
      <a href="{base}equity-research.html"{research}>Equity Research</a>
      <a href="{base}about.html"{here("about")}>About</a>
      <a href="{base}about.html#contact">Contact</a>
    </nav>
    <div class="head-cta">
      <button class="theme-toggle" type="button" data-theme-toggle aria-label="Switch to dark mode">{icon("theme", base)}</button>
      <a class="btn primary" href="{base}Patrik-Vilbergsson-CV.pdf">Download CV {icon("download", base)}</a>
    </div>
  </div>
</header>"""


LOGOS = {"nextera": ("NextEra Energy", "webp"), "dominion": ("Dominion Energy", "webp"), "duke": ("Duke Energy", "webp"), "eversource": ("Eversource", "webp"),
         "hubspot": ("HubSpot", "webp"), "whoop": ("WHOOP", "svg"), "exxonmobil": ("ExxonMobil", "webp"), "chevron": ("Chevron", "webp"),
         "conocophillips": ("ConocoPhillips", "webp"), "jpmorgan": ("JPMorgan Chase", "webp"), "bank-of-america": ("Bank of America", "webp"),
         "wells-fargo": ("Wells Fargo", "webp"), "citigroup": ("Citigroup", "webp"),
         "visa": ("Visa", "webp"), "mastercard": ("Mastercard", "webp")}
NOT_AFFILIATED = "Company names and logos belong to their owners, who have no link to this site and do not endorse it."


def logos(*names):
    """The logo of each company a project is about (sources in img/logos/SOURCES.md)."""
    return '<span class="co">' + "".join(
        f'<img src="img/logos/{n}.{LOGOS[n][1]}" alt="{LOGOS[n][0]} logo" width="128" height="128">' for n in names) + "</span>"


def footer(slug, note):
    base = "/" if slug == "404" else ""
    return f"""<footer class="site-foot forest">
  <div class="wrap foot-grid">
    <div class="foot-id">
      <b>Patrik Vilbergsson</b>
      <p>Master of Finance candidate, Hult International Business School, Boston. Open to analyst roles from 2027.</p>
    </div>
    <ul class="foot-links" aria-label="Pages">
      <li><a href="{base}projects.html">Projects</a></li>
      <li><a href="{base}equity-research.html">Equity research</a></li>
      <li><a href="{base}tools.html">Tools</a></li>
      <li><a href="{base}process.html">Process</a></li>
      <li><a href="{base}about.html">About</a></li>
      <li><a href="{base}recruiter.html">Recruiter view</a></li>
    </ul>
    <ul class="foot-links" aria-label="Contact">
      <li><a href="mailto:pattiviggo7@gmail.com">Email</a></li>
      <li><a href="https://www.linkedin.com/in/patrikvilbergsson/" rel="noopener" target="_blank">LinkedIn</a></li>
      <li><a href="{base}Patrik-Vilbergsson-CV.pdf">CV (PDF)</a></li>
    </ul>
    <p class="foot-note">{note}</p>
    <p class="foot-note foot-marks">{NOT_AFFILIATED}</p>
  </div>
</footer>"""


def apply(slug, html):
    html = re.sub(r'<header class="site-head">.*?</header>', lambda _: header(slug), html, count=1, flags=re.S)
    note = re.search(r'<p class="foot-note">(.*?)</p>', html, re.S).group(1)
    return re.sub(r'<footer class="site-foot.*?</footer>', lambda _: footer(slug, note), html, count=1, flags=re.S)


if __name__ == "__main__":
    stale = []
    for path in sorted(glob.glob(os.path.join(ROOT, "*.html"))):
        html = open(path, encoding="utf-8").read()
        new = apply(os.path.basename(path)[:-5], html)
        if new != html:
            stale.append(os.path.basename(path))
            if "--check" not in sys.argv:
                open(path, "w", encoding="utf-8").write(new)
    print(("Out of date: " if "--check" in sys.argv else "Updated: ") + (", ".join(stale) or "none"))
    sys.exit(bool(stale) and "--check" in sys.argv)
