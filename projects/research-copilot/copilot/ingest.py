"""Turn an uploaded document into passages that every later step can cite.

A passage is the smallest thing a citation points at: one paragraph of text, or one table.
Each passage keeps its document, section heading, page number and position, so a figure or a
quote found inside it can always be traced back to where it came from.

Supported inputs
* SEC filings and exhibits in HTML or inline XBRL (10-K, 10-Q, 8-K earnings releases)
* PDF (annual reports, investor presentations, transcripts), with page numbers and word boxes
* Plain text (earnings call transcripts), split by speaker turn
"""
from __future__ import annotations

import io
import re
import warnings
from dataclasses import dataclass, field

from bs4 import BeautifulSoup, NavigableString, Tag, XMLParsedAsHTMLWarning

from . import tables as T

warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

BLOCK_TAGS = {"div", "p", "li", "h1", "h2", "h3", "h4", "h5", "h6", "td", "center"}
ITEM_RE = re.compile(r"^(part\s+[iv]+\b.*|item\s+\d+[a-z]?\.?\s.*)$", re.I)


@dataclass
class Passage:
    order: int
    kind: str                 # "text" or "table"
    text: str
    section: str = ""
    page: int | None = None
    rows: list | None = None  # table grid, list of rows of cell strings
    unit: float = 1.0         # table scale (1e6 for "in millions")
    periods: list | None = None  # parsed table column periods
    bold: bool = False
    anchor: str | None = None    # element id in the source HTML, when there is one


@dataclass
class Document:
    name: str
    kind: str                 # 10-K, 10-Q, earnings_release, transcript, presentation, other
    title: str = ""
    filed: str = ""
    period_end: str = ""
    source_url: str = ""
    fmt: str = "html"         # html, pdf, txt
    passages: list = field(default_factory=list)
    ixbrl: list = field(default_factory=list)   # inline XBRL facts (see xbrl.py)
    raw: bytes | None = None  # kept for PDFs so the viewer can draw the page


def guess_kind(name: str, text: str) -> str:
    n = name.lower()
    head = text[:6000].lower()
    if "10-k" in n or "form 10-k" in head or "annual report pursuant" in head:
        return "10-K"
    if "10-q" in n or "form 10-q" in head or "quarterly report pursuant" in head:
        return "10-Q"
    if "transcript" in n or "operator:" in head or "conference call" in head and "question" in head:
        return "transcript"
    if "presentation" in n or "deck" in n or "slides" in n:
        return "presentation"
    if "ex99" in n.replace(".", "").replace("-", "") or "exhibit 99" in head or "financial results" in head:
        return "earnings_release"
    return "other"


# --------------------------------------------------------------------------- HTML

def _hidden(el: Tag) -> bool:
    st = (el.get("style") or "").replace(" ", "").lower()
    return "display:none" in st or el.name in ("ix:header", "script", "style", "head")


def _is_bold(el: Tag) -> bool:
    text = el.get_text("", strip=True)
    if not text:
        return False
    bold = "".join(s.get_text("", strip=True) for s in el.find_all(["span", "b", "strong"])
                   if re.search(r"font-weight:\s*(700|bold)", s.get("style") or "") or s.name in ("b", "strong"))
    return len(bold) >= 0.8 * len(text)


def _page_break(el: Tag) -> bool:
    st = (el.get("style") or "").replace(" ", "").lower()
    return "page-break-after:always" in st or "break-after:page" in st or "page-break-before:always" in st


def _has_block_child(el: Tag) -> bool:
    for c in el.children:
        if isinstance(c, Tag) and (c.name in BLOCK_TAGS or c.name == "table") and not _hidden(c):
            return True
    return False


