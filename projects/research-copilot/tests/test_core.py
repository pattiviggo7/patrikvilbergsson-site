"""Unit tests for the parts that decide numbers: parsing, periods, guidance, the claim checker and
the guards on LLM output. Fixtures are small made up examples (a fictional "Example Co"), not
real company statements.

    python3 -m pytest projects/research-copilot/tests -q
"""
import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from copilot import claims as C, db, guidance as G, ingest, llm as L, metrics as M, pipeline, tables as T  # noqa: E402


def test_parse_number():
    assert T.parse_number("1,981") == (1981.0, False)
    assert T.parse_number("(12)") == (-12.0, False)
    assert T.parse_number("26%") == (26.0, True)
    assert T.parse_number("—") == (0.0, False)
    assert T.parse_number("Revenue") is None


def test_clean_row_merges_fragments():
    cells, _ = T.clean_row(["Net loss", "$", "(12", ")", "", "$", "4.5", "%"])
    assert cells == ["Net loss", "(12)", "4.5%"]


def test_periods_two_header_rows():
    grid = [["Three Months Ended September 30,", "Nine Months Ended September 30,"],
            ["2026", "2025", "2026", "2025"],
            ["Total revenue", "1,981", "1,633", "5,519", "4,520"]]
    p = T.parse_periods(grid)
    assert [(x["end"], x["months"]) for x in p] == [("2026-09-30", 3), ("2025-09-30", 3), ("2026-09-30", 9), ("2025-09-30", 9)]


def test_periods_quarter_labels_and_balance_sheet():
    assert [x["end"] for x in T.parse_periods([["", "Q3 2026", "Q2 2026"], ["Revenue", "10", "9"]])] == ["2026-09-30", "2026-06-30"]
    bs = T.parse_periods([["", "September 30, 2026", "December 31, 2025"], ["Cash and cash equivalents", "1,203", "1,353"]])
    assert [(x["end"], x["months"]) for x in bs] == [("2026-09-30", 0), ("2025-12-31", 0)]


def test_period_label_non_calendar_year():
    assert M.period_label("2026-09-30", 3, 12) == "Q3 2026"
    assert M.period_label("2026-10-31", 3, 1) == "Q3 2027"  # fiscal year ending January
    assert M.period_label("2027-01-31", 12, 1) == "FY 2027"


def test_label_to_metric():
    assert M.label_to_metric("Total revenue") == "revenue"
    assert M.label_to_metric("Income (loss) from operations") == "operating_income"
    assert M.label_to_metric("Adjusted EBITDA") == "adj_ebitda"
    assert M.label_to_metric("Subscription services") is None


def _passages(texts):
    return pd.DataFrame([{"id": i + 1, "ord": i, "kind": "text", "text": t, "section": "", "bold": 0} for i, t in enumerate(texts)])


def test_guidance_rules():
    p = _passages(["For the full year ending December 31, 2026, Example Co expects to report:",
                   "• Adjusted EBITDA in the range of $840 million to $850 million (up from $805 million to $825 million).",
                   "The outlook provided above constitutes forward-looking information."])
    g = G.parse_doc(p)
    assert len(g) == 1
    assert (g[0]["low"], g[0]["high"], g[0]["target_period"]) == (840e6, 850e6, "FY 2026")
    assert (g[0]["stated_prior_low"], g[0]["stated_prior_high"]) == (805e6, 825e6)
    assert g[0]["metric_label"] == "Adjusted EBITDA"


def test_guidance_ignores_ranges_without_an_outlook_sentence():
    p = _passages(["For the fiscal year ended December 31, 2025, we recorded gains of $7 million to $9 million."])
    assert G.parse_doc(p) == []


def test_norm_label_matches_non_gaap_variants():
    a = G.norm_label("Non-GAAP subscription services and Non-GAAP financial technology solutions gross profit")
    b = G.norm_label("Non-GAAP Subscription Services and Financial Technology Solutions Gross Profit (Non-GAAP)")
    assert a == b != G.norm_label("Financial technology solutions gross profit")


def _met(rows):
    out = []
    for metric, end, value, unit in rows:
        out.append({"metric": metric, "period_end": end, "months": 3, "value": value, "unit": unit, "figure_ids": "1",
                    "method": "computed", "doc_id": 1, "passage_id": None})
    return pd.DataFrame(out)


MET = _met([("operating_margin", "2026-09-30", 0.060, "pct"), ("operating_margin", "2026-06-30", 0.072, "pct"),
            ("operating_margin", "2025-09-30", 0.055, "pct"),
            ("gross_margin", "2026-09-30", 0.40, "pct"), ("gross_margin", "2026-06-30", 0.41, "pct"),
            ("net_margin", "2026-09-30", 0.03, "pct"), ("net_margin", "2026-06-30", 0.04, "pct"),
            ("operating_income", "2026-09-30", 60e6, "USD"), ("revenue", "2026-09-30", 1000e6, "USD")])


