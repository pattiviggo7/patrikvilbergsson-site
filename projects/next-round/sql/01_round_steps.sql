-- v_round_steps: every equity round next to the round before it.
-- Window function LAG pairs each round with the company's previous round, so
-- the gap between rounds and the stage transition can be read off one row.
DROP VIEW IF EXISTS v_round_steps;
CREATE VIEW v_round_steps AS
SELECT
    r.round_id,
    r.company_id,
    r.stage_id,
    s.stage_name,
    r.round_date,
    CAST(strftime('%Y', r.round_date) AS INTEGER)                        AS round_year,
    r.amount_usd_m,
    LAG(r.stage_id)   OVER w                                             AS prev_stage_id,
    LAG(r.round_date) OVER w                                             AS prev_round_date,
    (julianday(r.round_date) - julianday(LAG(r.round_date) OVER w)) / 30.4375 AS months_since_prev
FROM rounds r
JOIN stages s ON s.stage_id = r.stage_id
WHERE r.deal_type = 'Equity'
WINDOW w AS (PARTITION BY r.company_id ORDER BY r.round_date, r.stage_id);