def parse_html(data: bytes | str, name: str, **meta) -> Document:
    html = data.decode("utf-8", "replace") if isinstance(data, bytes) else data
    soup = BeautifulSoup(html, "lxml")
    body = soup.body or soup
    # footnote markers ("recurring gross profit¹ 33%") would otherwise merge into the text as "profit 1 33%"
    for el in body.find_all(["sup", "font", "span"]):
        if el.attrs is None or getattr(el, "decomposed", False):
            continue  # inside a marker removed a moment ago
        style = (el.get("style") or "").replace(" ", "").lower()
        if (el.name == "sup" or "top:-" in style or "vertical-align:super" in style) and \
                re.fullmatch(r"\(?[0-9*†‡]{1,2}\)?(,[0-9]{1,2})*", el.get_text(strip=True) or "") and \
                not el.find(lambda t: t.name and t.name.lower().startswith("ix:")):
            el.decompose()
    doc = Document(name=name, kind=meta.get("kind") or guess_kind(name, body.get_text(" ", strip=True)),
                   title=meta.get("title", name), filed=meta.get("filed", ""),
                   period_end=meta.get("period_end", ""), source_url=meta.get("source_url", ""), fmt="html")

    state = {"page": 1, "section": "", "order": 0, "recent_text": []}
    fact_cells = {}  # ix fact id -> (passage order, row, col)

    def add(p: Passage):
        doc.passages.append(p)
        state["order"] += 1

    def walk(el: Tag):
        for c in el.children:
            if not isinstance(c, Tag) or _hidden(c):
                continue
            if c.name == "hr" or (_page_break(c) and not c.get_text(strip=True)):
                state["page"] += 1
                continue
            if c.name == "table":
                grid, cell_facts = T.html_table_grid(c)
                if not grid:
                    continue
                flat = " | ".join(" ".join(r) for r in grid)
                if len(grid) == 1 and len(grid[0]) <= 2 and not T.has_number(flat):
                    # layout tables used as bullets or headings: treat as text
                    txt = " ".join(grid[0]).strip(" •")
                    if txt:
                        _add_text(txt, _is_bold(c), c)
                    continue
                ctx = " ".join(state["recent_text"][-3:])
                unit = T.detect_unit(flat + " " + ctx)
                periods = T.parse_periods(grid, ctx)
                p = Passage(order=state["order"], kind="table", text=flat, section=state["section"],
                            page=state["page"], rows=grid, unit=unit, periods=periods)
                for fid, (ri, ci) in cell_facts.items():
                    fact_cells[fid] = (p.order, ri, ci)
                add(p)
                if _page_break(c):
                    state["page"] += 1
                continue
            if c.name in BLOCK_TAGS and not _has_block_child(c):
                txt = re.sub(r"\s+", " ", c.get_text(" ", strip=True)).strip()
                if txt:
                    _add_text(txt, _is_bold(c), c)
                if _page_break(c):
                    state["page"] += 1
                continue
            walk(c)
            if _page_break(c):
                state["page"] += 1

    def _add_text(txt: str, bold: bool, el: Tag):
        if txt in ("•", "·", "●") or re.fullmatch(r"\d{1,3}", txt):
            return  # bullets and bare page numbers
        short = len(txt) < 140
        if short and ITEM_RE.match(txt):
            state["section"] = txt
        elif (short and bold and not txt.endswith(".") and len(txt) > 3 and txt[0].isalpha()
              and not re.search(r"months ended|years? ended|^in (millions|thousands)|unaudited", txt, re.I)):
            # a bold heading inside an Item becomes a subsection, e.g. "Outlook"
            item = state["section"].split(" > ")[0] if ITEM_RE.match(state["section"].split(" > ")[0]) else ""
            state["section"] = f"{item} > {txt}" if item else txt
        anchor = None
        ix = el.find(["ix:nonfraction", "ix:nonnumeric"])
        if ix is not None and ix.get("id"):
            anchor = ix.get("id")
        add(Passage(order=state["order"], kind="text", text=txt, section=state["section"],
                    page=state["page"], bold=bold, anchor=anchor))
        state["recent_text"].append(txt)
        state["recent_text"] = state["recent_text"][-4:]

    walk(body)

    from . import xbrl
    doc.ixbrl = xbrl.extract_facts(soup, fact_cells)
    return doc


# --------------------------------------------------------------------------- PDF

