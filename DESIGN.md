# patrikvilbergsson.com design system ("Ivory and forest")

Every page and tool on this site follows this file. If a new page needs something that is not here, add it here first, then build it.

The idea (Dec 26 2026, a home page design Patrik chose himself): an investment research house in print. Warm ivory paper, deep forest green, a large editorial serif, architectural photography, thin rules, and very little gold. Project pages read like research publications: headline, standfirst, key figures between rules, then findings beside their charts.

## Typefaces

* **Newsreader** (display cut, roman and italic) for h1, h2, h3, card titles, standfirsts and key figures. Italic is used once, for the last line of the home headline.
* **Hanken Grotesk** for body text, labels, tables and charts. Its digits all have equal width, so figures line up without a separate font.
* Self hosted in `/fonts` (SIL Open Font License, licence files beside them). No Google Fonts requests, no other families on site pages. The IBM Plex and Source Serif files that remain are used only by the PDF reports and memos.

## Colour tokens (in `style.css` `:root`)

| Token | Light value | Use |
|---|---|---|
| `--paper` | #F9F5EC | Page background |
| `--band` | #F4EEE2 | Alternating bands |
| `--card` | #F3EDE2 | Cards |
| `--panel` | #E9E2D3 | Inputs, chart tracks, tiles |
| `--rule` | #D8D0BF | Hairlines and borders |
| `--ink` | #111714 | Main text |
| `--forest` | #12291F | Primary button, contact band, footer |
| `--accent` | #1B4030 | Labels, links, key figures |
| `--mark` | #1F4D39 | First data series in charts |
| `--blue` | #8A661F | Second data series (ochre; the name is historical) |
| `--gold` | #D3A756 | Button and thin rule in the contact band only. In dark mode buttons are ivory and labels sage |

Class `forest` and `data-theme="dark"` redefine the same tokens, so components work on green without extra rules. Light is the default; the choice is stored in `localStorage.theme`. Never name a chart colour in a caption, because it changes with the theme: say solid, dashed, left bar.

## Layout

* `--wide` 1420px for the home page and header, `.wrap` 1200px for reading pages. Side padding 24px, 18px on phones.
* Corners 3px. Borders 1px. No shadows except on the open menu, search and chat panels.
* Section headings carry a thin rule to their right.
* Check every page at 375px and 1280px wide, light and dark.

## Shared parts and generated files

* **Header and footer** come from `projects/site/shell.py`. Edit them there and run it; `--check` fails if a page is out of date.
* **Pictures**: `projects/site/images.js` and `images.py` retake the thumbnails, social cards and icons from the real pages. Chart thumbnails show the marks without their labels, cropped and drawn heavier, because labels are unreadable at that size (`images.js`). The HubSpot one is cropped by hand from the Tableau dashboard. Rerun them after a visible change.
* **Photographs** live in `img/photos/`. Each needs a licence that allows use (CC0 so far) and a line in `img/photos/SOURCES.md`, which `checks.py` enforces. A photo sets the subject (a grid for a utility), it never stands in for a result. Never show a photo as if it were the company's own site.
* **Company logos** (`.co`, from `logos()` in `shell.py`): on the card and opening of every project about one or two companies, never on projects without one. Unaltered marks, same box size, listed in `img/logos/SOURCES.md`. Dark mode puts them on an ivory tile. The footer says the owners have no link to the site.
* **Icons**: `img/icons.svg` only (Simple Icons CC0, Phosphor MIT), for the skills row and buttons.

## Components

