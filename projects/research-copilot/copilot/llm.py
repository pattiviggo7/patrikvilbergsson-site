"""The LLM reader: Claude finds what rules miss, and code checks everything it returns.

Claude is asked for structured JSON (claims, guidance, risks) from numbered passages. Nothing it
returns is trusted as is:
* the quote must appear word for word in the passage it names, or the item is dropped
* every number it reports (a stated value, a guidance bound) must appear in that quote
* it never sets a verdict: claims go through the same checker as rule-found claims
For the written summary, every number in Claude's text must come from the computed figures;
otherwise the rule-based summary is used. With no API key, the app runs on rules alone.

Cost controls: answers are cached by input hash in SQLite, a daily call cap applies
(RC_DAILY_CAP, default 150), and extraction runs at low effort.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from datetime import datetime, timezone

MODEL = os.environ.get("RC_MODEL", "claude-opus-5-5")
DAILY_CAP = int(os.environ.get("RC_DAILY_CAP", "150"))
METRIC_ENUM = ["revenue", "gross_margin", "operating_margin", "net_margin", "margin", "operating_income", "net_income",
               "adj_ebitda", "adj_ebitda_margin", "ebitda_margin", "fcf", "fcf_margin", "cfo", "other"]

EXTRACT_SCHEMA = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "passage_id": {"type": "integer"},
                    "kind": {"type": "string", "enum": ["claim", "guidance", "risk"]},
                    "quote": {"type": "string"},
                    "metric": {"type": "string", "enum": METRIC_ENUM},
                    "direction": {"type": "string", "enum": ["up", "down", "level", "none"]},
                    "stated_value": {"type": ["number", "null"]},
                    "stated_unit": {"type": ["string", "null"], "enum": ["pct", "USD", None]},
                    "guidance_low": {"type": ["number", "null"]},
                    "guidance_high": {"type": ["number", "null"]},
                    "guidance_metric": {"type": ["string", "null"]},
                    "guidance_period": {"type": ["string", "null"]},
                    "risk_theme": {"type": ["string", "null"]},
                },
                "required": ["passage_id", "kind", "quote", "metric", "direction", "stated_value", "stated_unit",
                             "guidance_low", "guidance_high", "guidance_metric", "guidance_period", "risk_theme"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["items"],
    "additionalProperties": False,
}

EXTRACT_SYSTEM = """You are a careful equity research assistant. You read numbered passages from a
company's filings, earnings releases or call transcripts and pull out three kinds of items:

claim: management describing how a financial metric moved or what level it reached
  ("operating margin expanded", "margins are improving", "revenue grew 24% to $2.5 billion").
guidance: a forward looking range or point for a metric and period.
risk: a headwind or risk that management itself raises (not legal boilerplate).