def parse_pdf(data: bytes, name: str, **meta) -> Document:
    import pdfplumber

    doc = Document(name=name, kind=meta.get("kind") or "other", title=meta.get("title", name),
                   filed=meta.get("filed", ""), period_end=meta.get("period_end", ""),
                   source_url=meta.get("source_url", ""), fmt="pdf", raw=data)
    order, section, recent = 0, "", []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        first_text = ""
        for pno, page in enumerate(pdf.pages, start=1):
            found_tables = []
            try:
                for tb in page.find_tables():
                    grid = [[(c or "").replace("\n", " ").strip() for c in row] for row in tb.extract()]
                    grid = T.clean_grid(grid)
                    data_rows = sum(1 for r in grid if len(r) > 1 and re.search(r"[A-Za-z]", r[0]) and T.has_number(" ".join(r[1:])))
                    if data_rows >= 3:
                        found_tables.append((tb.bbox, _pdf_table_head(page, tb.bbox) + grid))
            except Exception:  # malformed table geometry: fall back to text only
                found_tables = []

            def outside(obj):
                return not any(b and b[0] - 1 <= obj["x0"] and obj["x1"] <= b[2] + 1 and b[1] - 1 <= obj["top"] and obj["bottom"] <= b[3] + 1
                               for b, _ in found_tables)

            line_tables, used = _line_tables(page.filter(outside))
            found_tables += [(None, g) for g in line_tables]

            def keep(obj, used=used):
                return outside(obj) and not any(t - 1 <= obj["top"] <= b + 1 for t, b in used)

            text = page.filter(keep).extract_text(layout=False) or ""
            first_text += text if pno <= 2 else ""
            paras = _pdf_paragraphs(text)
            for para in paras:
                if len(para) < 140 and ITEM_RE.match(para):
                    section = para
                doc.passages.append(Passage(order=order, kind="text", text=para, section=section, page=pno))
                order += 1
                recent = (recent + [para])[-3:]
            for bbox, grid in found_tables:
                grid = T.clean_grid(grid)
                flat = " | ".join(" ".join(r) for r in grid)
                ctx = " ".join(recent)
                own = " ".join(" ".join(r) for r in grid[:4])
                unit = T.detect_unit(own)
                if unit == 1.0:
                    unit = T.detect_unit(flat + " " + ctx)
                doc.passages.append(Passage(order=order, kind="table", text=flat, section=section, page=pno, rows=grid,
                                            unit=unit, periods=T.parse_periods(grid, ctx)))
                order += 1
        if doc.kind == "other":
            doc.kind = guess_kind(name, first_text)
    return doc


NUMTOK = r"(?:\(?\$?\s?-?[\d,]+(?:\.\d+)?\)?\s?%?|—|–)"
NUMLINE = re.compile(r"^(?P<label>.*?[A-Za-z][^$]*?)\s+(?P<nums>(?:\$?\s?" + NUMTOK + r"\s*)+)$")
HEADLINE = re.compile(r"months ended|year(s)? ended|quarter ended|\bQ[1-4]\b|^(\s*(19|20)\d\d\s*){2,}$", re.I)


def _years_tail(t):
    """'(in millions) 2026 2025 2026 2025' -> ['(in millions)', '2026', '2025', '2026', '2025']."""
    m = re.fullmatch(r"(.*?\D)\s*((?:(?:19|20)\d\d\s*)(?:(?:19|20)\d\d\s*|%\s*Growth\s*)+)", t, re.I)
    if not m or re.search(r"months|years? ended|quarter", m.group(1), re.I):
        return None
    return [m.group(1).strip()] + re.findall(r"\b(?:19|20)\d\d\b", m.group(2))


def _pdf_table_head(page, bbox):
    """Ruled PDF tables usually leave their column headers ("Three Months Ended ...", "2026 2025") and the
    unit line just above the ruled area: pull those lines back in as header rows."""
    try:
        lines = page.extract_text_lines(layout=False)
    except Exception:
        return []
    above = [l for l in lines if l["bottom"] <= bbox[1] + 2 and l["top"] >= bbox[1] - 80]
    head = []
    for l in above:
        t = re.sub(r"\s+", " ", l["text"]).strip()
        years = re.findall(r"\b(?:19|20)\d\d\b", t)
        if re.fullmatch(r"(\s*(19|20)\d\d\s*)+", t):
            head.append(years)
        elif _years_tail(t):
            head.append(_years_tail(t))
        elif HEADLINE.search(t) or re.search(r"in (millions|thousands|billions)", t, re.I):
            head.append([t])
        elif len(re.findall(r"[A-Za-z]{3,9}\.?\s+\d{1,2},\s*(?:19|20)\d\d", t)) >= 2:
            head.append([t])  # balance sheet columns: "September 30, 2026 December 31, 2025"
    return head


