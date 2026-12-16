# Tableau calculated fields (WHOOP workbook)

Data sources: `data/paths.csv`, `data/peers.csv`, `data/payback.csv`, `data/sensitivity.csv`, `data/scenarios.csv`, `data/headline.csv`.

| Field | Source | Formula | Use |
|---|---|---|---|
| Members needed label | headline | `STR(ROUND([Members Needed],1)) + "M"` | Big number on top |
| Times today | headline | `[Members Needed] / 2.5` | Subtitle "6.8x the 2.5M at the raise" |
| Is WHOOP | peers | `[Kind] = "WHOOP"` | Colour WHOOP gold, peers slate |
| Multiple label | peers | `STR(ROUND([Multiple],1)) + "x"` | Bar labels |
| Paid back | payback | `[Cumulative Cash] >= 0` | Bar colour |
| Payback month | payback | `{ MIN(IF [Cumulative Cash] >= 0 THEN [Month] END) }` | Annotation "month 13" |
| Is payback month | payback | `[Month] = [Payback month]` | Gold bar |
| Base cell | sensitivity | `[Churn] = 0.25 AND [Price] = 440` | Outline the base cell |
