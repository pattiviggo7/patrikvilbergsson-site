-- Extract: median months between rounds, by the year the later round was raised.
-- SQLite has no MEDIAN, so ROW_NUMBER and COUNT over the same window find the
-- middle row (or the two middle rows, averaged, when the count is even).
WITH steps AS (
    SELECT
        round_year,
        (SELECT stage_name FROM stages WHERE stage_id = prev_stage_id) || ' to ' || stage_name AS transition,
        stage_id,
        months_since_prev,
        ROW_NUMBER() OVER (PARTITION BY round_year, stage_id ORDER BY months_since_prev) AS rn,
        COUNT(*)     OVER (PARTITION BY round_year, stage_id)                            AS n
    FROM v_round_steps
    WHERE prev_stage_id = stage_id - 1
)
SELECT
    transition,
    stage_id                                         AS to_stage_id,
    round_year,
    MAX(n)                                           AS rounds,
    ROUND(AVG(months_since_prev), 1)                 AS median_months,
    CASE WHEN MAX(n) < 10 THEN 'Small sample' ELSE '' END AS sample_flag
FROM steps
WHERE rn IN ((n + 1) / 2, (n + 2) / 2)
GROUP BY transition, stage_id, round_year
ORDER BY stage_id, round_year;
