"""Research Copilot: an analyst's first pass over filings, releases and transcripts.

    pip install -r requirements.txt
    streamlit run streamlit_app.py

Works with no API key (rules only). With ANTHROPIC_API_KEY in the environment or in Streamlit
secrets, Claude widens what is found; code still checks every quote and number it returns.
"""
from __future__ import annotations

import html
import json
import os
import re
import sys
import tempfile

import altair as alt
import pandas as pd
import streamlit as st

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from copilot import claims as C, db, guidance as G, pipeline, report  # noqa: E402
from copilot.llm import LLM, DAILY_CAP, MODEL  # noqa: E402
from copilot.metrics import ALL_LABELS, period_label  # noqa: E402

DEMO_DB = os.path.join(HERE, "data", "toast", "demo.db")
NAVY, GOLD, SLATE, GOOD, BAD, INK_SOFT = "#101B2B", "#C5A46D", "#263B54", "#2F6B47", "#A3433A", "#4B5A6C"
VERDICT_COLOUR = {"Contradicted": BAD, "Mixed": "#B7791F", "Definition differs": "#8A6D1F", "Differs from filing": BAD,
                  "Supported": GOOD, "Matches filing": GOOD, "Not checkable": INK_SOFT}

st.set_page_config(page_title="Research Copilot", page_icon="📑", layout="wide")
st.markdown("""
<style>
.block-container{padding-top:2.2rem;max-width:1280px}
h1,h2,h3{font-family:Georgia,'Source Serif',serif;letter-spacing:-0.01em}
.kpi{border:1px solid #D8D0BF;border-radius:6px;padding:10px 12px;background:#FAF8F3}
.kpi .l{font-size:12px;color:#4B5A6C;text-transform:uppercase;letter-spacing:.04em}
.kpi .v{font-size:24px;font-weight:600;color:#101B2B;font-family:Menlo,monospace}
.kpi .d{font-size:12.5px;color:#4B5A6C}
.badge{display:inline-block;padding:1px 8px;border-radius:10px;color:#fff;font-size:12px;font-weight:600}
.src{border-left:3px solid #C5A46D;background:#FAF8F3;padding:8px 12px;margin:6px 0;font-size:14px}
.src .meta{font-size:12px;color:#4B5A6C;margin-bottom:4px}
table.grid{border-collapse:collapse;font-size:12.5px;width:100%}
table.grid td{border-bottom:1px solid #E5DFD2;padding:3px 6px;text-align:right;white-space:nowrap}
table.grid td:first-child{text-align:left;white-space:normal}
table.grid tr.hit td{background:#F6EBD3}
table.grid td.hit{background:#E9C98B;font-weight:700;outline:2px solid #7D5F2A}
mark{background:#F1D89F;padding:0 2px}
</style>""", unsafe_allow_html=True)


# --------------------------------------------------------------------------- workspace

SESSION_AI_RUNS = int(os.environ.get("RC_SESSION_AI_RUNS", "2"))  # per visitor limit, on top of the daily cap
MAX_FILES = 12

def api_key():
    try:
        k = st.secrets.get("ANTHROPIC_API_KEY")
    except Exception:
        k = None
    return k or os.environ.get("ANTHROPIC_API_KEY")


@st.cache_resource
def demo_connection():
    import shutil
    tmp = os.path.join(tempfile.gettempdir(), "rc_demo.db")
    shutil.copy(DEMO_DB, tmp)  # work on a copy so the committed file never changes
    return db.connect(tmp)


def workspace():
    if st.session_state.get("mode") == "upload" and st.session_state.get("upload_db"):
        return db.connect(st.session_state["upload_db"])
    return demo_connection()


