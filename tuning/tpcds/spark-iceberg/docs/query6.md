# Query 6 tuning — Spark, Iceberg

Original: `core/run/spark-3.3.1/scripts/tpcds/single_user/query6.sql`
Tuned SQL: `tuning/tpcds/spark-iceberg/queries/query6.sql`

## What the query reads

Tables: customer, store_sales, date_dim, item.

Partitioned fact tables and day keys:

- `store_sales` partitioned by `ss_sold_date_sk`

## Rewrite

date_dim is used only to restrict March 1998. d_date_sk is unique, so replacing the date_dim join with an IN list of that month's date keys returns the same store_sales rows. The partition column is ss_sold_date_sk.

## Partition predicates to confirm in the plan

- `AND s.ss_sold_date_sk IN (`

In the scan of that table, the day-key predicate should be present before the join. If the scan still opens every day file, the date list was not available when splits were assigned.

## How to read the plan

The Spark tables are `PARTITIONED BY` the same day key. Spark dynamic partition pruning can use the added `IN` predicate, including when the date list is produced by a subquery. date_dim is unpartitioned and small enough to broadcast at every TPC-DS scale factor (73,049 rows).

Leave `spark.sql.optimizer.dynamicPartitionPruning.enabled=true` (the Spark default). `date_dim` can be broadcast with `spark.sql.autoBroadcastJoinThreshold`; it does not grow with scale factor. Do not add a blanket BROADCAST hint on customer or item: those tables grow.

Iceberg `write.*.mode` in this benchmark is merge-on-read. Reads still see delete files, so a table with many deletes should be compacted before a timing run. `CALL ... rewrite_data_files` is the Iceberg compaction. Partition pruning, not Z-order, is the lever for these day keys.

## Equivalence check

Run the original query and the tuned query on the same snapshot and compare the full result, including duplicate rows and order. A `LIMIT` in the original query is kept. Do not replace this check with a row count alone: query 2 returns one row per matching `date_dim` day, not one row per week.
