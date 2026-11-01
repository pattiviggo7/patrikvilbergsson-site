-- Star schema for the fictional venture dataset.
-- One fact table (rounds) with three dimensions (companies, investors, stages).
-- All relationships are one to many from the dimension to the fact.
DROP TABLE IF EXISTS rounds;
DROP TABLE IF EXISTS companies;
DROP TABLE IF EXISTS investors;
DROP TABLE IF EXISTS stages;

CREATE TABLE companies (
    company_id    TEXT PRIMARY KEY,
    company_name  TEXT NOT NULL,
    sector        TEXT NOT NULL,
    hq_region     TEXT NOT NULL,
    year_founded  INTEGER NOT NULL,
    status        TEXT NOT NULL CHECK (status IN ('Active', 'Acquired', 'Shut Down')),
    status_date   TEXT            -- ISO date, NULL while Active
);

CREATE TABLE investors (
    investor_id   TEXT PRIMARY KEY,
    investor_name TEXT NOT NULL,
    investor_type TEXT NOT NULL,
    hq_region     TEXT NOT NULL
);

CREATE TABLE stages (
    stage_id      INTEGER PRIMARY KEY,
    stage_name    TEXT NOT NULL,
    stage_order   INTEGER NOT NULL
);

CREATE TABLE rounds (
    round_id          TEXT PRIMARY KEY,
    company_id        TEXT NOT NULL REFERENCES companies (company_id),
    stage_id          INTEGER REFERENCES stages (stage_id),      -- NULL for acquisitions
    round_date        TEXT NOT NULL,                             -- ISO date
    amount_usd_m      REAL NOT NULL,
    post_money_usd_m  REAL,
    lead_investor_id  TEXT REFERENCES investors (investor_id),   -- NULL for acquisitions
    deal_type         TEXT NOT NULL CHECK (deal_type IN ('Equity', 'Acquisition'))
);

CREATE INDEX ix_rounds_company ON rounds (company_id, round_date);