with st.sidebar:
    st.markdown("### Research Copilot")
    st.caption("Upload filings, releases, transcripts or decks. Every figure links back to its source.")
    mode = st.radio("Workspace", ["Toast demo (11 SEC filings)", "My documents"], index=0 if st.session_state.get("mode") != "upload" else 1)
    if mode.startswith("My"):
        files = st.file_uploader("Annual and quarterly reports, earnings releases, transcripts, presentations",
                                 type=["pdf", "htm", "html", "txt"], accept_multiple_files=True)
        company = st.text_input("Company name", value=st.session_state.get("company", ""))
        fy_end = st.selectbox("Fiscal year ends in", list(range(1, 13)), index=11,
                              format_func=lambda m: pd.Timestamp(2000, m, 1).strftime("%B"))
        ai_left = SESSION_AI_RUNS - st.session_state.get("ai_runs", 0)
        use_ai = st.toggle("Use Claude to widen extraction", value=bool(api_key()) and ai_left > 0,
                           disabled=not api_key() or ai_left <= 0,
                           help="Needs ANTHROPIC_API_KEY. Quotes and numbers Claude returns are checked against the source. "
                                f"{SESSION_AI_RUNS} AI runs per visitor session.")
        if files and len(files) > MAX_FILES:
            st.warning(f"Up to {MAX_FILES} documents at a time; the first {MAX_FILES} will be read.")
            files = files[:MAX_FILES]
        if st.button("Analyze", type="primary", disabled=not files):
            if use_ai:
                st.session_state["ai_runs"] = st.session_state.get("ai_runs", 0) + 1
            path = os.path.join(tempfile.mkdtemp(), "workspace.db")
            con = db.connect(path)
            prog = st.progress(0.0, "Reading documents")
            for i, f in enumerate(files):
                pipeline.ingest_file(con, f.getvalue(), f.name, title=f.name)
                prog.progress((i + 1) / (len(files) + 1), f"Read {f.name}")
            llm = LLM(con, api_key()) if use_ai else None
            stats = pipeline.analyze(con, fy_end, llm=llm, company=company or "Uploaded company")
            prog.progress(1.0, "Done")
            st.session_state.update({"mode": "upload", "upload_db": path, "company": company})
            st.success(f"{stats['figures']:,} figures, {stats['claims']} statements checked")
            st.rerun()
    else:
        st.session_state["mode"] = "demo"
        st.caption("Toast, Inc. (NYSE: TOST): two 10-Ks, four 10-Qs and five earnings releases, Q3 2025 to Q3 2026, "
                   "downloaded from SEC EDGAR.")
    st.divider()
    st.caption(f"AI reader: {'on' if api_key() else 'off (rules only)'} · model {MODEL} · cap {DAILY_CAP} calls a day")
    st.caption("Public data only. Draft analysis for review, not investment advice.")

con = workspace()
docs = db.df(con, "SELECT id, name, kind, title, filed, period_end, source_url, fmt FROM documents ORDER BY filed, id")
met = db.df(con, "SELECT * FROM metrics")
fig_all = db.df(con, "SELECT * FROM figures")
company = db.get_meta(con, "company", "") or "Company"
fy = db.get_meta(con, "fy_end_month", 12)

if docs.empty:
    st.info("Upload documents in the sidebar, or switch back to the Toast demo.")
    st.stop()


# --------------------------------------------------------------------------- source viewer

def fmt(v, unit):
    return report.fmt_value(v, unit)


def passage(pid):
    r = con.execute("SELECT p.id, p.doc_id, p.kind, p.section, p.page, p.text, p.rows_json, p.anchor, d.title, d.source_url, d.fmt "
                    "FROM passages p JOIN documents d ON d.id = p.doc_id WHERE p.id=?", (int(pid),)).fetchone()
    if not r:
        return None
    keys = ["id", "doc_id", "kind", "section", "page", "text", "rows_json", "anchor", "title", "source_url", "fmt"]
    return dict(zip(keys, r))


