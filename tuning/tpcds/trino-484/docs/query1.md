# Query 1 tuning — Trino 484, Iceberg on Polaris

Original: `core/run/trino-484/scripts/tpcds/single_user/query1.sql`
Tuned SQL: `tuning/tpcds/trino-484/queries/query1.sql`

## What the query reads

Tables: customer, store, store_returns, date_dim.

Partitioned fact tables and day keys:

- `store_returns` partitioned by `sr_returned_date_sk`

## Rewrite

The original CTE is referenced twice, so both engines can scan store_returns twice. The rewrite computes the customer/store totals once, then uses a window for the per-store average. The year filter is also placed on sr_returned_date_sk. Spark query 1 sums sr_return_amt_inc_tax; Trino query 1 sums sr_return_amt. Each rewrite keeps its engine's measure.

## Partition predicates to confirm in the plan

- `WHERE ("sr_returned_date_sk" IN (`

In the scan of that table, the day-key predicate should be present before the join. If the scan still opens every day file, the date list was not available when splits were assigned.

## How to read the plan

Iceberg identity partitions on the day key. A predicate on that key lets the coordinator skip day files before workers open them. date_dim itself is not partitioned.

Run `SET SESSION ${catalog}.dynamic_filtering_wait_timeout = '10s'` on the same connection before the query. The default wait is 1s, and a date_dim subquery can miss that window, which is what made query 6 open every store_sales day file.

Do not repartition these fact tables by year for one query. Other TPC-DS queries filter a few days or one month. `ALTER TABLE ... EXECUTE optimize` merges a day only when that day has more than one file. There is no secondary index. Compression is already ZSTD.

## Equivalence check

Run the original query and the tuned query on the same snapshot and compare the full result, including duplicate rows and order. A `LIMIT` in the original query is kept. Do not replace this check with a row count alone: query 2 returns one row per matching `date_dim` day, not one row per week.
