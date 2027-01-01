"""What changed since the last filing: the newest filing of each kind against the one before it.

An analyst reading a new 10-Q or earnings release first asks what is different from last time. Most of
a filing repeats, with the dates and numbers rolled forward, so this module:

* pairs the newest earnings release with the previous release, and the newest 10-Q or 10-K with the
  previous report of the same form (a 10-K is compared with the previous 10-K, a year earlier);
* splits the narrative text into sentences and compares them after masking numbers, dates and period
  words ("six months ended June 30" and "nine months ended September 30" read the same), so a
  sentence counts as changed only when its words change;
* sorts every sentence of the new filing into unchanged, numbers or dates only, reworded, or new,
  and lists the sentences of the old filing that are gone;
* puts first the new and removed sentences that touch topics an analyst reads before anything else
  (litigation and regulators, management changes, guidance, one off items, restructuring, capital
  return, acquisitions, segments, accounting), each with the topic that put it there.

Rules only: no model, nothing stored. Every sentence keeps its passage id, so the page links it to the
filing it came from.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from difflib import SequenceMatcher

import pandas as pd

from .risks import BOILER, split_sentences

SKIP_SECTION = re.compile(
    r"forward-looking|exhibit|signature|controls and procedures|commission file|unregistered sales|mine safety|"
    r"defaults upon|other information|table of contents|about (the company|toast)|conference call|webcast|"
    r"use of non-gaap|non-gaap financial measures|key business metrics and non-gaap",
    re.I)
SKIP_SENTENCE = re.compile(
    r"conference call|webcast|investor relations|www\.|https?://|@|media contact|investor contact|"
    r"will be filed following|eastern time|\(et\)|pacific time|subsequent (sec|reports)|we caution|undue reliance|growth rates refer to|"
    r"^(\(?in (millions|thousands)|see the (reconciliation|table))",
    re.I)

MONTHS = r"(january|february|march|april|may|june|july|august|september|october|november|december)"
PERIOD = re.compile(
    rf"\b{MONTHS}( \d{{1,2}})?,? ?(\d{{4}})?|\b(three|six|nine|twelve) months\b|\b(first|second|third|fourth) (fiscal )?quarter\b|"
    r"\bq[1-4]( fy)?('?\d{2,4})?\b|\bfy ?'?\d{2,4}\b|\b(first|second) half\b|\bh[12]\b|\b(19|20)\d{2}\b|"
    r"\byear[- ]to[- ]date\b|\bfiscal (year )?\d{4}\b",
    re.I)
NUMBER = re.compile(r"\(?\$?\s?\d[\d,.]*\s?%?\)?(\s?(million|billion|thousand|basis points|bps|x))?", re.I)
WORD = re.compile(r"[a-z]{3,}")

# Topics an analyst reads first, in order. The first topic a sentence matches is the one shown.
ROLE = (r"(chief [a-z ]{0,20}officer|\bceo\b|\bcfo\b|\bcoo\b|co-ceo|president|general counsel|chair(man|woman)?\b|"
        r"board of directors|director)")
CHANGE = (r"(step(s|ped)? (away|down)|resign|retir(e|es|ed|ing|ement)\b|succeed|successor|appoint|promot(ed|ion)|depart(s|ed|ure)|"
          r"next (chief|ceo|cfo)|interim|will serve as|join(s|ed)? [a-z ]{0,20} as|named [a-z ]{0,30}(officer|president|ceo|cfo))")
# Topics an analyst reads first, in order. The first topic a sentence matches is the one shown.
TOPICS = [
    ("Litigation or regulator", r"\b(ftc|federal trade commission|department of justice|doj|attorneys? general|class action|lawsuit|"
                                r"filed (a |an )?(new )?(putative )?(antitrust )?(complaint|lawsuit|suit|class action)|subpoena|"
                                r"civil investigative demand|(are|is|began|opened an?) investigat|injunction|consent (order|decree)|"
                                r"wells notice|civil penalt)"),
    ("Management change", rf"({ROLE}.{{0,120}}{CHANGE}|{CHANGE}.{{0,120}}{ROLE})"),
    ("Guidance", r"\b(outlook|guidance|reaffirm)"),
    ("One off item", r"\b(one-time|one time|non-recurring|nonrecurring|tariff refund|unusual item|discrete item)"),
    ("Restructuring", r"\b(restructuring|severance|layoff|reduction in force|workforce reduction|exit costs?)"),
    ("Impairment or write down", r"\b(impairment (charge|loss)|goodwill impairment|impaired|wr(ote|itten) (down|off)|write-?downs? of)"),
    ("Capital return or debt", r"\b(repurchase|buyback|dividend|credit facility|notes due|convertible|borrow)"),
    ("Acquisition or divestiture", r"\b(agreement to acquire|(completed|closed|announced) (the |its |our )?acquisition|to be acquired|"
                                   r"merger agreement|definitive agreement|divest|acquired [A-Z]|agreed to (buy|sell|acquire))"),
    ("Segments or reporting", r"\b(reportable segments?|segment reporting|reclassif|change in presentation|restate|revis(ed|ion) (of|to) prior)"),
    ("Accounting or controls", r"\b(material weakness|going concern|change in accounting|adopt(ed|ion) of (asu|the new))"),
    ("Tax", r"\b(income tax|tax rate|valuation allowance|deferred tax)"),
    ("Customers or pricing", r"\b(price increase|pricing|churn|customer concentration|largest customer)"),
    ("New product or market", r"\b(launch(ed)?|introduc(ed|tion)|expan(ded|sion) into|new (product|market|solution|offering))"),
]
TOPIC_RX = [(t, re.compile(rx, re.I if t not in ('Acquisition or divestiture',) else 0)) for t, rx in TOPICS]
RISK_SECTION = re.compile(r'item1a\b|riskfactors', re.I)
FIRST = {"Litigation or regulator", "Management change", "Guidance", "One off item", "Restructuring",
         "Impairment or write down", "Acquisition or divestiture", "Segments or reporting", "Accounting or controls"}

SHOW = 60  # sentences listed per group; the counts always cover all of them
KIND_NAME = {"earnings_release": "earnings release", "10-Q": "quarterly report (10-Q)", "10-K": "annual report (10-K)"}


def key(s: str) -> str:
    """A sentence with its numbers, dates and period words masked, lower case."""
    s = s.lower().replace("’", "'").replace("“", '"').replace("”", '"')
    s = PERIOD.sub(" # ", s)
    s = NUMBER.sub(" # ", s)
    s = re.sub(r"[^a-z#' ]+", " ", s)
    s = re.sub(r"(# ?)+", "# ", s)
    return re.sub(r"\s+", " ", s).strip()


def topic(s: str) -> str | None:
    for t, rx in TOPIC_RX:
        if rx.search(s):
            return t
    return None


def sentences(passages: pd.DataFrame) -> list[dict]:
    """Narrative sentences of one filing, in order, with their passage id and section."""
    out, seen = [], set()
    for p in passages.itertuples():
        if p.kind != "text" or not isinstance(p.text, str):
            continue
        sec = p.section if isinstance(p.section, str) else ""
        if SKIP_SECTION.search(sec):
            continue
        text = re.sub(r"(?<=[a-z]\.)(?=[A-Z][a-z])", " ", p.text)  # "presentation.These" -> two sentences
        for s in split_sentences(text):
            s = re.sub(r"\s+", " ", s).strip(" •·◦▪")
            if len(s.split()) < 7 or len(s) > 900 or BOILER.search(s) or SKIP_SENTENCE.search(s):
                continue
            k = key(s)
            if len(WORD.findall(k)) < 5 or k in seen:
                continue
            seen.add(k)
            out.append({"pid": int(p.id), "sec": sec.split(" > ")[0], "s": s, "k": k})
    return out


def _best_matches(new: list[dict], old: list[dict], free: set[int]):
    """For each new sentence, the closest old sentence still free (by word overlap, then difflib)."""
    index = defaultdict(set)
    words_old = []
    for i, o in enumerate(old):
        w = set(WORD.findall(o["k"]))
        words_old.append(w)
        for x in w:
            index[x].add(i)
    df = Counter({x: len(ix) for x, ix in index.items()})
    out = {}
    for j, n in enumerate(new):
        w = set(WORD.findall(n["k"]))
        score = Counter()
        for x in w:
            if df[x] > 60:
                continue  # a word in most sentences says nothing about which one matches
            for i in index.get(x, ()):
                if i in free:
                    score[i] += 1
        best, bi = 0.0, None
        nw = n["k"].split()
        for i, _ in score.most_common(6):
            sm = SequenceMatcher(None, nw, old[i]["k"].split(), autojunk=False)
            if sm.real_quick_ratio() <= best or sm.quick_ratio() <= best:
                continue
            r = sm.ratio()
            if r > best:
                best, bi = r, i
        out[j] = (best, bi)
    return out


def word_diff(a: str, b: str) -> list[list[str]]:
    """Word level redline between two sentences: [["=", text], ["-", removed], ["+", added], ...]."""
    ta, tb = re.findall(r"\S+\s*", a), re.findall(r"\S+\s*", b)
    out = []
    for op, i1, i2, j1, j2 in SequenceMatcher(None, ta, tb, autojunk=False).get_opcodes():
        if op == "equal":
            out.append(["=", "".join(ta[i1:i2])])
        else:
            if i2 > i1:
                out.append(["-", "".join(ta[i1:i2])])
            if j2 > j1:
                out.append(["+", "".join(tb[j1:j2])])
    return out


def compare_docs(old_pas: pd.DataFrame, new_pas: pd.DataFrame) -> dict:
    old, new = sentences(old_pas), sentences(new_pas)
    by_key = {o["k"]: i for i, o in enumerate(old)}
    free = set(range(len(old)))
    status = [None] * len(new)
    pair = [None] * len(new)
    for j, n in enumerate(new):
        i = by_key.get(n["k"])
        if i is not None and i in free:
            free.discard(i)
            pair[j] = i
            status[j] = "same" if old[i]["s"] == n["s"] else "numbers"
    # a new sentence that is one half of an old run-on sentence (or the reverse) is not new
    old_keys = " | ".join(o["k"] for o in old)
    for j, n in enumerate(new):
        if status[j] is None and len(n["k"]) > 40 and n["k"] in old_keys:
            status[j] = "numbers"
    rest = [j for j in range(len(new)) if status[j] is None]
    if rest:
        m = _best_matches([new[j] for j in rest], old, free)
        for jj, j in enumerate(rest):
            r, i = m[jj]
            if i is not None and r >= 0.72 and i in free:
                free.discard(i)
                pair[j] = i
                status[j] = "numbers" if r >= 0.97 else "reworded"
            else:
                status[j] = "new"
    new_keys = " | ".join(n["k"] for n in new)
    removed = [old[i] for i in sorted(free) if not (len(old[i]["k"]) > 40 and old[i]["k"] in new_keys)]

    def item(x, kind, prev=None):
        t = topic(x["s"])
        d = {"kind": kind, "s": x["s"], "pid": x["pid"], "sec": _sec(x["sec"]), "topic": t, "full_sec": x["sec"]}
        if prev is not None:
            d["was"] = prev["s"]
            d["was_pid"] = prev["pid"]
            d["diff"] = word_diff(prev["s"], x["s"])
            # a reworded sentence leads only when the topic words are new to it
            d["topic"] = topic(" ".join(w for op, w in d["diff"] if op == "+")) if topic(prev["s"]) is None else None
        return d

    added = [item(new[j], "new") for j in range(len(new)) if status[j] == "new"]
    gone = [item(o, "removed") for o in removed]
    rew = [item(new[j], "reworded", old[pair[j]]) for j in range(len(new)) if status[j] == "reworded"]
    counts = Counter(status)
    return {"shown": SHOW, "counts": {"sentences": len(new), "same": counts["same"], "numbers": counts["numbers"],
                       "reworded": counts["reworded"], "new": counts["new"], "removed": len(removed)},
            "new": added[:SHOW], "removed": gone[:SHOW], "reworded": rew[:SHOW],
            "_all": added + gone + rew}


def _sec(s: str) -> str:
    s = re.sub(r"^item\s*\d+[a-z]?\.?\s*", "", s or "", flags=re.I).strip()
    return s[:60]


def lead(comp: dict, limit: int = 4) -> list[dict]:
    """New or removed passages on first read topics, at most one per topic and `limit` in all.

    Sentences of the same kind from the same passage are joined, so a new paragraph reads as one
    item (the FTC paragraph, not its third sentence alone)."""
    order = {t: i for i, (t, _) in enumerate(TOPICS)}
    groups = {}
    for x in comp.get("_all", comp["new"] + comp["removed"] + comp["reworded"]):
        if RISK_SECTION.search(re.sub(r"\s+", "", x.get("full_sec", ""))):
            continue
        g = groups.setdefault((x["kind"], x["pid"]), [])
        g.append(x)
    pool = []
    for (kind, pid), xs in groups.items():
        tops = [x["topic"] for x in xs if x["topic"] in FIRST]
        if not tops:
            continue
        t = min(tops, key=lambda t: order[t])
        if kind == "reworded":
            x = next(x for x in xs if x["topic"] == t)
            item = dict(x)
        else:
            text = " ".join(x["s"] for x in xs[:3])
            words = text.split()
            if len(words) > 70:
                text = " ".join(words[:70]).rstrip(",;:") + " \u2026"
            item = {"kind": kind, "pid": pid, "sec": xs[0]["sec"], "topic": t, "s": text}
        pool.append(item)
    pool.sort(key=lambda x: (order[x["topic"]], {"new": 0, "removed": 1, "reworded": 2}[x["kind"]], x["s"][:1] in "\u201c\"", -len(x["s"])))
    out, per = [], set()
    for x in pool:
        if x["topic"] in per or len(x["s"].split()) < 10 or re.search(r"\bimmaterial\b", x["s"], re.I):
            continue
        per.add(x["topic"])
        out.append(x)
        if len(out) >= limit:
            break
    return out


def pairs(docs: pd.DataFrame, sizes: dict | None = None) -> list[tuple]:
    """(kind, old doc, new doc) for the newest release and the newest 10-Q or 10-K.

    A company can file two exhibits for one quarter (a release and, say, a letter to staff): the
    longest document of each period stands for it, and the older document must be an earlier period."""
    sizes = sizes or {}
    out = []

    def one_per_period(d):
        d = d.assign(_n=[sizes.get(int(i), 0) for i in d["id"]]).sort_values(["period_end", "_n", "filed"])
        return d.groupby("period_end", sort=True).tail(1).sort_values(["period_end", "filed"])
    rel = docs[(docs["kind"] == "earnings_release") & docs["period_end"].notna()]
    if len(rel):
        rel = one_per_period(rel)
        if len(rel) >= 2:
            out.append(("earnings_release", rel.iloc[-2], rel.iloc[-1]))
    per = docs[docs["kind"].isin(["10-Q", "10-K"])].sort_values(["filed", "id"])
    if len(per):
        newest = per.iloc[-1]
        same = per[(per["kind"] == newest["kind"]) & (per["id"] != newest["id"]) & (per["period_end"] < newest["period_end"])]
        if len(same):
            out.append((newest["kind"], same.iloc[-1], newest))
    return out


def what_changed(con, docs: pd.DataFrame, fy: int, guidance_rows: list[dict], metrics_rows: list[dict],
                 risk_changes: list[dict], claims: pd.DataFrame) -> dict | None:
    """Everything the 'What changed' tab shows, or None when there is no pair of filings to compare."""
    from . import db
    from .metrics import period_label
    sizes = dict(con.execute("SELECT doc_id, COUNT(*) FROM passages WHERE kind = 'text' GROUP BY doc_id").fetchall())
    prs = pairs(docs, sizes)
    if not prs:
        return None
    filings = []
    for kind, a, b in prs:
        pa = db.df(con, f"SELECT id, kind, section, text FROM passages WHERE doc_id = {int(a['id'])} ORDER BY ord")
        pb = db.df(con, f"SELECT id, kind, section, text FROM passages WHERE doc_id = {int(b['id'])} ORDER BY ord")
        comp = compare_docs(pa, pb)
        comp.update({"kind": kind, "name": KIND_NAME.get(kind, kind), "from": {"id": int(a["id"]), "t": a["title"], "filed": a["filed"]},
                     "to": {"id": int(b["id"]), "t": b["title"], "filed": b["filed"]}, "lead": lead(comp)})
        comp.pop("_all", None)
        for grp in ("new", "removed", "reworded", "lead"):
            for x in comp[grp]:
                x.pop("full_sec", None)
        shown = {key(x["s"]) for f in filings for x in f["lead"]}
        comp["lead"] = [x for x in comp["lead"] if key(x["s"]) not in shown]
        filings.append(comp)

    # figures: the newest quarter against the quarter before, with year over year growth for both
    figs = []
    q = sorted({r["end"] for r in metrics_rows if r["k"] == "revenue" and r["mo"] == 3})
    if len(q) >= 2:
        now, prev = q[-1], q[-2]
        val = {(r["k"], r["end"], r["mo"]): r for r in metrics_rows}

        def yago(end):
            from .metrics import _sub_months
            return _sub_months(end, 12)
        for k in ("revenue", "gross_margin", "operating_margin", "adj_ebitda", "sbc_pct_revenue", "fcf", "net_income"):
            a, b = val.get((k, now, 3)), val.get((k, prev, 3))
            if not a or not b or a["v"] is None or b["v"] is None:
                continue
            row = {"k": k, "now": a["v"], "prev": b["v"], "u": a["u"], "ids": a["ids"], "prev_ids": b["ids"],
                   "p_now": period_label(now, 3, fy), "p_prev": period_label(prev, 3, fy)}
            if a["u"] != "pct":
                ya, yb = val.get((k, yago(now), 3)), val.get((k, yago(prev), 3))
                if ya and yb and ya["v"] and yb["v"] and ya["v"] > 0 and yb["v"] > 0:
                    row["g_now"] = a["v"] / ya["v"] - 1
                    row["g_prev"] = b["v"] / yb["v"] - 1
            figs.append(row)

    # guidance moves in the newest release (or newest filing with guidance)
    newest_doc = max((f["to"]["filed"] for f in filings), default=None)
    rel_new = next((f for f in filings if f["kind"] == "earnings_release"), None)
    gdoc = rel_new["to"]["t"] if rel_new else None
    gprev = rel_new["from"]["t"] if rel_new else None
    gmoves = []
    if gdoc:
        cur = [g for g in guidance_rows if g["doc"] == gdoc]
        old = [g for g in guidance_rows if g["doc"] == gprev]
        for g in cur:
            gmoves.append({"metric": g["short"], "target": g["target"], "status": g["status"], "lo": g["lo"], "hi": g["hi"], "pid": g["pid"]})
        cur_keys = {(g["metric"], g["tend"]) for g in cur}
        rel_pe = rel_new["to"]["filed"]
        for g in old:
            if (g["metric"], g["tend"]) not in cur_keys and g["tend"] > _pe_of(docs, rel_new["to"]["id"]):
                gmoves.append({"metric": g["short"], "target": g["target"], "status": "Not repeated", "lo": g["lo"], "hi": g["hi"], "pid": g["pid"]})
        del rel_pe

    # risk factor headings: the newest 10-Q or 10-K against the previous report of the same form
    from . import risks as R
    risk, risk_note = [], None
    per = next((f for f in filings if f["kind"] in ("10-Q", "10-K")), None)
    if per:
        q = "SELECT id, kind, section, text, bold FROM passages WHERE doc_id = {} ORDER BY ord"
        ho = [x["heading"] for x in R.risk_factors(db.df(con, q.format(per["from"]["id"])))]
        hn_rows = R.risk_factors(db.df(con, q.format(per["to"]["id"])))
        hn = [x["heading"] for x in hn_rows]
        if hn and ho:
            # identical headings first (most of them), so the fuzzy pass only sees the rest
            left = [h for h in ho if h not in set(hn)]
            rest = [h for h in hn if h not in set(ho)]
            st_rest, dropped = R.compare(left, rest) if rest else ([], left)
            it = iter(st_rest)
            st = ["Unchanged" if h in set(ho) else next(it) for h in hn]
            risk = [{"status": s_, "h": h, "pid": x["passage_id"]} for s_, h, x in zip(st, hn, hn_rows) if s_ in ("New", "Reworded")]
            risk += [{"status": "Dropped", "h": h, "pid": None} for h in dropped]
        elif hn and not ho:
            risk_note = f"The newest report lists {len(hn)} risk factor headings; the previous one referred back to the annual report."
        elif ho and not hn:
            risk_note = "The newest report refers back to the annual report for its risk factors; the previous one listed them."

    # statements in the newest filings that disagree with the figures
    newest_titles = {f["to"]["t"] for f in filings}
    flags = claims[claims["doc_title"].isin(newest_titles) & claims["verdict"].isin(["Contradicted", "Mixed", "Differs from filing"])] \
        if len(claims) else claims

    lines = _lines(filings, figs, gmoves, risk, len(flags))
    return {"filings": filings, "figures": figs, "guidance": gmoves, "guidance_doc": gdoc, "risk": risk, "risk_note": risk_note,
            "flags": int(len(flags)), "newest": newest_doc, "lines": lines}


def _pe_of(docs, doc_id):
    r = docs[docs["id"] == doc_id]
    return (r.iloc[0]["period_end"] or "") if len(r) else ""


def _lines(filings, figs, gmoves, risk, n_flags) -> list[str]:
    """Plain sentences for the overview, findings first."""
    out = []
    topics = []
    for f in filings:
        for x in f["lead"]:
            if x["topic"] not in topics:
                topics.append(x["topic"])
    order = {t: i for i, (t, _) in enumerate(TOPICS)}
    topics.sort(key=lambda t: order[t])
    if topics:
        out.append("New or removed wording on " + _join([t.lower() for t in topics[:4]]) + ".")
    rev = next((r for r in figs if r["k"] == "revenue" and "g_now" in r), None)
    if rev:
        gn, gp = rev["g_now"] * 100, rev["g_prev"] * 100
        if round(gn) == round(gp):
            out.append(f"Revenue growth held at {gn:.0f}% ({rev['p_now']}).")
        else:
            out.append(f"Revenue growth {'picked up' if gn > gp else 'slowed'} from {gp:.0f}% in {rev['p_prev']} to {gn:.0f}% in {rev['p_now']}.")
    names = {"Raised": "raised", "Lowered": "lowered", "Narrowed": "narrowed", "Widened": "widened", "Initiated": "first given",
             "Not repeated": "not repeated", "Reaffirmed": "kept"}
    moved = [g for g in gmoves if g["status"] in names]
    if moved:
        c = Counter(names[g["status"]] for g in moved)
        out.append("Guidance: " + _join([f"{n} {s}" for s, n in c.items()]) + ".")
    if risk:
        out.append(f"{len(risk)} risk factor change{'s' if len(risk) > 1 else ''} in the newest report.")
    if n_flags:
        out.append(f"{n_flags} statement{'s' if n_flags > 1 else ''} in the newest filings disagree{'' if n_flags > 1 else 's'} with the figures.")
    return out


def _join(xs):
    xs = list(xs)
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]