* **Home**: photo hero, three featured pieces as horizontal cards (NextEra, Duke and the Financial Statement Explainer), four more pieces of research, the other tools, one row of technical skills with the evidence folded below, About, and the forest contact band with a landscape photo.
* **Contact band** (`.contact-cta`): shared by Home and About.
* **Projects page** (`.work`): one section per theme (equity research, company deep dives, portfolio and research tools). The theme stays in view on the left; its projects are ruled rows on the right with picture, question, a finding of at most two sentences, and one line that names the tools and the data. The whole row is the link.
* **Tool cards** (`.rows.collection`): picture, what the tool answers, what it found, the button, then the method folded under "How it works".
* **Labels** (`.eyebrow`): sentence case in soft ink, and only when they add something the heading does not say. Small capitals are kept for the home hero.
* **Covers without a photo**: headline left, key figures as a ledger on the right (laptop); one column on tablets and phones.
* **Result figures** (`.ci-kpis`): serif numbers between rules, never boxes, in every tool and explorer.
* **Thumbnails**: real screenshots only, 16:10, WebP under 100 KB, `width` and `height` set, `loading="lazy"` below the fold, alt text that says what the chart shows.
* **Coverage board** (`.pl`, Equity Research hub, Dec 2026): each company's bear to bull bar on one scale centred on its share price, with the price as a `--blue` dot, the base case as a tick and the dollar values at its ends, grouped by sector (photo, finding and link on the left). The axis stays in view while scrolling. A second view orders all companies by the gap to the share price. The opening swaps the usual cover photo for a forest panel that explains the chart with one real company. Bars open outwards from the price once on load; this is the page's only motion apart from the rows moving when the view changes. Bars are never coloured good or bad, because the research gives no ratings. An unbroken vertical line through all rows was tried first; Patrik was not sure about it, and it outweighed the research.
* **Optimised weights in use** (`.pa-applied`, Portfolio Analyzer): a notice with an accent left rule above the holdings and the button that undoes it. Each bar keeps a tick at the original weight, key figures compare with the original mix, and the chart adds it as a dashed line.
* **Return board** (`.bk-dash`): one row per bank on a shared scale, the slider itself is the dot, with markers for the ten year average, the target and what the price needs.
* **Oil price explorer** (`.oil-dash`): one main slider, a headline sentence that changes with it, one card per company and a chart that can be dragged.
* **Variance report** (`.var-table`): budget, actual, variance and a reading cell coloured `--good` or `--bad`; lines that miss by more than the threshold get a small outlined `.flag` badge in `--bad`.
* **Project page**: the template in CLAUDE.md, with the live dashboard in a `section.band#dashboard` and a "Jump to the live dashboard" link in the opening.
* **Recruiter view** (`recruiter.html`): one laptop screen. Name, a 30 second pitch in the first person, three projects as ruled rows led by one accent figure, and an "at a glance" list with the CV button beside it. On a phone the CV button comes before the projects. Every figure must appear on the page it links to (checked).
* **Downloads** (`.downloads`): the files behind a project as plain `.btn` links with type and size in small type (`PDF memo 136 KB`), then the jump link. Only files that hold fictional or public data. At most three buttons; the main file is `.primary`.
* **Live check** (`.live`, Eversource only so far): an accent rule on the left, one sentence that restates the fair value range against the latest price, and a single range bar (bear to bull shaded in `--blue`, base as a tick, the price as an accent dot). The HTML holds the memo's own price, so without JavaScript or without a price it still reads correctly. The source and time are always shown.
* **Command palette**: Cmd+K or Ctrl+K, or the Search button in the header. A native `<dialog>` with one hairline border, no shadow and no blur; the selected result gets the panel tint and an accent left rule. Projects and tools are read from their pages, so it never needs updating by hand.
* **Chat** (`chat.js`, `chat.css`): a forest button at the bottom right ("Ask" on phones); the Top button sits above it. Both step aside while the page scrolls down and return on the way up (`.reading`). The panel is one bordered card (full screen on phones): questions in a `--panel` block on the right, answers as plain text on the left with underlined source links below. No avatar, icon, bubble tail or typing dots; the waiting line says what is being read. Loaded only on the first click.
* **Tools**: inputs on the left or top, results with the key figure in accent, a method section and APA 7th references at the bottom.

## Motion

One load reveal on the home intro (`.reveal`, 0.5s rise). Hover changes colour or underline thickness only. Everything respects `prefers-reduced-motion`.

Interaction layer (added Dec 2026 at Patrik's request): the header is sticky and, once the page scrolls, tightens and gets a frosted background. A soft accent spotlight follows the mouse along thumbnail borders. Sections below the first screen fade in once. Work rows take a faint panel tint on hover. A small "Top" button appears after one screen. Smooth scrolling for in-page links. Mouse effects need a fine pointer; reveal and smooth scrolling switch off with reduced motion. Not used, on purpose: magnetic buttons and a custom cursor.


## Never do

* Gradients as decoration, glass panels, glows, drop shadows on cards, purple.
* Gold as a text colour on ivory, or on more than one element in view.
* Skill bars, ratings, boxes of vanity counts.
* Illustrations, emoji, generated images, or placeholder and mock screenshots.
* Text that repeats what a picture or figure beside it already says.
* Words: leverage, unlock, passionate, seamless, cutting edge, "I turn data into decisions".
* Dashes as punctuation (see CLAUDE.md).
* A number on Home that does not also appear on the page it links to (checked by `projects/site/checks.py`).
* Hardcoded counts of projects or tools.
