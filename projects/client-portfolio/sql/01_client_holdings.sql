SELECT c.customer_id,
       c.full_name,
       c.customer_location,
       a.account_id,
       a.opt38_desc AS account_type,
       h.ticker,
       s.security_name,
       s.sec_type,
       s.major_asset_class,
       s.minor_asset_class,
       h.date AS price_date,
       h.value AS price,
       SUM(h.quantity) AS quantity,
       ROUND(SUM(h.value * h.quantity), 2) AS AUM
FROM invest.customer_details c
JOIN invest.account_dim a         ON a.client_id  = c.customer_id
JOIN invest.holdings_current h    ON h.account_id = a.account_id
JOIN invest.security_masterlist s ON s.ticker     = h.ticker
WHERE c.customer_id = 128
GROUP BY c.customer_id,
         c.full_name,
         c.customer_location,
         a.account_id,
         a.opt38_desc,
         h.ticker,
         s.security_name,
         s.sec_type,
         s.major_asset_class,
         s.minor_asset_class,
         h.date,
         h.value
ORDER BY a.account_id,
         AUM DESC;