# Findings and recommendations

**Decision:** Start with São Paulo → Rio de Janeiro, especially the March 2018 purchase cohort. Ask for carrier scans, parcel-level milestones, and the promise-setting rules before assigning fault or changing sellers.

## 1. Measure the problem at order grain

| Metric | Result |
|---|---:|
| Raw order records | 99,441 |
| Eligible delivered, single-seller orders | 82,370 |
| Delivered on or before personal estimate | 76,458 (92.82%) |
| Delivered after estimate | 5,912 (7.18%) |
| Delivered 7 or more calendar days late | 3,164 (3.84% of eligible orders) |
| Mean days overdue, late orders only | 11.05 days |
| Average elapsed / estimated delivery time | 13.14 / 25.14 calendar days |

“On time” compares two calendar dates. It is not a promised timestamp, a working-days commitment, or on-time-in-full. The audit reconciles all 99,441 source orders: 13,153 outside the purchase window; within the window, 2,587 not marked delivered, 5 missing dates, 260 with promises after the eligibility cutoff, 5 delivered after the observation cutoff, and 1,061 multi-seller orders, leaving 82,370. Exclusions are counted once, in SQL evaluation order.

## 2. Prioritize cross-state lanes, not just high percentages

- Cross-state orders missed their promises **8.88%** of the time (4,736 / 53,319), versus **4.05%** for same-state orders (1,176 / 29,051). This is an unadjusted comparison, not an effect of crossing state lines.
- São Paulo → Rio de Janeiro was the largest contributor to misses: **1,119 / 7,140 (15.67%)**. That is **18.93% of all misses** and **23.64% of misses at least a week late** (748 / 3,164). São Paulo → São Paulo had nearly as many misses (1,083), but a much lower rate (4.20%) and more than three times the eligible volume (25,786).
- **March 2018** was the worst purchase month: **19.16%** late (1,324 / 6,912). In March alone, São Paulo → Rio de Janeiro had **247 misses in 582 orders (42.44%)**. November 2017, February 2018 and March 2018 together accounted for **53.28% of misses** (3,150 / 5,912) on **25.02% of eligible orders** (20,611 / 82,370).
- **Sensitivity:** Removing June 2018, the final purchase month, lifts the late rate from **7.18% to 7.63%** (5,844 / 76,635). June had both a longer average promise (27.75 days) and shorter observed delivery time (8.93 days) than March (22.61 and 16.30 days). The comparison illustrates why a promise-hit KPI should sit alongside elapsed days; it does not identify what changed.

## 3. Use seller comparisons to pick investigations, not winners

For each seller's route-month cell, compute the late rate for *other* sellers serving that cell. Only cells with at least 30 peer orders qualify. Multiply the peer rate by the seller's own comparable volume and aggregate across cells. The watchlist contains 127 of 2,585 eligible sellers with at least 100 comparable orders and at least 80% coverage. These are volume-based screening rules, not confidence intervals or statistical tests.

- **S-038:** 153 comparable misses vs. 110.1 expected across 1,488 comparable orders (42.9 more misses; 10.28% vs. 7.40%). It has the largest excess count in the watchlist.
- **S-072:** 38 comparable misses vs. 7.8 expected across 157 comparable orders (30.2 more misses; 24.20% vs. 4.96%). The gap is larger in percentage terms, but the sample is much smaller.

A marketplace seller can share responsibility with fulfillment operations and carriers. Same-month, same-route comparisons do not control for product mix, different promise lengths, service tiers, parcel count, or carrier selection. State pairs proxy origin and destination; they are not proof of actual routes. The excluded, canceled, and undelivered orders could change the story if reliable attempt and outcome data became available. The study does not measure their on-time rate. Seller labels are study-local aliases, not identities.

## Recommended follow-up

1. **Operations:** Pull the parcel logs for the March São Paulo → Rio route. Break elapsed time into order-to-handoff and handoff-to-delivery, and split by carrier, facility and week. Check whether missed estimates or slow movement explain the pattern before choosing an intervention.
2. **Planning:** Review promise lengths separately from actual delivery days and misses of at least a week. Do not improve the headline by simply offering later dates.
3. **Seller management:** Review S-038 for the largest excess volume and S-072 for the larger gap, but compare on carrier and service tier before escalating to sellers. Keep a separate completeness metric for canceled, undelivered and multi-seller orders.

**Calculation sources:** [route-month cube](outputs/route_month.csv), [seller watchlist](outputs/seller_watchlist.csv), [quality audit](outputs/quality_audit.json), and [SQL definitions](sql/model.sql).
