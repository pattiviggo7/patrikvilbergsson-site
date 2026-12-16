# Tableau Public build spec: WHOOP $10.1B

Colours (site palette): navy #101B2B, off-white #F3F0E9 background, gold #C5A46D (WHOOP and "needed" only), slate #263B54 (peers, today's pace), muted text #4B5A6C. Font: Tableau Book, titles bold.

Dashboard: **Size Automatic**, vertical layout, title "What has to be true for WHOOP to be worth $10.1B?".

1. **BAN (headline.csv).** Text: "17.0M members needed by 2030" large gold, next to "10.4M at today's pace", "1.8x the pace", "2.90M net new" and "1.57M a year". Answers: what is the one number.
2. **Path (paths.csv).** Line: Year (continuous) on Columns, Members on Rows, Series on Colour (Needed gold solid, Today's pace slate dashed). Title: "The path $10.1B needs runs just above today's pace". Label end points.
3. **Payback (payback.csv).** Bars: Month on Columns, Cumulative Cash on Rows, colour by Paid back (grey below zero, slate above, gold at the payback month). Title: "A new member pays back in month 13" (expected cash, counting members who leave).
4. **Peers (peers.csv).** Horizontal bars: Company on Rows sorted by Multiple descending, Multiple on Columns, colour Is WHOOP. Title: "WHOOP is priced closer to Oura than to Garmin or Peloton".
5. **Sensitivity (sensitivity.csv).** Highlight table: Churn on Rows, Price on Columns, Members Needed as text and colour (sequential slate). Title: "Higher churn needs millions more members; a higher price needs millions fewer".

Every chart has a one line caption naming the source: "Public facts (WHOOP, Garmin, Peloton releases) and labelled estimates. Not investment advice."
