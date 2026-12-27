# Query 1 tuning — Spark, Iceberg

Original: `core/run/spark-3.3.1/scripts/tpcds/single_user/query1.sql`
Tuned SQL: `tuning/tpcds/spark-iceberg/queries/query1.sql`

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

The Spark tables are `PARTITIONED BY` the same day key. Spark dynamic partition pruning can use the added `IN` predicate, including when the date list is produced by a subquery. date_dim is unpartitioned and small enough to broadcast at every TPC-DS scale factor (73,049 rows).

Leave `spark.sql.optimizer.dynamicPartitionPruning.enabled=true` (the Spark default). `date_dim` can be broadcast with `spark.sql.autoBroadcastJoinThreshold`; it does not grow with scale factor. Do not add a blanket BROADCAST hint on customer or item: those tables grow.

Iceberg `write.*.mode` in this benchmark is merge-on-read. Reads still see delete files, so a table with many deletes should be compacted before a timing run. `CALL ... rewrite_data_files` is the Iceberg compaction. Partition pruning, not Z-order, is the lever for these day keys.

## Equivalence check

Run the original query and the tuned query on the same snapshot and compare the full result, including duplicate rows and order. A `LIMIT` in the original query is kept. Do not replace this check with a row count alone: query 2 returns one row per matching `date_dim` day, not one row per week.