def test_contradiction_is_flagged():
    s = "Margins are improving quarter over quarter as we scale."
    c = C.claims_in_sentence(s)[0]
    c.update({"months": 3, "period_end": "2026-09-30", "quote": s})
    r = C.check(c, MET, "2026-09-30", None)
    assert r["verdict"] == "Contradicted"
    assert "7.2%" in r["explanation"] and "6.0%" in r["explanation"]


def test_supported_year_over_year():
    s = "Operating margin expanded compared with last year."
    c = C.claims_in_sentence(s)[0]
    c.update({"months": 3, "period_end": "2026-09-30", "quote": s})
    assert C.check(c, MET, "2026-09-30", None)["verdict"] == "Supported"


def test_definition_differs_finds_the_denominator():
    s = "Operating margin expanded to 25%."
    c = C.claims_in_sentence(s)[0]
    c.update({"months": 3, "period_end": "2026-09-30", "quote": s})
    figs = pd.DataFrame([{"id": 7, "period_end": "2026-09-30", "months": 3, "unit": "USD", "value": 240e6,
                          "label": "Recurring gross profit", "passage_id": 1, "row_idx": 1},
                         {"id": 8, "period_end": "2026-09-30", "months": 3, "unit": "USD", "value": 1000e6,
                          "label": "Total revenue", "passage_id": 1, "row_idx": 2}])
    r = C.check(c, MET, "2026-09-30", None, doc_figures=figs)
    assert r["verdict"] == "Definition differs"
    assert "Recurring gross profit" in r["explanation"]


def test_segment_revenue_and_cost_of_revenue_are_not_total_revenue():
    assert C.claims_in_sentence("Total costs of revenue increased by 19%.") == []
    assert C.claims_in_sentence("Subscription services revenue increased 30%.") == []


def test_amount_after_benefit_is_not_a_level():
    found = C.claims_in_sentence("Adjusted EBITDA included a one-time benefit of approximately $10 million.")
    assert all(f["stated_value"] is None for f in found)


def test_llm_validation_drops_invented_quotes_and_numbers():
    passages = {1: "Revenue grew 24% to $2.5 billion, and operating margin expanded."}
    items = [
        {"passage_id": 1, "kind": "claim", "quote": "Revenue grew 24% to $2.5 billion", "metric": "revenue", "direction": "up",
         "stated_value": 2.5e9, "stated_unit": "USD"},
        {"passage_id": 1, "kind": "claim", "quote": "Revenue grew 30% to $2.7 billion", "metric": "revenue", "direction": "up",
         "stated_value": 2.7e9, "stated_unit": "USD"},
        {"passage_id": 1, "kind": "claim", "quote": "operating margin expanded", "metric": "operating_margin", "direction": "up",
         "stated_value": 0.26, "stated_unit": "pct"},
        {"passage_id": 9, "kind": "risk", "quote": "Revenue grew 24% to $2.5 billion", "metric": "other", "direction": "none",
         "stated_value": None, "stated_unit": None},
    ]
    kept, dropped = L.validate(items, passages)
    assert [k["quote"] for k in kept] == ["Revenue grew 24% to $2.5 billion"]
    assert len(dropped) == 3


def test_llm_summary_number_check():
    allowed = {"1981", "21", "8.3"}
    assert L.numbers_ok("Revenue was $1,981m, up 21% in Q3 2026; margin reached 8.3%.", allowed)
    assert not L.numbers_ok("Revenue was $1,990m.", allowed)


def test_llm_off_without_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    con = db.connect(":memory:")
    x = L.LLM(con, api_key=None)
    assert not x.available
    assert x.extract([(1, "text")], "Example Co", "doc") == ([], [])


TRANSCRIPT = """Example Co Q3 2026 earnings call (fictional test fixture)

Operator: Good afternoon and welcome.

Jane Doe - Chief Executive Officer: Revenue grew to $1,000 million this quarter. Margins are improving quarter over quarter.

Question-and-answer session

John Roe - Analyst: How should we think about costs?
"""