def show_source(pid, cells=(), quote=None, anchor=None, label=None):
    p = passage(pid) if pid is not None and not pd.isna(pid) else None
    anchor = anchor if isinstance(anchor, str) and anchor else None
    if p is None:
        st.caption("No source passage recorded.")
        return
    where = " · ".join(x for x in [p["title"], f"page {p['page']}" if p["page"] else "", (p["section"] or "").split(" > ")[-1][:90]] if x)
    link = ""
    url = p["source_url"] or ""
    if url.startswith("https://"):
        link = f" · <a href='{html.escape(url + ('#' + anchor if anchor else ''))}' target='_blank'>open original</a>"
    body = ""
    if p["kind"] == "table" and p["rows_json"]:
        rows = json.loads(p["rows_json"])
        hit_rows = {r for r, _ in cells}
        out = ["<table class='grid'>"]
        for ri, row in enumerate(rows):
            tr = "<tr class='hit'>" if ri in hit_rows else "<tr>"
            tds = "".join(f"<td class='{'hit' if (ri, ci) in cells else ''}'>{html.escape(c)}</td>" for ci, c in enumerate(row))
            out.append(tr + tds + "</tr>")
        out.append("</table>")
        body = "".join(out)
    else:
        t = html.escape(p["text"])
        if quote:
            q = html.escape(quote)
            t = t.replace(q, f"<mark>{q}</mark>") if q in t else t
        body = t
    st.markdown(f"<div class='src'><div class='meta'>{html.escape(label or '')}{' · ' if label else ''}{html.escape(where)}{link}</div>{body}</div>",
                unsafe_allow_html=True)
    if p["fmt"] == "pdf" and p["page"]:
        pdf_page_image(p["doc_id"], p["page"], quote or (p["text"][:60] if p["kind"] == "text" else None))


def pdf_page_image(doc_id, page, search):
    raw = con.execute("SELECT raw FROM documents WHERE id=?", (int(doc_id),)).fetchone()
    if not raw or not raw[0]:
        return
    import io
    import pdfplumber
    with pdfplumber.open(io.BytesIO(raw[0])) as pdf:
        pg = pdf.pages[int(page) - 1]
        im = pg.to_image(resolution=90)
        if search:
            try:
                for m in pg.search(re.escape(search[:80]), regex=True)[:3]:
                    im.draw_rect((m["x0"] - 2, m["top"] - 2, m["x1"] + 2, m["bottom"] + 2), stroke="#C5A46D", stroke_width=3, fill=None)
            except Exception:
                pass
        st.image(im.original if not search else im.annotated, caption=f"Page {page}", width=620)


def show_figure_sources(figure_ids, label=None):
    ids = [int(x) for x in str(figure_ids).split(",") if x.strip()]
    f = fig_all[fig_all["id"].isin(ids)]
    for r in f.itertuples():
        cell = {(int(r.row_idx), int(r.col_idx))} if pd.notna(r.row_idx) else set()
        tag = f"{r.label} · {period_label(r.period_end, int(r.months), fy)} · {fmt(r.value, r.unit)} · read by {'inline XBRL tag ' + r.concept if r.method == 'xbrl' else 'table parser'}"
        show_source(r.passage_id, cells=cell, anchor=r.anchor, label=tag)


def m(metric, end, months=3):
    r = met[(met["metric"] == metric) & (met["period_end"] == end) & (met["months"] == months)]
    return None if r.empty else r.iloc[0]


def short_label(label: str) -> str:
    """Long non-GAAP names get the short name the company itself uses, when it states one."""
    if len(label) <= 40:
        return label
    for p in db.df(con, "SELECT text FROM passages WHERE text LIKE '%considers%to be its%' LIMIT 20")["text"]:
        mm = re.search(r"considers (.+?) to be its ([A-Za-z \-]{3,50})", p)
        if mm and G.norm_label(mm.group(1)) == G.norm_label(label):
            return mm.group(2).strip().capitalize()
    return label[:38].rsplit(" ", 1)[0] + "\u2026"


def badge(v):
    return f"<span class='badge' style='background:{VERDICT_COLOUR.get(v, INK_SOFT)}'>{html.escape(v)}</span>"


# --------------------------------------------------------------------------- header

