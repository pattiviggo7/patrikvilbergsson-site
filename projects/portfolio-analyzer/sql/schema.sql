-- Historical price store for the Portfolio Analyzer (SQLite).
-- Built by projects/portfolio-analyzer/build_db.py from the same public files as data.js.
-- Prices are total return index levels (dividends and coupons reinvested), base 100 at June 1990.
-- Returns are never stored: they are derived from prices with a window function (view monthly_returns),
-- so the database holds one source of truth.

PRAGMA foreign_keys = ON;

DROP VIEW IF EXISTS monthly_returns;
DROP VIEW IF EXISTS annual_returns;
DROP TABLE IF EXISTS prices;
DROP TABLE IF EXISTS treasury_yields;
DROP TABLE IF EXISTS assets;

CREATE TABLE assets (
    asset_key   TEXT PRIMARY KEY,
    label       TEXT NOT NULL,
    asset_group TEXT NOT NULL,
    source      TEXT NOT NULL,
    is_cash     INTEGER NOT NULL DEFAULT 0 CHECK (is_cash IN (0, 1))
);

CREATE TABLE prices (
    asset_key   TEXT NOT NULL REFERENCES assets(asset_key),
    month       TEXT NOT NULL CHECK (month GLOB '[12][0-9][0-9][0-9]-[01][0-9]'),
    index_level REAL NOT NULL CHECK (index_level > 0),
    PRIMARY KEY (asset_key, month)
);

-- Raw FRED yields, kept so the bond price rebuild can be audited.
CREATE TABLE treasury_yields (
    month TEXT PRIMARY KEY,
    gs10  REAL NOT NULL,
    gs2   REAL NOT NULL
);

-- Monthly total return in percent, derived from consecutive index levels.
CREATE VIEW monthly_returns AS
SELECT asset_key,
       month,
       100.0 * (index_level / LAG(index_level) OVER (PARTITION BY asset_key ORDER BY month) - 1) AS return_pct
FROM prices;

-- Calendar year returns, compounding the monthly returns (only full years).
CREATE VIEW annual_returns AS
SELECT asset_key,
       substr(month, 1, 4) AS year,
       100.0 * (EXP(SUM(LN(1 + return_pct / 100.0))) - 1) AS return_pct,
       COUNT(*) AS months
FROM monthly_returns
WHERE return_pct IS NOT NULL
GROUP BY asset_key, substr(month, 1, 4)
HAVING COUNT(*) = 12;
