-- Extract: equity rounds and capital raised by year and stage (context visual).
SELECT
    CAST(strftime('%Y', r.round_date) AS INTEGER) AS round_year,
    s.stage_name,
    s.stage_order,
    COUNT(*)                                      AS rounds,
    ROUND(SUM(r.amount_usd_m), 1)                 AS capital_usd_m
FROM rounds r
JOIN stages s ON s.stage_id = r.stage_id
WHERE r.deal_type = 'Equity'
GROUP BY round_year, s.stage_name, s.stage_order
ORDER BY round_year, s.stage_order;
