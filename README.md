# Delivery Reliability | Olist Marketplace

**São Paulo → Rio de Janeiro was the first route to investigate:** 1,119 late deliveries out of 7,140 orders. It accounted for 18.9% of all misses in the study. Overall, **92.82%** of 82,370 eligible delivered orders arrived by their estimated date. These are historical observations, not a current Olist scorecard.

**[View the dashboard PDF](docs/dashboard.pdf)** — both dashboard views, ready to open in GitHub’s PDF preview. No setup required.

![Overview dashboard with on-time KPIs, monthly late-rate chart, and geographic comparison](docs/overview.png)

## Business question

Where should a marketplace operations team investigate missed delivery promises first? The study prioritizes routes by volume and miss rate, then compares high-coverage sellers with other sellers serving the same state pair in the same purchase month. It separates customer delivery reliability from supplier fault: Olist measures the **customer-facing order**; it is not an inbound procurement dataset.

## Deliverables

| Item | What to open |
|---|---|
| Dashboard PDF | [View the two-page snapshot](docs/dashboard.pdf) in GitHub or download it. |
| Interactive dashboard | Open the [HTML file page](docs/dashboard.html), choose **Download raw file**, then open the saved `.html` file in a browser to use the filters offline. |
| Findings and recommendations | [`FINDINGS.md`](FINDINGS.md), with denominators, comparison rules and limits. |
| Data cleaning and model | [`pipeline.py`](pipeline.py), [`sql/model.sql`](sql/model.sql), [`source.lock.json`](source.lock.json). |
| Audit and dashboard tables | [`outputs/quality_audit.json`](outputs/quality_audit.json), [`outputs/route_month.csv`](outputs/route_month.csv) and [`outputs/seller_watchlist.csv`](outputs/seller_watchlist.csv). |
| Power BI rebuild inputs | [`power-bi/README.md`](power-bi/README.md) and [`power-bi/measures.dax`](power-bi/measures.dax), using the same aggregate CSVs. The delivered dashboards are HTML; no `.pbix` is included. |

## From source to dashboard

Olist published historical Brazilian marketplace orders with order status, delivery, and customer-location fields.[5][6]
This project joins four Version 2 CSV tables and transforms them into derived aggregates, leaving the original archive and source identifiers out of the deliverable. Olist lists the dataset under CC BY-NC-SA 4.0; the same license applies to the distributed data-derived artifacts.[2][6]

1. **Verify input.** Pin the downloaded archive SHA-256 and the size and hash of each approved CSV. Validate headers and row widths, trim fields, normalize status and state codes, and parse actual, purchase and estimated timestamps into calendar dates. Reject malformed dates, duplicate primary keys, and unmatched foreign keys instead of letting them disappear in a join.
2. **Build one row per order.** Reduce item lines to a distinct seller count before joining; repeated items from one seller do not multiply the order. Exclude orders outside the cohort, not delivered, with missing or invalid dates, with inadequate follow-up, with no item records, or with multiple sellers. No date imputation.
3. **Apply observation boundaries.** Use purchase months January 2017–June 2018. Promises after July 31 and delivery dates after August 31 are excluded, giving at least 31 calendar days of follow-up after the latest admitted promise. The source status is the published final label, not a reconstructed historical status as of August 31. Cohort rules aim to reduce end-of-data distortion, not estimate performance for all orders.
4. **Aggregate in SQLite.** The route-month cube contains additive counts and day sums; filters and Power BI measures divide pooled numbers rather than average rates. Seller comparisons use the same route and month, excluding the seller's own orders from the peer baseline.

### Reproduce

Python 3.11+ (standard library only); Internet is required once for a fresh download. From the project directory:

```sh
python pipeline.py
python render_dashboard.py
python -m unittest discover -s tests -v
```

To test a fresh cache rather than the default `.cache/olist-v2.zip`, use `python pipeline.py --cache <new-directory>/olist-v2.zip --output <new-directory>/outputs`. Then `python render_dashboard.py --data <new-directory>/outputs --output <new-directory>/dashboard.html`. The dashboard and aggregate CSV/JSON are deterministic for the pinned inputs. For optional interaction checks with Edge installed, install `playwright-core` in a QA environment, point `PLAYWRIGHT_CORE` to that package if needed, and run `node tests/dashboard_smoke.cjs` from the project directory.

## Sources

[2] https://creativecommons.org/licenses/by-nc-sa/4.0 — Creative Commons, CC BY-NC-SA 4.0
[5] https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce — Olist, Brazilian E-Commerce Public Dataset (Kaggle data card)
[6] https://www.kaggle.com/api/v1/datasets/metadata/olistbr/brazilian-ecommerce — Olist, publisher description and license metadata
