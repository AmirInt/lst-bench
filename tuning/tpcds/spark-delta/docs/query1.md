# Query 1 tuning — Spark, Delta

Original: `core/run/spark-3.3.1/scripts/tpcds/single_user/query1.sql`
Tuned SQL: `tuning/tpcds/spark-delta/queries/query1.sql`

## What the query reads

Tables: customer, store, store_returns, date_dim.

Partitioned fact tables and day keys:

- `store_returns` partitioned by `sr_returned_date_sk`

## Rewrite

The original CTE is referenced twice, so both engines can scan store_returns twice. The rewrite computes the customer/store totals once, then uses a window for the per-store average. The year filter is also placed on sr_returned_date_sk. Spark query 1 sums sr_return_amt_inc_tax; Trino query 1 sums sr_return_amt. Each rewrite keeps its engine's measure.

## Partition predicates to confirm in the plan

- `sr_returned_date_sk IN (`

In the scan of that table, the day-key predicate should be present before the join. If the scan still opens every day file, the date list was not available when splits were assigned.

## How to read the plan

The Delta tables are partitioned by the same day key. A predicate on that key skips partitions. Delta data skipping on non-partition columns uses file min/max stats and does not replace the partition predicate. date_dim is unpartitioned.

Leave dynamic partition pruning enabled. Broadcast `date_dim` through the auto-broadcast threshold; it stays at 73,049 rows. The Delta experiment uses deletion vectors (`delta.enableDeletionVectors=true`), so a read after deletes still pays to apply those vectors until `OPTIMIZE` rewrites the files.

`OPTIMIZE` compacts small files inside a partition. `ZORDER BY` the day key is redundant with partitioning by that key. Z-order a non-partition filter column only after the day predicate is in place, and only if a measured plan still scans most files inside the selected days. Do not change the partition column to year: short date-range queries would read a whole year.

## Equivalence check

Run the original query and the tuned query on the same snapshot and compare the full result, including duplicate rows and order. A `LIMIT` in the original query is kept. Do not replace this check with a row count alone: query 2 returns one row per matching `date_dim` day, not one row per week.
