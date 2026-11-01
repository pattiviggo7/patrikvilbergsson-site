-- Headline figures quoted on the project page.
SELECT 'companies'        AS metric, COUNT(*) AS value FROM companies
UNION ALL SELECT 'investors',       COUNT(*) FROM investors
UNION ALL SELECT 'equity_rounds',   COUNT(*) FROM rounds WHERE deal_type = 'Equity'
UNION ALL SELECT 'acquisitions',    COUNT(*) FROM rounds WHERE deal_type = 'Acquisition'
UNION ALL SELECT 'equity_capital_usd_m', ROUND(SUM(amount_usd_m), 1) FROM rounds WHERE deal_type = 'Equity'
UNION ALL SELECT 'seed_companies_observed_24m', COUNT(*) FROM v_stage_cohorts WHERE stage_id = 1 AND observed_24m = 1;