q = met[met["months"] == 3]
quarters = sorted(q[q["metric"] == "revenue"]["period_end"].unique())
latest = quarters[-1] if quarters else None
st.markdown(f"## {company}")
claims_df = db.df(con, "SELECT c.*, d.title AS doc_title, d.filed FROM claims c JOIN documents d ON d.id = c.doc_id ORDER BY d.filed")
gtrack = G.track(db.df(con, "SELECT * FROM guidance"), docs, fig_all)
risks_df = db.df(con, "SELECT r.*, d.title AS doc_title, d.filed FROM risks r JOIN documents d ON d.id = r.doc_id")
flags = claims_df[claims_df["verdict"].isin(["Contradicted", "Mixed", "Definition differs", "Differs from filing"])]
st.caption(f"{len(docs)} documents · {len(fig_all):,} figures extracted · {len(claims_df)} management statements checked · "
           f"{len(flags)} flagged for review")

tabs = st.tabs(["Overview", "KPI dashboard", "Guidance tracker", "Commentary check", "Risks", "Research report", "Documents"])

# --------------------------------------------------------------------------- overview
with tabs[0]:
    if latest:
        yago = str(int(latest[:4]) - 1) + latest[4:]
        lp = period_label(latest, 3, fy)
        cols = st.columns(5)
        for col, (k, sub) in zip(cols, [("revenue", "growth"), ("operating_margin", "pts"), ("adj_ebitda", "growth"),
                                        ("sbc_pct_revenue", "pts"), ("fcf", "growth")]):
            a, b = m(k, latest), m(k, yago)
            if a is None:
                continue
            d = ""
            if b is not None and b.value:
                d = (f"{(round(a.value, 3) - round(b.value, 3))*100:+.1f} pts vs {period_label(yago, 3, fy)}" if a.unit == "pct"
                     else f"{(a.value/b.value - 1)*100:+.0f}% vs {period_label(yago, 3, fy)}")
            col.markdown(f"<div class='kpi'><div class='l'>{html.escape(ALL_LABELS.get(k, k))}, {lp}</div>"
                         f"<div class='v'>{fmt(a.value, a.unit)}</div><div class='d'>{d}</div></div>", unsafe_allow_html=True)
    st.markdown("#### What an analyst should look at first")
    bullets = []
    defin = flags[flags["verdict"] == "Definition differs"]
    contra = flags[flags["verdict"].isin(["Contradicted", "Mixed", "Differs from filing"])]
    if len(contra):
        bullets.append(f"**{len(contra)} statements disagree with the reported figures.** See Commentary check.")
    marg = defin[defin["metric"].str.endswith("margin")]
    if len(marg):
        r = marg.iloc[-1]
        ev = json.loads(r.evidence_json or "{}").get("evidence", [])
        std = f"{ev[0]['value']*100:.1f}%" if ev else "different"
        bullets.append(f"**Management's \u201c{r.stated_value*100:.0f}% {ALL_LABELS.get(r.metric, r.metric).split(' (')[0].lower()}\u201d uses its own "
                       f"definition.** The standard measure was {std} in the same period, and the checker found "
                       f"{len(marg)} such statements (see Commentary check).")
    if not gtrack.empty:
        judged = gtrack[gtrack["is_latest"] & gtrack["outcome"].isin(["Above range", "Within range", "Below range"])]
        if len(judged):
            above = int((judged["outcome"] == "Above range").sum())
            avg = judged["vs_mid_pct"].mean() * 100
            bullets.append(f"**Results came in above the guided range {above} of {len(judged)} times**, on average {avg:.0f}% above "
                           "the midpoint: guidance looks deliberately conservative.")
        fyg = gtrack[gtrack["target_months"] == 12]
        if not fyg.empty:
            tgt = fyg["target_end"].max()
            seq = fyg[fyg["target_end"] == tgt]
            for lab, grp in seq.groupby("metric_label", sort=False):
                n_r = int((grp["status"] == "Raised").sum())
                if n_r:
                    last = grp.iloc[-1]
                    bullets.append(f"**{short_label(lab)}: {last.target_period} outlook raised {n_r} of {len(grp) - 1} times** "
                                   f"since it was first given, now {fmt(last.low, 'USD')} to {fmt(last.high, 'USD')}.")
    if latest and m("sbc_pct_revenue", latest) is not None:
        a = m("adj_ebitda", latest); s = m("sbc", latest)
        if a is not None and s is not None:
            bullets.append(f"**Stock based pay was {fmt(s.value, 'USD')} in {period_label(latest, 3, fy)}**, equal to "
                           f"{s.value / a.value * 100:.0f}% of Adjusted EBITDA, which leaves it out; GAAP operating income, which "
                           f"counts it, was {fmt(m('operating_income', latest).value, 'USD')}.")
    ch = risks_df[risks_df["status"].isin(["New", "Reworded", "Dropped next year"])]
    if len(ch):
        bullets.append(f"**{len(ch)} risk factor changes** between the two latest annual reports (see Risks).")
    for b in bullets:
        st.markdown("* " + b)
    st.markdown("#### Document library")
    lib = docs.copy()
    n = db.df(con, "SELECT doc_id, COUNT(*) AS figures FROM figures GROUP BY doc_id")
    lib = lib.merge(n, left_on="id", right_on="doc_id", how="left")
    st.dataframe(lib[["title", "kind", "filed", "period_end", "figures", "source_url"]], hide_index=True, use_container_width=True,
                 column_config={"source_url": st.column_config.LinkColumn("Source", display_text="SEC EDGAR")})

