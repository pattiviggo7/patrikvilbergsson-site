-- Extract: median months between rounds by transition and by the period in which
-- the later round was raised. 2014 and 2015 are left out because the dataset starts
-- in 2014, so those years can only contain unusually quick follow ons.
WITH steps AS (
    SELECT
        (SELECT stage_name FROM stages WHERE stage_id = prev_stage_id) || ' to ' || stage_name AS transition,
        stage_id,
        CASE WHEN round_year <= 2021 THEN '2016 to 2021'
             WHEN round_year <= 2023 THEN '2022 to 2023'
             ELSE '2024 to 2026' END AS period,
        months_since_prev
    FROM v_round_steps
    WHERE prev_stage_id = stage_id - 1 AND round_year >= 2016
),
ranked AS (
    SELECT *,
        ROW_NUMBER() OVER (PARTITION BY stage_id, period ORDER BY months_since_prev) AS rn,
        COUNT(*)     OVER (PARTITION BY stage_id, period)                            AS n
    FROM steps
)
SELECT
    transition,
    stage_id                         AS to_stage_id,
    period,
    MAX(n)                           AS rounds,
    ROUND(AVG(months_since_prev), 1) AS median_months
FROM ranked
WHERE rn IN ((n + 1) / 2, (n + 2) / 2)
GROUP BY transition, stage_id, period
ORDER BY stage_id, period;