def _line_tables(page):
    """Statement tables in PDFs rarely have ruling lines: rebuild them from text lines that end in
    numbers ("Total revenue 1,981 1,633 5,519 4,520"), with the header lines just above."""
    try:
        lines = page.extract_text_lines(layout=False)
    except Exception:
        return [], []
    tables, used, cur, cur_span = [], [], [], None
    def close():
        nonlocal cur, cur_span
        data = [r for r in cur if r[0] == "row"]
        if len(data) >= 3:
            grid = [r[1] for r in cur]
            tables.append(grid)
            used.append(cur_span)
        cur, cur_span = [], None
    recent = []
    for i, ln in enumerate(lines):
        t = re.sub(r"\s+", " ", ln["text"]).strip()
        m = NUMLINE.match(t)
        years = re.findall(r"\b(?:19|20)\d\d\b", t)
        if not cur:
            unit_line = next((x for x in reversed(recent) if re.search(r"in (millions|thousands|billions)", x, re.I)), None)
            if unit_line and (m or HEADLINE.search(t)):
                cur.append(("head", [unit_line]))
        recent = (recent + [t])[-4:]
        if HEADLINE.search(t) and (not m or re.search(r"(months|years?|quarters?) ended", t, re.I)
                                   or len(years) >= 2 and len(years) * 5 >= len(t.replace(" ", ""))):
            if cur and any(r[0] == "row" for r in cur):
                close()
            cells = years if re.fullmatch(r"(\s*(19|20)\d\d\s*)+", t) else (_years_tail(t) or [t])
            cur.append(("head", cells))
        elif m and not re.search(r"\b(page|form 10|exhibit)\b", t, re.I):
            toks = re.findall(NUMTOK, m.group("nums").replace("$", " "))
            toks = [x.strip() for x in toks if x.strip()]
            cur.append(("row", [m.group("label").strip(" .:"), *toks]))
        elif cur and len(t) < 70 and not t.endswith("."):
            cur.append(("label", [t]))  # sub-heading inside a statement, e.g. "Operating expenses:"
        else:
            if cur:
                close()
            continue
        top, bottom = ln["top"], ln["bottom"]
        cur_span = (min(cur_span[0], top), max(cur_span[1], bottom)) if cur_span else (top, bottom)
    if cur:
        close()
    return tables, used


def _pdf_paragraphs(text: str) -> list[str]:
    lines = [l.strip() for l in text.split("\n")]
    paras, cur = [], []
    for l in lines:
        if not l:
            if cur:
                paras.append(" ".join(cur)); cur = []
            continue
        cur.append(l)
        # PDF text rarely has blank lines; end a paragraph at a full stop followed by a short line
        if l.endswith((".", ":", "?")) and len(l) < 70:
            paras.append(" ".join(cur)); cur = []
    if cur:
        paras.append(" ".join(cur))
    out = []
    for p in paras:
        p = re.sub(r"\s+", " ", p).strip()
        if len(p) > 1200:  # split long runs into sentence groups so citations stay precise
            sents = re.split(r"(?<=[.!?])\s+(?=[A-Z“\"])", p)
            buf = ""
            for s in sents:
                if len(buf) + len(s) > 600 and buf:
                    out.append(buf.strip()); buf = ""
                buf += s + " "
            if buf.strip():
                out.append(buf.strip())
        elif p:
            out.append(p)
    return out


# --------------------------------------------------------------------------- text

SPEAKER_RE = re.compile(r"^([A-Z][A-Za-z.\-' ]{2,60}?)(?:\s*[-–—,]\s*([A-Za-z&,.\- ]{2,80}))?\s*:\s*(.*)$")


def parse_text(data: bytes | str, name: str, **meta) -> Document:
    text = data.decode("utf-8", "replace") if isinstance(data, bytes) else data
    doc = Document(name=name, kind=meta.get("kind") or guess_kind(name, text), title=meta.get("title", name),
                   filed=meta.get("filed", ""), period_end=meta.get("period_end", ""),
                   source_url=meta.get("source_url", ""), fmt="txt")
    speaker, order, section = "", 0, ""
    for block in re.split(r"\n\s*\n", text):
        block = re.sub(r"\s+", " ", block).strip()
        if not block:
            continue
        m = SPEAKER_RE.match(block)
        if m and len(m.group(1).split()) <= 6:
            speaker = m.group(1).strip()
            block = m.group(3).strip() or block
        low = block.lower()
        if "question-and-answer" in low or "question and answer" in low:
            section = "Q&A"
        elif "prepared remarks" in low:
            section = "Prepared remarks"
        label = f"{section} > {speaker}" if speaker and section else (speaker or section)
        doc.passages.append(Passage(order=order, kind="text", text=block, section=label, page=None))
        order += 1
    return doc


def load(data: bytes, name: str, **meta) -> Document:
    n = name.lower()
    if n.endswith(".pdf") or data[:4] == b"%PDF":
        return parse_pdf(data, name, **meta)
    if n.endswith((".htm", ".html", ".xhtml")) or b"<html" in data[:2000].lower():
        return parse_html(data, name, **meta)
    return parse_text(data, name, **meta)
