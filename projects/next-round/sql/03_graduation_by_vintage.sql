-- Extract: 24 month graduation rate by stage and vintage (fully observed cohorts only).
SELECT
    stage_name                                   AS from_stage,
    stage_id,
    vintage,
    era,
    COUNT(*)                                     AS cohort_size,
    SUM(graduated_24m)                           AS graduated_24m,
    ROUND(1.0 * SUM(graduated_24m) / COUNT(*), 4) AS graduation_rate_24m,
    CASE WHEN COUNT(*) < 10 THEN 'Small sample' ELSE '' END AS sample_flag
FROM v_stage_cohorts
WHERE observed_24m = 1
GROUP BY stage_name, stage_id, vintage, era
ORDER BY stage_id, vintage;