# --------------------------------------------------------------------------- KPI dashboard
with tabs[1]:
    c1, c2 = st.columns([1, 2.6])
    with c1:
        freq = st.radio("Periods", ["Quarterly", "Annual"], horizontal=True)
        months = 3 if freq == "Quarterly" else 12
        options = [k for k in ALL_LABELS if not met[(met["metric"] == k) & (met["months"] == months)].empty
                   and k not in ("shares_diluted", "cash", "cap_software", "eps_diluted")]
        pick = st.multiselect("Metrics", options, default=[k for k in ["operating_margin", "adj_ebitda_margin", "sbc_pct_revenue"] if k in options],
                              format_func=lambda k: ALL_LABELS[k])
    sub = met[(met["months"] == months) & (met["metric"].isin(pick))].copy()
    with c2:
        if not sub.empty:
            sub["Period"] = sub["period"]
            sub["Metric"] = sub["label"]
            pct = sub["unit"].eq("pct").all()
            sub["Value"] = sub["value"] * (100 if pct else 1e-6)
            ch = alt.Chart(sub).mark_line(point=True, strokeWidth=2.5).encode(
                x=alt.X("period_end:T", title=None, axis=alt.Axis(format="%b %Y")),
                y=alt.Y("Value:Q", title="% " if pct else "$ million"),
                color=alt.Color("Metric:N", scale=alt.Scale(range=[SLATE, GOLD, BAD, GOOD, INK_SOFT, "#8A6D1F"])),
                tooltip=["Metric", "Period", alt.Tooltip("Value:Q", format=",.1f")]).properties(height=320)
            st.altair_chart(ch, use_container_width=True)
            if not pct and sub["unit"].eq("pct").any():
                st.caption("Mixing percentages and dollar metrics: pick one kind for a readable chart.")
    st.markdown("#### Period comparison")
    ends = sorted(met[met["months"] == months]["period_end"].unique())
    if ends:
        cur = st.select_slider("Current period", ends, value=ends[-1], format_func=lambda e: period_label(e, months, fy))
        from copilot.metrics import _sub_months
        prior_q = _sub_months(cur, 3) if months == 3 else None
        yago_e = _sub_months(cur, 12)
        rows = []
        for k in ["revenue", "gross_profit", "gross_margin", "operating_income", "operating_margin", "net_income", "net_margin",
                  "d_and_a", "ebitda", "ebitda_margin", "adj_ebitda", "adj_ebitda_margin", "sbc", "sbc_pct_revenue",
                  "adj_ebitda_less_sbc", "cfo", "capex", "fcf", "fcf_margin", "eps_diluted"]:
            a = m(k, cur, months)
            if a is None:
                continue
            row = {"Metric": ALL_LABELS[k], "key": k, period_label(cur, months, fy): fmt(a.value, a.unit)}
            for name, e in ([("Prior quarter", prior_q)] if prior_q else []) + [("Year ago", yago_e)]:
                b = m(k, e, months)
                if b is None:
                    row[name] = ""; row[f"vs {name.lower()}"] = ""; continue
                row[name] = fmt(b.value, b.unit)
                row[f"vs {name.lower()}"] = (f"{(round(a.value, 3) - round(b.value, 3))*100:+.1f} pts" if a.unit == "pct"
                                             else f"{(a.value/b.value - 1)*100:+.0f}%" if b.value > 0 else "")
            row["How"] = {"reported": "reported", "derived": "derived from year to date", "computed": "computed"}[a.method]
            row["Agreeing sources"] = int(a.n_agree) if a.method == "reported" else None
            rows.append(row)
        table = pd.DataFrame(rows)
        sel = st.dataframe(table.drop(columns=["key"]), hide_index=True, use_container_width=True, on_select="rerun",
                           selection_mode="single-row", key="cmp")
        st.caption("Select a row to trace the number to its source. \u201cAgreeing sources\u201d counts how many independent reads "
                   "(inline XBRL tags and parsed tables, across filings) give the same value.")
        picked = sel.selection.rows if sel and sel.selection else []
        if picked:
            k = table.iloc[picked[0]]["key"]
            a = m(k, cur, months)
            st.markdown(f"**{ALL_LABELS[k]}, {period_label(cur, months, fy)}: {fmt(a.value, a.unit)}**"
                        + (f" &nbsp;·&nbsp; {html.escape(a.formula)}" if a.formula else ""), unsafe_allow_html=True)
            show_figure_sources(a.figure_ids)

