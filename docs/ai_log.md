# AI log

Claude (Claude Code) wrote the code and first drafts in this repo. This log records how the work was checked and where the AI was wrong.

| Step | What AI did | How it was checked |
|---|---|---|
| 1. Cleaning | Wrote the SQL pipeline and checks | Same cleaning done separately in pandas: both give 316,981 delivered orders |
| 2. Answers and margin | Wrote the margin SQL and the 12 queries | `tests/crosscheck_pandas.py` recalculates all 12 from the raw files without using the SQL. All match |
| 3. Experiment | Wrote the analysis | A bootstrap and a regression with controls agree with the main result. Group rates match question 12, which was checked in pandas |
| 4. Dashboard and simulator | Wrote the app | `tests/test_app.py` compares the filtered figures with the answer table. `tests/test_model.py` compares the simulator with real totals (−₹6,572 vs −₹6,576 a night with the fee on) |

## Where AI was wrong
- **Step 1:** the audit first said "9 spellings". Listing the raw values showed 13; 9 is the count after trimming and lowercasing.
- **Step 1:** the first pass linked refunds correctly but did not notice the fixed 6-hour delay, or what it does to the night refund rate. A specific check of refund times found it.
- **Step 3:** the first pass checked group size, city and past orders, and missed that the free-delivery group signed up about 3 days more recently (p = 0.009). Checking signup date found it. Adjusting for it does not change the result.
- **Step 3:** the first pass said the lift was "about 0% by week 8" without an interval. The true figure could be roughly -7% to +7%, so the claim now rests on the trend across all 8 weeks.
- **Step 4:** the first simulator put a whole city's orders through one store, over 100 a night, and called that the best plan. The busiest store-night on record had 66. A capacity limit now stops it.
- **Step 4:** the text above the stress test implied the recommended plan would survive setbacks. The table showed that a 10% to 15% setback turns it into a small loss. The text now says so.