Rules:
- quote must be copied exactly from the passage, one sentence, with no edits.
- Give numbers in full units: $1.2 billion is 1200000000, 26% is 0.26 with stated_unit "pct".
- guidance_low and guidance_high are in dollars; guidance_period is like "Q4 2026" or "FY 2026".
- Use metric "margin" when no specific margin is named, "other" when none fits.
- Skip forward-looking statement disclaimers and anything not said by the company.
- Return an empty list if a passage has nothing relevant."""


def _norm(s: str) -> str:
    s = (s or "").replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"').replace("\u2014", "-").replace("\u2013", "-")
    return re.sub(r"\s+", " ", s).strip().lower()


def _digits_in(value, text) -> bool:
    """Is this number written in the text, in any usual form ($2.5 billion, 2,500, 26%)?"""
    if value is None:
        return True
    t = _norm(text).replace(",", "")
    forms = set()
    for scale in (1, 1e3, 1e6, 1e9, 0.01):
        v = abs(value) / scale
        for nd in (0, 1, 2):
            s = f"{v:.{nd}f}"
            if s.endswith(".0") or s.endswith(".00"):
                s = s.split(".")[0]
            forms.add(s)
    return any(re.search(r"(?<![\d.])" + re.escape(f) + r"(?![\d])", t) for f in forms if f not in ("0",))


def validate(items, passages_by_id):
    kept, dropped = [], []
    for it in items:
        p = passages_by_id.get(it.get("passage_id"))
        q = it.get("quote", "")
        if p is None or len(q) < 15 or _norm(q) not in _norm(p):
            dropped.append((it, "quote not found in passage")); continue
        nums = [it.get("stated_value")] if it["kind"] == "claim" else []
        if it["kind"] == "guidance":
            nums = [it.get("guidance_low"), it.get("guidance_high")]
            if it.get("guidance_low") is None:
                dropped.append((it, "guidance without a number")); continue
        if not all(_digits_in(n, q) for n in nums):
            dropped.append((it, "number not in quote")); continue
        kept.append(it)
    return kept, dropped


def numbers_ok(text: str, allowed: set[str]) -> bool:
    """Every number in generated text must be one of the allowed, pre-formatted figures."""
    for m in re.finditer(r"\d[\d,]*(?:\.\d+)?", text):
        tok = m.group(0).rstrip(".,").replace(",", "")
        if tok in allowed:
            continue
        before, after = text[max(0, m.start() - 1):m.start()], text[m.end():m.end() + 2]
        money = before == "$" or re.match(r"\s?(m\b|bn|%|mil|bil)", after)
        if re.fullmatch(r"(19|20)\d\d", tok) and not money:
            continue  # a year
        if re.fullmatch(r"[1-4]", tok) and before in ("Q", "") and not money:
            continue  # a quarter number, as in Q3
        return False
    return True


USAGE_DB = os.environ.get("RC_USAGE_DB") or os.path.join(tempfile.gettempdir(), "rc_llm_usage.db")


def _usage_db():
    import sqlite3
    u = sqlite3.connect(USAGE_DB, timeout=10)
    u.execute("CREATE TABLE IF NOT EXISTS usage (day TEXT PRIMARY KEY, n INTEGER)")
    return u


class LLM:
    def __init__(self, con, api_key: str | None = None):
        self.con = con
        self.key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        self.last_error = None
        self._client = None

    @property
    def available(self) -> bool:
        return bool(self.key)

    def calls_today(self) -> int:
        """Calls made today across every workspace on this server (each upload has its own database,
        so the cap is kept in one shared usage file, not per workspace)."""
        day = datetime.now(timezone.utc).date().isoformat()
        u = _usage_db()
        try:
            row = u.execute("SELECT n FROM usage WHERE day=?", (day,)).fetchone()
        finally:
            u.close()
        return row[0] if row else 0

    def _count_call(self):
        day = datetime.now(timezone.utc).date().isoformat()
        u = _usage_db()
        try:
            u.execute("INSERT INTO usage(day, n) VALUES (?, 1) ON CONFLICT(day) DO UPDATE SET n = n + 1", (day,))
            u.commit()
        finally:
            u.close()

    def _client_(self):
        if self._client is None:
            import anthropic
            self._client = anthropic.Anthropic(api_key=self.key, max_retries=2)
        return self._client

    def _call(self, purpose: str, system: str, user: str, schema: dict | None, effort="low"):
        h = hashlib.sha256((MODEL + purpose + system + user).encode()).hexdigest()
        row = self.con.execute("SELECT response FROM llm_calls WHERE input_hash=? AND ok=1 AND response IS NOT NULL", (h,)).fetchone()
        now = datetime.now(timezone.utc)
        if row:
            return json.loads(row[0])
        if not self.available:
            self.last_error = "no API key"; return None
        if self.calls_today() >= DAILY_CAP:
            self.last_error = "daily cap reached"; return None
        import anthropic
        kwargs = dict(model=MODEL, max_tokens=16000, system=system, messages=[{"role": "user", "content": user}],
                      betas=["server-side-fallback-2026-07-01"], fallbacks="default",
                      output_config={"effort": effort, **({"format": {"type": "json_schema", "schema": schema}} if schema else {})})
        self._count_call()  # counted before the call, so failed calls still use up the cap
        try:
            resp = self._client_().beta.messages.create(**kwargs)
        except anthropic.RateLimitError as e:
            self._log(h, purpose, 0, f"rate limited: {e.__class__.__name__}"); self.last_error = "rate limited"; return None
        except anthropic.APIStatusError as e:
            self._log(h, purpose, 0, f"api error {e.status_code}"); self.last_error = f"API error {e.status_code}"; return None
        except anthropic.APIConnectionError:
            self._log(h, purpose, 0, "connection error"); self.last_error = "connection error"; return None
        if resp.stop_reason == "refusal":
            self._log(h, purpose, 0, "refusal"); self.last_error = "declined"; return None
        text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
        out = json.loads(text) if schema else {"text": text}
        self._log(h, purpose, 1, "ok", json.dumps(out))
        return out

    def _log(self, h, purpose, ok, note, response=None):
        now = datetime.now(timezone.utc)
        self.con.execute("INSERT INTO llm_calls(ts, day, purpose, input_hash, ok, note, response) VALUES (?,?,?,?,?,?,?)",
                         (now.isoformat(), now.date().isoformat(), purpose, h, ok, note, response))
        self.con.commit()

    def extract(self, passages, company: str, doc_title: str, max_chars=14000):
        """passages: list of (id, text). Returns (kept items, dropped items)."""
        by_id = {pid: t for pid, t in passages}
        kept, dropped, chunk, size = [], [], [], 0

        def flush():
            if not chunk:
                return
            user = f"Company: {company}\nDocument: {doc_title}\n\n" + "\n\n".join(f"[{pid}] {t}" for pid, t in chunk)
            res = self._call("extract", EXTRACT_SYSTEM, user, EXTRACT_SCHEMA)
            if res:
                k, d = validate(res.get("items", []), by_id)
                kept.extend(k); dropped.extend(d)

        for pid, t in passages:
            if size + len(t) > max_chars and chunk:
                flush(); chunk, size = [], 0
            chunk.append((pid, t)); size += len(t)
        flush()
        return kept, dropped

    def summary(self, facts: list[str], allowed: set[str], company: str):
        system = ("You write the opening summary of a short equity research note. Use only the facts given. "
                  "Copy every number exactly as written in the facts; add no other numbers. Neutral tone, no "
                  "investment advice, no price targets. Four to six sentences, plain prose, no lists.")
        user = f"Company: {company}\nFacts:\n" + "\n".join(f"- {f}" for f in facts)
        res = self._call("summary", system, user, None, effort="medium")
        if not res:
            return None, self.last_error
        text = res["text"].strip()
        if not numbers_ok(text, allowed):
            return None, "rejected: a number in the draft is not in the computed figures"
        return text, None