# --------------------------------------------------------------------------- guidance
with tabs[2]:
    if gtrack.empty:
        st.info("No guidance found. Rules read standard outlook wording; turn on the AI reader for looser phrasing.")
    else:
        metrics_g = list(dict.fromkeys(gtrack["metric_label"]))
        mg = st.selectbox("Metric", metrics_g)
        g = gtrack[gtrack["metric_label"] == mg].copy()
        targets = list(dict.fromkeys(g.sort_values("target_end")["target_period"]))
        fy_targets = [t for t in targets if t.startswith("FY")]
        gq = g[~g["target_period"].isin(fy_targets)].copy().sort_values("target_end")
        judged = gq.dropna(subset=["actual"])
        if not judged.empty:
            above = int((judged["outcome"] == "Above range").sum())
            st.markdown(f"##### {short_label(mg)}: above the guided range in {above} of {len(judged)} quarters")
            gq["low_m"], gq["high_m"], gq["act_m"] = gq["low"] / 1e6, gq["high"] / 1e6, gq["actual"] / 1e6
            base = alt.Chart(gq).encode(x=alt.X("target_period:N", sort=list(gq["target_period"]), title=None))
            band = base.mark_bar(size=26, color="#E5D3AE").encode(y=alt.Y("low_m:Q", title="$ million", scale=alt.Scale(zero=False)),
                                                                  y2="high_m:Q", tooltip=["target_period", "filed"])
            dots = base.mark_point(filled=True, size=90, color=NAVY).encode(y="act_m:Q", tooltip=[alt.Tooltip("act_m:Q", title="Actual", format=",.0f")])
            st.altair_chart((band + dots).properties(height=260), use_container_width=True)
            st.caption("Gold bar: the range guided one quarter earlier. Dot: the reported result.")
            gq["Range"] = [f"{fmt(a, 'USD')} to {fmt(b, 'USD')}" for a, b in zip(gq["low"], gq["high"])]
            gq["Actual"] = [fmt(a, "USD") if pd.notna(a) else "" for a in gq["actual"]]
            gq["vs midpoint"] = [f"{x*100:+.1f}%" if pd.notna(x) else "" for x in gq["vs_mid_pct"]]
            st.dataframe(gq[["target_period", "filed", "Range", "Actual", "vs midpoint", "outcome"]].rename(
                columns={"target_period": "For", "filed": "Given on", "outcome": "Outcome"}), hide_index=True, use_container_width=True)
        if fy_targets:
            tgt = fy_targets[-1]
            gy = g[g["target_period"] == tgt].copy().sort_values("filed")
            n_r = int((gy["status"] == "Raised").sum())
            st.markdown(f"##### {tgt} outlook: raised at {n_r} of {len(gy) - 1} updates" if len(gy) > 1 else f"##### {tgt} outlook")
            gy["low_m"], gy["high_m"], gy["mid_m"] = gy["low"] / 1e6, gy["high"] / 1e6, gy["mid"] / 1e6
            base = alt.Chart(gy).encode(x=alt.X("filed:T", title="Date given", axis=alt.Axis(format="%b %Y")))
            rng = base.mark_bar(size=22, color="#E5D3AE").encode(y=alt.Y("low_m:Q", title="$ million", scale=alt.Scale(zero=False)), y2="high_m:Q")
            mid = base.mark_line(point=True, color=NAVY).encode(y="mid_m:Q", tooltip=["status", alt.Tooltip("low_m", format=",.0f"), alt.Tooltip("high_m", format=",.0f")])
            st.altair_chart((rng + mid).properties(height=240), use_container_width=True)
        st.markdown("##### Every guidance statement")
        for r in g.sort_values(["target_end", "filed"]).itertuples():
            with st.expander(f"{r.target_period} · given {r.filed} · {fmt(r.low, 'USD')} to {fmt(r.high, 'USD')} · {r.status}"
                             + (f" · {r.outcome}" if r.is_latest else "")):
                show_source(r.passage_id, quote=None, label=f"read by {r.method}")
                if pd.notna(r.stated_prior_low):
                    ok = abs(r.stated_prior_low - (r.prev_low or 0)) < 1 if pd.notna(r.prev_low) else False
                    st.caption(f"The release says the prior range was {fmt(r.stated_prior_low, 'USD')} to {fmt(r.stated_prior_high, 'USD')}; "
                               + ("this matches the tracker." if ok else "the tracker has no earlier range for this target."))
                if r.actual_figure_id and pd.notna(r.actual_figure_id):
                    st.caption("Reported actual:")
                    show_figure_sources(str(int(r.actual_figure_id)))

