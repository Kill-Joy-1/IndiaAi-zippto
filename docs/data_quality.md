# M1: Data quality

## Issues found
Counts are raw rows, and one row can have several issues, so they do not add up.

| Issue | Raw rows | Fix |
|---|---:|---|
| City spelled a non-standard way | 102,359 | Trim, lowercase, map 13 raw spellings to 4 cities |
| Timestamp in UTC, not IST | 102,224 | Add 5h30m |
| Duplicate order rows | 3,702 | Keep one row per `order_id` |
| Refunds stored as negative rows | 10,128 | Move to own table, link to the original order |
| Test orders | 917 | Remove |
| Cancelled orders | 8,793 | Exclude (questions ask for delivered orders) |

## Before and after

| Step | Removed | Rows left |
|---|---:|---:|
| Raw rows | | 340,249 |
| Remove duplicates | 3,702 | 336,547 |
| Remove test orders | 900 | 335,647 |
| Move refunds to own table | 10,005 | 325,642 |
| Exclude cancelled | 8,661 | **316,981** |

Test, refund and cancelled counts are lower here because their duplicates went in the first step.

## Why we trust the fixes

**UTC.** 1,547 duplicated orders appear once with a `Z` timestamp and once without. The gap is exactly 330 minutes in every pair, which shows `Z` rows are UTC and the others are IST. After the fix, both source systems also have nearly the same hourly pattern.
Without the fix, 8,769 of the 29,343 night orders are missed and 3,302 day orders are wrongly counted as night.

**Duplicates.** A plain `DISTINCT` finds only 1,133 of 3,702. The others differ in city spelling, time format or both. Once those are standardised, all copies agree on every value, so the choice of which to keep changes nothing.

**Refunds.** Every refund is stamped exactly 6 hours after its order. No night order's refund is therefore stamped at night. Grouping refunds by their own time would give a night refund rate of 3.63%, built entirely from day orders. Linked to the original order, it is 2.72%.

## Judgement calls
- **Duplicates = 3,702** counts all raw rows, including 17 duplicate test rows and 123 duplicate refund rows. Delivered non-test orders alone would be 3,461.
- **Most refunds are partial**, so a refunded order still counts as delivered and the refund is subtracted from GMV.

## Not errors, but easy to misread
- The delivery promise is **15 minutes at night and 10 by day**. Night's better on-time rate (80.3% vs 66.6%) reflects an easier target: only 28.4% of night orders arrive within 10 minutes.
