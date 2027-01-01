# NextEra and Dominion: method

**Question.** NextEra is buying Dominion with its own shares. Are NextEra's existing shareholders better off, and if not, what would have to change?

Neutral format: no rating, recommendation or price target. The deal is pending. Public data only, to 31 December 2026.

## The model

1. **Shares.** 0.8138 NextEra shares for each Dominion share, plus $360 million of cash in total. Dominion's count is the one its own forecast implies for 2027 (net income divided by earnings per share), because it keeps issuing shares until closing.
2. **Earnings.** NextEra alone comes from the NextEra report on this site, Dominion from its forecast in the joint proxy statement. Closing is assumed at the end of 2027, so 2028 is the first full year.
3. **Costs.** Deal costs of $500 million and the cash payment are borrowed. The $2.25 billion of customer bill credits is spread evenly over two years, as in the companies' pro forma accounts. Interest is charged on all three.
4. **Accounting.** Goodwill is not written down each year, and regulated plant is not marked up, so there is no extra depreciation.
5. **Earnings test.** Combined earnings per share against NextEra alone, before and after the credits.
6. **Value test.** Each company's 2028 earnings keep the multiple they had on 15 May 2026, the last prices without the deal in them. One time costs come off and the rest is divided by all shares. Savings are valued at the combined multiple, as if they lasted for ever.
7. **Solve backwards.** The Dominion multiple, the yearly savings, the earnings lift and the exchange ratio at which NextEra's holders break even.

## What was tested

Eight versions: NextEra's management forecast, cautious forecasts, more Dominion shares, the announcement day share count, two larger or slower credit packages, and no credits. Before credits the deal always adds to earnings per share. A NextEra share is always worth less (5.0% to 6.5%) when nothing improves.

## Known limits

* The bill credits are still being negotiated. The base case uses the signed amount.
* A lower borrowing cost for Dominion and faster growth are left out of the base case because neither has a published dollar figure. The page shows how much of either is needed.
* Keeping both multiples unchanged is a test, not a forecast. The market may value the combined company differently, and the deal board lets a reader change it.
* Savings at a regulated utility are usually passed to customers at the next rate case, so the break even savings are a floor.
* The NextEra report on this site puts the 2028 gain at 3.2%. This model is stricter: more Dominion shares and interest on the credits.

## Rebuild

    python3 data/build_inputs.py && python3 build_model.py && python3 site/build_page.py
    python3 ../site/shell.py
    python3 checks.py
