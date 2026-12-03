# One Client, Four Stocks: A Portfolio Review (SQL, Excel and Tableau)

Course database from Business Insights through Data (Hult International Business School): a teaching client (customer 128) with real daily adjusted market prices, snapshot 9 September 2022. The database names its clients after real students, so no names or emails are published here.

```
python3 build.py <folder with the course database CSVs>   # writes data/holdings_snapshot.csv and data/prices_daily.csv (not needed to run the checks)
python3 checks.py                                           # recomputes every number on client-portfolio.html; must end "All checks tie."
```

* `sql/01_client_holdings.sql` joins customers, accounts, holdings and the security master and values each position.
* `sql/02_client_view.sql` creates the view with every daily adjusted price for the client's holdings.
* `sql/03_returns_check.sql` date range and a one year return check on the view. The window function queries for returns, sigma, mu over sigma and the ED screen are described on the project page.
* Pipeline: MySQL view, exported to CSV, checked and given derived fields in Excel, then loaded into Tableau Public.
* Dashboard: https://public.tableau.com/app/profile/patrik.vilbergsson/viz/BojanasPortfolio/BojanasportfolioAssetsperformanceandrisk