# --------------------------------------------------------------------------- commentary check
with tabs[3]:
    st.markdown("Statements management made about its results, each tested against the figures computed from the statements.")
    vc = claims_df["verdict"].value_counts()
    st.markdown(" ".join(f"{badge(v)} {n}" for v, n in vc.items()), unsafe_allow_html=True)
    order = ["Contradicted", "Mixed", "Differs from filing", "Definition differs", "Supported", "Matches filing", "Not checkable"]
    show = st.multiselect("Show", order, default=[v for v in order[:4] if v in vc.index] or list(vc.index))
    for r in claims_df[claims_df["verdict"].isin(show)].sort_values("verdict", key=lambda s: s.map(order.index)).itertuples():
        with st.container(border=True):
            st.markdown(f"{badge(r.verdict)} &nbsp; <span style='color:{INK_SOFT};font-size:13px'>{html.escape(r.doc_title)} · "
                        f"{html.escape(ALL_LABELS.get(r.metric, r.metric))} · found by {r.method}</span>", unsafe_allow_html=True)
            st.markdown(f"> {r.quote}")
            st.markdown(r.explanation)
            with st.expander("Sources: the sentence and the figures it was checked against"):
                show_source(r.passage_id, quote=r.quote, label="Statement")
                ev = json.loads(r.evidence_json or "{}")
                if ev.get("definition_passage_id"):
                    show_source(ev["definition_passage_id"], label="Company definition")
                if ev.get("denominator_figure_id"):
                    show_figure_sources(str(ev["denominator_figure_id"]))
                for e in ev.get("evidence", [])[:3]:
                    show_figure_sources(e["figure_ids"])
    st.markdown("#### Test a statement")
    st.caption("Type what management said, pick the period, and the checker tests it the same way. Useful on a live call.")
    t1, t2 = st.columns([3, 1])
    stmt = t1.text_input("Statement", value="Operating margins improved compared to last quarter.")
    per = t2.selectbox("Period", quarters[::-1] if quarters else [], format_func=lambda e: period_label(e, 3, fy))
    if stmt and per:
        found = C.claims_in_sentence(stmt)
        if not found:
            st.info("No metric with a direction or figure found in that sentence.")
        for c in found:
            c.update({"months": 3, "period_end": per, "quote": stmt})
            res = C.check(c, met, per, None, fy)
            st.markdown(f"{badge(res['verdict'])} **{ALL_LABELS.get(c['metric'], c['metric'])}**: {html.escape(res['explanation'])}",
                        unsafe_allow_html=True)

