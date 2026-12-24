# AI log

Claude (Claude Code) wrote the code and first drafts in this repo. This log records how the work was checked and where the AI was wrong.

| Step | What AI did | How it was checked |
|---|---|---|
| 1. Cleaning | Wrote the SQL pipeline and checks | Same cleaning done separately in pandas: both give 316,981 delivered orders |
| 2. Answers and margin | Wrote the margin SQL and the 12 queries | `tests/crosscheck_pandas.py` recalculates all 12 from the raw files without using the SQL. All match |

## Where AI was wrong
- **Step 1:** the audit first said "9 spellings". Listing the raw values showed 13; 9 is the count after trimming and lowercasing.
- **Step 1:** the first pass linked refunds correctly but did not notice the fixed 6-hour delay, or what it does to the night refund rate. A specific check of refund times found it.
