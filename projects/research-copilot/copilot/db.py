"""SQLite financial database: documents, passages, figures, metrics, guidance, risks, claims.

One file holds a whole research workspace, so the Streamlit app, the report and checks.py all
read the same numbers. Every analytical row carries doc_id and passage_id (and for figures the
table row and column), which is what makes each number clickable back to its source.
"""
from __future__ import annotations

import json
import sqlite3

import pandas as pd

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
  id INTEGER PRIMARY KEY, name TEXT, kind TEXT, title TEXT, filed TEXT, period_end TEXT,
  source_url TEXT, fmt TEXT, n_passages INTEGER, raw BLOB
);
CREATE TABLE IF NOT EXISTS passages (
  id INTEGER PRIMARY KEY, doc_id INTEGER REFERENCES documents(id), ord INTEGER, kind TEXT,
  section TEXT, page INTEGER, text TEXT, rows_json TEXT, unit REAL, periods_json TEXT, anchor TEXT, bold INTEGER
);
CREATE INDEX IF NOT EXISTS ix_passages_doc ON passages(doc_id, ord);
CREATE TABLE IF NOT EXISTS figures (
  id INTEGER PRIMARY KEY, doc_id INTEGER, passage_id INTEGER, method TEXT, concept TEXT,
  concept_rank INTEGER, metric TEXT, label TEXT, period_start TEXT, period_end TEXT, months INTEGER,
  value REAL, unit TEXT, row_idx INTEGER, col_idx INTEGER, anchor TEXT
);
CREATE INDEX IF NOT EXISTS ix_figures_metric ON figures(metric, period_end, months);
CREATE TABLE IF NOT EXISTS metrics (
  id INTEGER PRIMARY KEY, metric TEXT, label TEXT, period TEXT, period_end TEXT, months INTEGER,
  value REAL, unit TEXT, method TEXT, formula TEXT, figure_ids TEXT, doc_id INTEGER, passage_id INTEGER,
  n_agree INTEGER, n_sources INTEGER
);
CREATE TABLE IF NOT EXISTS guidance (
  id INTEGER PRIMARY KEY, doc_id INTEGER, passage_id INTEGER, metric_label TEXT, metric_key TEXT,
  target_period TEXT, target_end TEXT, target_months INTEGER, low REAL, high REAL, unit TEXT,
  stated_prior_low REAL, stated_prior_high REAL, quote TEXT, method TEXT
);
CREATE TABLE IF NOT EXISTS risks (
  id INTEGER PRIMARY KEY, doc_id INTEGER, passage_id INTEGER, heading TEXT, category TEXT,
  source_kind TEXT, status TEXT, method TEXT
);
CREATE TABLE IF NOT EXISTS claims (
  id INTEGER PRIMARY KEY, doc_id INTEGER, passage_id INTEGER, quote TEXT, metric TEXT, direction TEXT,
  stated_value REAL, basis TEXT, verdict TEXT, explanation TEXT, evidence_json TEXT, method TEXT
);
CREATE TABLE IF NOT EXISTS llm_calls (
  id INTEGER PRIMARY KEY, ts TEXT, day TEXT, purpose TEXT, input_hash TEXT, ok INTEGER, note TEXT,
  response TEXT
);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
"""


def connect(path: str = ":memory:") -> sqlite3.Connection:
    con = sqlite3.connect(path, check_same_thread=False)
    con.executescript(SCHEMA)
    return con


def reset_analysis(con):
    for t in ("metrics", "guidance", "risks", "claims"):
        con.execute(f"DELETE FROM {t}")
    con.commit()


def add_document(con, doc, keep_raw=False) -> int:
    cur = con.execute(
        "INSERT INTO documents(name, kind, title, filed, period_end, source_url, fmt, n_passages, raw) VALUES (?,?,?,?,?,?,?,?,?)",
        (doc.name, doc.kind, doc.title, doc.filed, doc.period_end, doc.source_url, doc.fmt, len(doc.passages),
         doc.raw if keep_raw else None))
    doc_id = cur.lastrowid
    order_to_id = {}
    for p in doc.passages:
        c = con.execute(
            "INSERT INTO passages(doc_id, ord, kind, section, page, text, rows_json, unit, periods_json, anchor, bold) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (doc_id, p.order, p.kind, p.section, p.page, p.text, json.dumps(p.rows) if p.rows else None, p.unit,
             json.dumps(p.periods) if p.periods else None, p.anchor, int(bool(p.bold))))
        order_to_id[p.order] = c.lastrowid
    con.commit()
    return doc_id, order_to_id


def df(con, sql, params=()):
    return pd.read_sql_query(sql, con, params=params)


def insert_rows(con, table, rows):
    if not rows:
        return
    cols = list(rows[0].keys())
    con.executemany(f"INSERT INTO {table}({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                    [tuple(r.get(c) for c in cols) for r in rows])
    con.commit()


def set_meta(con, key, value):
    con.execute("INSERT OR REPLACE INTO meta(key, value) VALUES (?, ?)", (key, json.dumps(value)))
    con.commit()


def get_meta(con, key, default=None):
    r = con.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    return json.loads(r[0]) if r else default
