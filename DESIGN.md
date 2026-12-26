# patrikvilbergsson.com design system ("Private Office")

Every page and tool on this site follows this file. If a new page needs something that is not here, add it here first, then build it.

The idea (Dec 2026 redesign, Patrik's brief): the website of an emerging finance professional, in the register of a private investment office or an institutional research platform. Warm off-white paper, deep navy sections, a muted gold accent used sparingly, serif headings, numbers as the hero. The reader is a recruiter or hiring manager in IB, asset management or private markets, and they spend under a minute on the site.

## Typefaces

* **Source Serif 4** (400, 600) for h1, h2, h3, card titles and the brand.
* **IBM Plex Sans** (400, 500, 600) for all body text.
* **IBM Plex Mono** (400, 500) for figures, eyebrows, meta lines and table numbers.
* All self hosted in `/fonts` (SIL Open Font License). No Google Fonts, no other families.

## Colour tokens (in `style.css` `:root`)

Brand colours: deep navy #101B2B, warm off-white #F3F0E9, muted gold #C5A46D, slate blue #263B54, dark charcoal #222923.

| Token | Light (default) | Navy (`.navy` sections and dark theme) | Use |
|---|---|---|---|
| `--paper` | #F3F0E9 | #101B2B | Page or section background |
| `--band` | #ECE7DC | #142236 | Alternating bands |
| `--card` | #FAF8F3 | #16263B | Cards |
| `--panel` | #E5DFD2 | #1C2E46 | Inputs, chart tracks |
| `--rule` | #D8D0BF | #2A3D56 | Hairlines and borders |
| `--ink` | #101B2B | #F3F0E9 | Main text |
| `--ink-soft` | #4B5A6C | #A9B4C2 | Secondary text |
| `--gold` | #C5A46D | #C5A46D | Decorative only: rules, chart markers, fills, the primary button on navy |
| `--accent` | #7D5F2A | #C5A46D | Gold dark enough for text on the current surface (5.2:1 and 7.3:1) |
| `--blue` | #263B54 | #8FA9C6 | Second data series in charts (slate blue) |
| `--good`, `--bad` | green, red | lighter | Check passed or failed |

Light is the default. The Dark button in the header sets `data-theme="dark"` on `<html>` and stores the choice in `localStorage.theme`. Any element with class `navy` redefines the tokens, so components work inside navy sections without extra rules. Project and tool pages open on a navy cover (`section.hero.navy`). Gold stays small: Patrik found large gold areas looked AI made, so never use it for big fills, headlines or backgrounds.

## Type scale

| Element | Size | Weight |
|---|---|---|
| Home hero h1 | clamp(2.3rem, 4.3vw, 3.5rem), one phrase per line | 600 serif |
| Page h1 | clamp(2.2rem, 4.4vw, 3.3rem) | 600 serif |
| h2 | clamp(1.55rem, 2.6vw, 2rem) | 600 serif |
| h3 | 1.2rem | 600 serif |
| Body | 1.0625rem, line height 1.6, max 68ch | 400 sans |
| Eyebrow | 0.82rem Plex Mono, `--accent`, sentence case, a short gold rule before it | 400 |

## Spacing and grid

* Content width 1200px (`.wrap`), side padding 24px (18px under 480px).
* Sections: 72px top and bottom (52px on phones). Bands alternate `--paper` and `--band`; never two bands of the same colour in a row.
* Gaps come from 4, 8, 12, 16, 20, 24, 28, 32, 40, 48, 56.
* Corners: 6px on cards, 4px on buttons and inputs. Borders: 1px `--rule`.
* Breakpoints: 860px (two columns become one) and 480px (row thumbnails go full width).

## Components

* **Home (Dec 2026)**: navy hero (status pill, headline, supporting line, Explore, CV and LinkedIn buttons, four fact rows, and a research note card with the HubSpot index chart drawn from `projects/hubspot/data/kpi_10k.csv` plus three linked headline figures); four research cards (`.report`: meta line, serif title, insight, small chart `.viz`, tools, link); navy tools collection (`.app-grid`, Explainer as the lead card); skills ledger (`.ledger`: each skill with the links that prove it); About teaser with a Beyond Finance card; navy contact block. Every figure is checked against its project page by `projects/site/checks.py`.
* **Header**: serif name, five nav links, Contact and CV buttons, Search, Dark/Light. Skip link first.
* **Footer**: navy, name and status, Email, LinkedIn, CV and Recruiter view links, and the page's own data note.

* **Header**: name on the left, five nav links, Light/Dark button. The active page gets a 2px accent underline.
* **Intro (home only)**: large name, one plain sentence, an "at a glance" list whose counts are read from the Projects and Tools pages by `main.js`.
* **Featured story (home only)**: three projects of equal weight, each with a small chart drawn from its published data and led by one accent figure (`.viz`). On a laptop it is a scroll story: the text scrolls on the left while the chart on the right stays in place and switches to the piece being read. On a phone, without JavaScript, with reduced motion or with `?featured=cards` the three sit as even cards. Every chart position is checked against the project page in `projects/site/checks.py`.
* **Work rows** (`.rows` / `.row`): thumbnail, question as the title, one line finding, tool and data type on the right. Used on Home, Projects and Tools.
* **Thumbnails**: real screenshots only, 16:10, WebP under 100 KB, `width` and `height` set, `loading="lazy"` below the fold, alt text that says what the chart shows.
* **Skills**: a skill name and the links that prove it. No ratings, no bars, no icons.
* **Variance report** (`.var-table`): budget, actual, variance and a reading cell coloured `--good` or `--bad`; lines that miss by more than the threshold get a small outlined `.flag` badge in `--bad`.
* **Project page**: the template in CLAUDE.md, with the live dashboard in a `section.band#dashboard` and a "Jump to the live dashboard" link in the opening.
* **Recruiter view** (`recruiter.html`): one laptop screen. Name, a 30 second pitch in the first person, three projects as ruled rows led by one accent figure, and an "at a glance" list with the CV button beside it. On a phone the CV button comes before the projects. Every figure must appear on the page it links to (checked).
* **Downloads** (`.downloads`): the files behind a project as plain `.btn` links with type and size in small mono (`PDF memo 136 KB`), then the jump link. Only files that hold fictional or public data. At most three buttons; the main file is `.primary`.
* **Live check** (`.live`, Eversource only so far): a accent rule on the left, one sentence that restates the fair value range against the latest price, and a single range bar (bear to bull shaded in `--blue`, base as a tick, the price as a accent dot). The HTML holds the memo's own price, so without JavaScript or without a price it still reads correctly. The source and time are always shown.
* **Command palette**: Cmd+K or Ctrl+K, or the Search button in the header. A native `<dialog>` with one hairline border, no shadow and no blur; the selected result gets the panel tint and a accent left rule. Projects and tools are read from their pages, so it never needs updating by hand.
* **Chat** (`chat.js`, `chat.css`): a navy button with a gold hairline at the bottom right ("Ask" on phones); the Top button sits above it. The panel is one bordered card (full screen on phones): questions in a `--panel` block on the right, answers as plain text on the left with underlined source links below. No avatar, icon, bubble tail or typing dots; the waiting line says what is being read. Loaded only on the first click.
* **Tools**: inputs on the left or top, results with the key figure in accent, a method section and APA 7th references at the bottom.

## Motion

One load reveal on the home intro (`.reveal`, 0.5s rise). Hover changes colour or underline thickness only. Everything respects `prefers-reduced-motion`.

Interaction layer (added Dec 2026 at Patrik's request): the header is sticky and, once the page scrolls, tightens and gets a frosted background. A soft accent spotlight follows the mouse along thumbnail borders. Sections below the first screen fade in once. Work rows take a faint panel tint on hover. A small "Top" button appears after one screen. Smooth scrolling for in-page links. Mouse effects need a fine pointer; reveal, the scroll story and smooth scrolling switch off with reduced motion. Not used, on purpose: magnetic buttons, a custom cursor, dropdown menus.

The home featured charts (`.viz`) play once when they come into view, or each time their step becomes active in the scroll story: a dot moves from the plan or base case to what happened, a bar fills to its share. Data charts (`.chart`, inline SVG drawn by a project's own Python script from its published data) may animate once when they scroll into view: dots rise from the zero line, the key line draws in, labels fade in last. The motion explains the finding (where the dots land, how far the line falls); it never loops and never decorates. Without JavaScript the finished chart shows.

## Never do

* Gradients over large areas, glass or blur panels (the sticky header is the one exception), glows (the thumbnail spotlight is the one exception), heavy drop shadows (one soft shadow on card hover is allowed).
* Purple, or any accent beyond gold (slate blue is a chart series, not an accent).
* Letter spaced capitals.
* Rows of pill buttons or tags.
* A four box stats strip of vanity counts.
* Centring everything. Text aligns left; only figures in tables align right.
* Stock photos, illustrations, emoji or icon sets.
* Placeholder or mock screenshots on the live site.
* Words: leverage, unlock, passionate, seamless, cutting edge, "I turn data into decisions".
* Dashes as punctuation (see CLAUDE.md).
* A number on Home that does not also appear on the page it links to (checked by `projects/site/checks.py`).
* Hardcoded counts of projects or tools.
