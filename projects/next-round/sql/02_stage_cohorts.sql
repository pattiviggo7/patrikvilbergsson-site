-- v_stage_cohorts: one row per company per stage reached (Seed to Series C),
-- with the date it reached the next stage and whether that fell inside 24 months.
-- "Observed" is 1 only when 24 months have passed by the snapshot date, which keeps
-- recent cohorts from looking worse simply because they have not had time yet.
DROP VIEW IF EXISTS v_stage_cohorts;
CREATE VIEW v_stage_cohorts AS
WITH params AS (SELECT '2026-09-30' AS snapshot),
firsts AS (
    SELECT company_id, stage_id, MIN(round_date) AS reached_date
    FROM rounds
    WHERE deal_type = 'Equity'
    GROUP BY company_id, stage_id
)
SELECT
    f.company_id,
    f.stage_id,
    s.stage_name,
    f.reached_date,
    CAST(strftime('%Y', f.reached_date) AS INTEGER)                    AS vintage,
    CASE
        WHEN CAST(strftime('%Y', f.reached_date) AS INTEGER) <= 2019 THEN 'Pre boom (2014 to 2019)'
        WHEN CAST(strftime('%Y', f.reached_date) AS INTEGER) <= 2021 THEN 'Boom (2020 to 2021)'
        ELSE 'Reset (2022 onward)'
    END                                                                AS era,
    n.reached_date                                                     AS next_stage_date,
    (julianday(n.reached_date) - julianday(f.reached_date)) / 30.4375  AS months_to_next,
    CASE WHEN date(f.reached_date, '+24 months') <= p.snapshot THEN 1 ELSE 0 END AS observed_24m,
    CASE WHEN n.reached_date IS NOT NULL
          AND n.reached_date <= date(f.reached_date, '+24 months') THEN 1 ELSE 0 END AS graduated_24m
FROM firsts f
JOIN stages s ON s.stage_id = f.stage_id
LEFT JOIN firsts n ON n.company_id = f.company_id AND n.stage_id = f.stage_id + 1
CROSS JOIN params p
WHERE f.stage_id <= 4;
