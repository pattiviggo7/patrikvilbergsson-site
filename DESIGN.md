# patrikvilbergsson.com design system

Every page and tool on this site follows this file. If a new page needs something that is not here, add it here first, then build it.

The idea (second redesign, Dec 2026): Patrik's own site, not a finance template. White pages, one solid blue, one Nordic typeface, real charts at full size, and plain first person sentences. The previous version (cream paper, serif headings, gold accent, monospace labels, identical bordered cards) was replaced because each of those is a common sign of a generated page. The reader is a recruiter or hiring manager who spends under a minute here.

## Typeface

**Schibsted Grotesk** (400 to 700, one variable file) for everything: headings, text, labels and figures. It was drawn for a Nordic news group and has enough character to carry a page alone. A cut down copy, `PV Figures`, holds only its equal width digits so columns of numbers line up; `--font-data` uses it. Both are self hosted in `/fonts` (SIL Open Font License). No Google Fonts, no second family, no monospace labels.

## Colour tokens (in `style.css`)

The blue is the blue of the Icelandic flag, #02529C.

| Token | Light (default) | Blue covers (`.navy`) | Dark theme | Use |
|---|---|---|---|---|
| `--paper` | #FFFFFF | #02529C | #0B1520 | Page or section background |
| `--band` | #EDF3F8 | #02529C | #101D2B | Alternating bands |
| `--panel` | #E3EBF2 | #01447F | #1A2B3C | Inputs, chart tracks |
| `--rule` | #CBD6E0 | #4A86BE | #2B3E50 | Hairlines and borders |
| `--ink` | #0C1B2A | #FFFFFF | #F1F5F9 | Main text |
| `--ink-soft` | #465666 | #D3E4F3 | #A8B7C5 | Secondary text |
| `--accent` | #02529C | #FFFFFF | #7DBBF2 | Links, main buttons, the highlighted series in a chart |
| `--blue` | #667788 | #A9CBEA | #8494A3 | The comparison series in a chart (a grey slate, despite the name) |
| `--good`, `--bad` | green, red | lighter | lighter | Check passed or failed, favourable or not |

`--gold` is an old token name kept so older rules work; it equals the accent. There is no gold on the site. Any element with class `navy` becomes a blue cover: the top of each page, the contact block and the footer.

## Type scale

| Element | Size | Weight |
|---|---|---|
| Home h1 | clamp(2.6rem, 4.5vw, 3.5rem) | 700 |
| Page h1 | clamp(2.2rem, 4.4vw, 3.3rem) | 700 |
| Home h2 | clamp(1.9rem, 3.4vw, 2.6rem) | 700 |
| h2 | clamp(1.55rem, 2.6vw, 2rem) | 700 |
| h3 | 1.2rem to 1.55rem | 600 |
| Body | 1.0625rem, line height 1.6, max 66ch | 400 |

## Spacing and grid

* Content width 1200px (`.wrap`), side padding 24px (18px under 480px).
* Sections: 72px top and bottom (52px on phones), 88px on Home.
* Corners: 3px at most. Borders: 1px `--rule`, and only where they separate something.
* Breakpoints: 1080px (home cover stacks), 860px (two columns become one), 640px and 480px.

## Components

* **Home cover** (`.cover`): the introduction sits on a chart that crosses the whole cover, from the lower left to the top right corner. The lines are drawn by `projects/site/home_charts.py` from HubSpot's published figures and labelled at their ends.
* **Home work** (`.piece`): four projects at three sizes (one large, a pair, one full width strip), set straight on the page. The heading is the question, the sentence under it is the answer, the chart is the proof. Every chart position is checked by `projects/site/checks.py`.
* **Company lookup** (`.try-form`): a real input that opens the Explainer with the typed ticker, beside the four calculators and one finding from each.
* **Skills** (`.ledger`): a skill and the links that prove it. No ratings, bars or icons.
* **Contact** (`.contact-cta`): one sentence, the email address as large type, LinkedIn and the recruiter view.
* **Header and footer**: name on the left, six links, Contact and CV buttons, Search, Dark/Light. Footer on blue.
* **Work rows** (`.rows` / `.row`): thumbnail, question as the title, one line finding, tool and data type on the right. Used on Projects and Tools, separated by one hairline, no boxes.
* **Thumbnails**: real screenshots only, 16:10, WebP under 100 KB, `width` and `height` set, `loading="lazy"` below the fold, alt text that says what the chart shows.
* **Skills**: a skill name and the links that prove it. No ratings, no bars, no icons.
* **Variance report** (`.var-table`): budget, actual, variance and a reading cell coloured `--good` or `--bad`; lines that miss by more than the threshold get a small outlined `.flag` badge in `--bad`.
* **Project page**: the template in CLAUDE.md, with the live dashboard in a `section.band#dashboard` and a "Jump to the live dashboard" link in the opening.
* **Recruiter view** (`recruiter.html`): one laptop screen. Name, a 30 second pitch in the first person, three projects as ruled rows led by one accent figure, and an "at a glance" list with the CV button beside it. On a phone the CV button comes before the projects. Every figure must appear on the page it links to (checked).
* **Downloads** (`.downloads`): the files behind a project as plain `.btn` links with type and size in small text (`PDF memo 136 KB`), then the jump link. Only files that hold fictional or public data. At most three buttons; the main file is `.primary`.
* **Live check** (`.live`, Eversource only so far): an accent rule on the left, one sentence that restates the fair value range against the latest price, and a single range bar (bear to bull shaded in `--blue`, base as a tick, the price as a accent dot). The HTML holds the memo's own price, so without JavaScript or without a price it still reads correctly. The source and time are always shown.
* **Command palette**: Cmd+K or Ctrl+K, or the Search button in the header. A native `<dialog>` with one hairline border, no shadow and no blur; the selected result gets the panel tint and an accent left rule. Projects and tools are read from their pages, so it never needs updating by hand.
* **Tools**: inputs on the left or top, results with the key figure in accent, a method section and APA 7th references at the bottom.
* **Images**: `projects/site/images.js` and `images.py` redraw the thumbnails of our own charts, the sharing cards and the icons after a design change.

## Motion

The home line charts and the small charts (`.viz`) play once when they come into view, and data charts (`.chart`) draw in once. The motion explains the finding and never loops. The header tightens on scroll and a "Back to top" button appears after one screen. Nothing else moves: no fading sections, no tilting or lifting cards, no spotlight. Everything respects `prefers-reduced-motion`, and without JavaScript the finished charts show.

## Never do

* Cream backgrounds, gold or terracotta accents, purple, gradients, glass, glows or drop shadows on cards.
* A small label above every heading, letter spaced capitals, monospace labels, arrows after links, middle dots between facts on new pages.
* A grid of identical bordered cards. If things differ in importance, they differ in size.
* A row of three or four headline numbers with small labels as decoration. A figure belongs at the end of its line or beside its sentence.
* Slogan headlines ("Financial Analysis. Investment Research."). Say what Patrik does in a sentence he would say aloud.
* Stock photos, illustrations, emoji or icon sets. Real photographs of Patrik are welcome.
* Placeholder or mock screenshots on the live site.
* Words: leverage, unlock, passionate, seamless, cutting edge, actionable insights, data driven.
* Dashes as punctuation (see CLAUDE.md).
* A number on Home that does not also appear on the page it links to (checked by `projects/site/checks.py`).