def test_transcript_end_to_end():
    con = db.connect(":memory:")
    pipeline.ingest_file(con, TRANSCRIPT.encode(), "example-q3-2026-transcript.txt", kind="transcript", period_end="2026-09-30")
    doc = ingest.parse_text(TRANSCRIPT, "t.txt")
    assert any("Jane Doe" in p.section for p in doc.passages)
    # give the workspace the figures a filing would provide, then analyse
    rows = [{"doc_id": 1, "passage_id": None, "method": "xbrl", "concept": c, "concept_rank": 0, "metric": k, "label": k,
             "period_start": None, "period_end": e, "months": 3, "value": v, "unit": "USD", "row_idx": None, "col_idx": None, "anchor": None}
            for k, c, e, v in [("revenue", "Revenues", "2026-09-30", 1000e6), ("revenue", "Revenues", "2026-06-30", 950e6),
                               ("operating_income", "OperatingIncomeLoss", "2026-09-30", 60e6),
                               ("operating_income", "OperatingIncomeLoss", "2026-06-30", 68e6),
                               ("gross_profit", "GrossProfit", "2026-09-30", 400e6), ("gross_profit", "GrossProfit", "2026-06-30", 390e6),
                               ("net_income", "NetIncomeLoss", "2026-09-30", 30e6), ("net_income", "NetIncomeLoss", "2026-06-30", 38e6)]]
    db.insert_rows(con, "figures", rows)
    pipeline.analyze(con, company="Example Co")
    v = dict(con.execute("SELECT metric, verdict FROM claims").fetchall())
    assert v.get("revenue") == "Matches filing"
    assert v.get("margin") == "Contradicted"  # gross, operating and net margin all fell quarter over quarter


def test_pdf_ingest_keeps_pages():
    pytest.importorskip("reportlab")
    from io import BytesIO
    from reportlab.pdfgen import canvas
    buf = BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(72, 720, "Example Co investor presentation (fictional test fixture)")
    c.showPage()
    c.drawString(72, 720, "For the full year ending December 31, 2026, Example Co expects to report:")
    c.drawString(72, 700, "Revenue in the range of $4,000 million to $4,100 million.")
    c.save()
    doc = ingest.load(buf.getvalue(), "example-deck.pdf")
    assert doc.fmt == "pdf" and max(p.page for p in doc.passages) == 2
    con = db.connect(":memory:")
    pipeline.ingest_file(con, buf.getvalue(), "example-deck.pdf", kind="presentation")
    pipeline.analyze(con)
    g = con.execute("SELECT metric_label, low, high, target_period FROM guidance").fetchall()
    assert g == [("Revenue", 4000e6, 4100e6, "FY 2026")]


class _FakeBlock:
    type = "text"

    def __init__(self, text):
        self.text = text


class _FakeResp:
    stop_reason = "end_turn"

    def __init__(self, text):
        self.content = [_FakeBlock(text)]


def test_llm_items_flow_through_the_same_checks(monkeypatch):
    """A fake Claude returns one real claim, one invented quote and one guidance item; only checked items land."""
    import json as _json
    calls = []

    class FakeMessages:
        def create(self, **kw):
            calls.append(kw)
            pid = int(kw["messages"][0]["content"].split("[")[1].split("]")[0])
            return _FakeResp(_json.dumps({"items": [
                {"passage_id": pid, "kind": "claim", "quote": "Margins are improving quarter over quarter.", "metric": "margin",
                 "direction": "up", "stated_value": None, "stated_unit": None, "guidance_low": None, "guidance_high": None,
                 "guidance_metric": None, "guidance_period": None, "risk_theme": None},
                {"passage_id": pid, "kind": "claim", "quote": "Operating margin hit a record 30%.", "metric": "operating_margin",
                 "direction": "up", "stated_value": 0.30, "stated_unit": "pct", "guidance_low": None, "guidance_high": None,
                 "guidance_metric": None, "guidance_period": None, "risk_theme": None},
                {"passage_id": pid, "kind": "guidance", "quote": "We now see revenue of about $4.2 billion next year.", "metric": "revenue",
                 "direction": "none", "stated_value": None, "stated_unit": None, "guidance_low": 4.2e9, "guidance_high": 4.2e9,
                 "guidance_metric": "Revenue", "guidance_period": "FY 2027", "risk_theme": None}]}))

    class FakeClient:
        beta = type("B", (), {"messages": FakeMessages()})()

    con = db.connect(":memory:")
    text = "Margins are improving quarter over quarter. We now see revenue of about $4.2 billion next year."
    pipeline.ingest_file(con, text.encode(), "call.txt", kind="transcript", period_end="2026-09-30")
    x = L.LLM(con, api_key="test-key")
    x._client = FakeClient()
    kept, dropped = x.extract([(1, text)], "Example Co", "call")
    assert [k["kind"] for k in kept] == ["claim", "guidance"] and len(dropped) == 1
    assert calls[0]["model"] == L.MODEL and calls[0]["output_config"]["format"]["type"] == "json_schema"
    again, _ = x.extract([(1, text)], "Example Co", "call")  # answered from the SQLite cache
    assert len(calls) == 1 and len(again) == 2
