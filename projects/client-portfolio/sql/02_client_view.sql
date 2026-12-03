CREATE VIEW invest.patrik_vilbergsson_V2 AS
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
       h.quantity,
       p.date AS price_date,
       p.value AS price,
       p.variable,
       p.price_type
FROM invest.customer_details c
JOIN invest.account_dim a          
    ON a.client_id  = c.customer_id
JOIN invest.holdings_current h     
    ON h.account_id = a.account_id
JOIN invest.security_masterlist s  
    ON s.ticker     = h.ticker
JOIN invest.pricing_daily_new p    
    ON p.ticker     = h.ticker
WHERE c.customer_id = 128
  AND h.price_type = 'Adjusted'
  AND p.price_type = 'Adjusted';