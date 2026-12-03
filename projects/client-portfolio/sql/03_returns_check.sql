SELECT MIN(price_date) AS first_date,
       MAX(price_date) AS last_date,
       COUNT(DISTINCT ticker) AS num_tickers
FROM invest.patrik_vilbergsson_V2;

select e.ticker,
       s.price as p0,
       e.price as p1,
       (e.price - s.price)/s.price as ROR
from (
    select distinct ticker, price_date, price
    from invest.patrik_vilbergsson_V2
    where price_date = '2022-09-08'
) e
join (
    select distinct ticker, price_date, price
    from invest.patrik_vilbergsson_V2
    where price_date = '2021-09-08'
) s
on e.ticker = s.ticker;