-- Extract: cumulative share of Seed companies that have raised a Series A,
-- by months since the Seed round (0 to 48), for each era.
-- A recursive CTE builds the month axis. At month m only companies seeded at
-- least m months before the snapshot are counted, so the curve is never diluted
-- by companies that have not had m months yet.
WITH RECURSIVE months(m) AS (
    SELECT 0 UNION ALL SELECT m + 1 FROM months WHERE m < 48
)
SELECT
    c.era,
    months.m                                                    AS months_since_seed,
    COUNT(*)                                                    AS companies_at_risk,
    SUM(CASE WHEN c.next_stage_date IS NOT NULL
              AND c.next_stage_date <= date(c.reached_date, '+' || months.m || ' months')
             THEN 1 ELSE 0 END)                                 AS reached_series_a,
    ROUND(1.0 * SUM(CASE WHEN c.next_stage_date IS NOT NULL
              AND c.next_stage_date <= date(c.reached_date, '+' || months.m || ' months')
             THEN 1 ELSE 0 END) / COUNT(*), 4)                  AS cumulative_share
FROM v_stage_cohorts c
JOIN months ON date(c.reached_date, '+' || months.m || ' months') <= '2026-09-30'
WHERE c.stage_id = 1
GROUP BY c.era, months.m
ORDER BY c.era, months.m;