# --------------------------------------------------------------------------- risks
with tabs[4]:
    rf = risks_df[risks_df["source_kind"] == "risk_factor"]
    changes = rf[rf["status"].isin(["New", "Reworded", "Dropped next year", "Added in quarterly update"])]
    st.markdown("#### What changed in the risk factors")
    if changes.empty:
        st.caption("Load two annual reports to compare their risk factors.")
    for r in changes.itertuples():
        with st.container(border=True):
            st.markdown(f"**{r.status}** · {html.escape(r.doc_title)} · {html.escape(r.category or '')}")
            st.markdown(r.heading)
            if r.status == "Reworded":
                from difflib import SequenceMatcher
                old = rf[(rf["status"] == "Dropped next year") | (rf["filed"] < r.filed)]
                best = max(old.itertuples(), key=lambda o: SequenceMatcher(None, o.heading, r.heading).ratio(), default=None)
                if best is not None:
                    st.caption(f"Previous year: {best.heading}")
    com = risks_df[risks_df["source_kind"] == "commentary"].drop_duplicates("heading")
    st.markdown("#### Headwinds management raised itself")
    if not com.empty:
        cc = com["category"].value_counts().reset_index()
        cc.columns = ["Theme", "Mentions"]
        st.altair_chart(alt.Chart(cc).mark_bar(color=SLATE).encode(x="Mentions:Q", y=alt.Y("Theme:N", sort="-x", title=None)).properties(height=36 * len(cc) + 20),
                        use_container_width=True)
        for r in com.sort_values("filed").itertuples():
            with st.expander(f"{r.category} · {r.doc_title}: {r.heading[:110]}"):
                show_source(r.passage_id, quote=r.heading)
    latest_10k = docs[docs["kind"] == "10-K"]["id"].max() if (docs["kind"] == "10-K").any() else None
    st.markdown("#### All risk factor headings, latest annual report")
    if latest_10k is not None:
        allrf = rf[rf["doc_id"] == latest_10k]
        qtxt = st.text_input("Search risk factors", "")
        if qtxt:
            allrf = allrf[allrf["heading"].str.contains(qtxt, case=False, regex=False)]
        st.dataframe(allrf[["category", "heading", "status"]], hide_index=True, use_container_width=True)

# --------------------------------------------------------------------------- report
with tabs[5]:
    use = st.toggle("Let Claude write the summary (numbers checked)", value=False, disabled=not api_key())
    rep = report.build(con, LLM(con, api_key()) if use else None)
    d1, d2 = st.columns(2)
    d1.download_button("Download report (HTML)", rep["html"], file_name="research-draft.html", mime="text/html")
    d2.download_button("Download report (Markdown)", rep["markdown"], file_name="research-draft.md", mime="text/markdown")
    st.markdown(rep["markdown"])

# --------------------------------------------------------------------------- documents
with tabs[6]:
    dsel = st.selectbox("Document", docs["id"].tolist(), format_func=lambda i: docs.set_index("id").loc[i, "title"])
    search = st.text_input("Find in document", "")
    pas = db.df(con, "SELECT id, kind, section, page, text FROM passages WHERE doc_id=? ORDER BY ord", (int(dsel),))
    if search:
        pas = pas[pas["text"].str.contains(search, case=False, regex=False)]
    st.caption(f"{len(pas)} passages")
    for r in pas.head(60).itertuples():
        hl = None
        if search and r.kind == "text":
            mm = re.search(re.escape(search), r.text, re.I)
            hl = r.text[mm.start():mm.end()] if mm else None
        show_source(r.id, quote=hl)
