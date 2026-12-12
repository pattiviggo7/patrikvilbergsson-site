# patrikvilbergsson.com design system ("Ledger")

Every page and tool on this site follows this file. If a new page needs something that is not here, add it here first, then build it.

The idea: a serious financial publication's data pages. A strict grid, confident type, numbers as the hero, almost no decoration. The reader is a recruiter or hiring manager in PE, IB, asset management or corporate finance, and they spend under a minute on the site.

## Typefaces

* **IBM Plex Sans** (400, 500, 600) for all text. Chosen because it was drawn for IBM's corporate and technical documents: it reads as institutional rather than trendy, has real tabular figures and is not one of the faces AI tools reach for by default.
* **IBM Plex Mono** (400, 500) for figures, eyebrows, table numbers and code. It is the same family, so the two never fight.
* Both are self hosted in `/fonts` (SIL Open Font License). No Google Fonts, no other families.

## Colour tokens (in `style.css` `:root`)

| Token | Dark (default) | Light | Use |
|---|---|---|---|
| `--paper` | #0b0f14 | #fbfaf7 | Page background |
| `--band` | #10161d | #f2f0ea | Alternating section bands |
| `--panel` | #151d26 | #ebe8e1 | Thumbnail and input backgrounds |
| `--rule` | #222d39 | #d9d4ca | Hairlines and borders |
| `--ink` | #e6ebf0 | #15191e | Main text |
| `--ink-soft` | #95a2b0 | #56606c | Secondary text |
| `--accent` | #5fa3ff | #1d5fc2 | **The one accent** (blue since Dec 2026; Patrik found the gold looked AI-made): the key number, the active nav item, link underlines |
| `--blue` | #5fc4b8 | #1f7a70 | Second data series inside charts only (teal, despite the name, so it stays distinct from the blue accent) |
| `--good`, `--bad` | green, red | darker | Check passed or failed, gain or loss |

Dark is the default. The Light button in the header sets `data-theme="light"` on `<html>` and stores the choice in `localStorage.theme`.

## Type scale

Body is 1.0625rem (17px). Headlines are at least three times body on a laptop.

| Element | Size | Weight |
|---|---|---|
| Home name (`.intro h1`) | clamp(2.75rem, 7vw, 4.5rem) | 600 |
| Page h1 | clamp(2.25rem, 4.6vw, 3.25rem) | 600 |
| h2 | clamp(1.3rem, 2.2vw, 1.5rem) | 600 |
| h3 | 1.15rem | 600 |
| Lede | 1.15rem, `--ink-soft` | 400 |
| Body | 1.0625rem, line height 1.6, max 68ch | 400 |
| Eyebrow and small labels | 0.85rem Plex Mono, `--accent`, sentence case | 400 |
| Big figures (`.bignums b`) | 2.4rem Plex Mono, `--accent` | 500 |

## Spacing and grid

* Content width 1160px (`.wrap`), side padding 20px minimum.
* Sections: 56px top and bottom. Bands alternate `--paper` and `--band`; never two bands of the same colour in a row.
* Gaps come from 4, 8, 12, 16, 20, 24, 28, 32, 40, 48, 56.
* Corners: 4px everywhere. Borders: 1px `--rule`.
* Breakpoints: 860px (two columns become one) and 480px (row thumbnails go full width).

## Components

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
* **Tools**: inputs on the left or top, results with the key figure in accent, a method section and APA 7th references at the bottom.

## Motion

One load reveal on the home intro (`.reveal`, 0.5s rise). Hover changes colour or underline thickness only. Everything respects `prefers-reduced-motion`.

Interaction layer (added Dec 2026 at Patrik's request): the header is sticky and, once the page scrolls, tightens and gets a frosted background. A soft accent spotlight follows the mouse along thumbnail borders. Sections below the first screen fade in once. Work rows take a faint panel tint on hover. A small "Top" button appears after one screen. Smooth scrolling for in-page links. Mouse effects need a fine pointer; reveal, the scroll story and smooth scrolling switch off with reduced motion. Not used, on purpose: magnetic buttons, a custom cursor, dropdown menus.

The home featured charts (`.viz`) play once when they come into view, or each time their step becomes active in the scroll story: a dot moves from the plan or base case to what happened, a bar fills to its share. Data charts (`.chart`, inline SVG drawn by a project's own Python script from its published data) may animate once when they scroll into view: dots rise from the zero line, the key line draws in, labels fade in last. The motion explains the finding (where the dots land, how far the line falls); it never loops and never decorates. Without JavaScript the finished chart shows.

## Never do

* Gradients over large areas, glass or blur panels (the sticky header is the one exception), glows (the thumbnail spotlight is the one exception), drop shadows.
* Purple, or any second accent colour.
* Small uppercase labels above headings, or letter spaced capitals.
* Rows of pill buttons or tags.
* Three identical cards in a row, or a four box stats strip.
* Centring everything. Text aligns left; only figures in tables align right.
* Stock photos, illustrations, emoji or icon sets.
* Placeholder or mock screenshots on the live site.
* Words: leverage, unlock, passionate, seamless, cutting edge, "I turn data into decisions".
* Dashes as punctuation (see CLAUDE.md).
* A number on Home that does not also appear on the page it links to (checked by `projects/site/checks.py`).
* Hardcoded counts of projects or tools.
