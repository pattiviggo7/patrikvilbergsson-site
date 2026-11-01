-- Extract: 24 month graduation rate by stage and era (fully observed cohorts only).
SELECT
    stage_name                                   AS from_stage,
    stage_id,
    era,
    MIN(vintage)                                 AS first_vintage,
    MAX(vintage)                                 AS last_vintage,
    COUNT(*)                                     AS cohort_size,
    SUM(graduated_24m)                           AS graduated_24m,
    ROUND(1.0 * SUM(graduated_24m) / COUNT(*), 4) AS graduation_rate_24m
FROM v_stage_cohorts
WHERE observed_24m = 1
GROUP BY stage_name, stage_id, era
ORDER BY stage_id, first_vintage;
