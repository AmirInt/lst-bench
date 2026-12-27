# Query 76 tuning — Spark, Iceberg

Original: `core/run/spark-3.3.1/scripts/tpcds/single_user/query76.sql`
Tuned SQL: `tuning/tpcds/spark-iceberg/queries/query76.sql`

## What the query reads

Tables: store, customer, store_sales, item, date_dim, web_sales, catalog_sales.

Partitioned fact tables and day keys:

- `store_sales` partitioned by `ss_sold_date_sk`
- `web_sales` partitioned by `ws_sold_date_sk`
- `catalog_sales` partitioned by `cs_sold_date_sk`

## Rewrite

The SQL is unchanged. Query 76 groups by year and quarter and does not restrict either one.

## How to read the plan

The Spark tables are `PARTITIONED BY` the same day key. Spark dynamic partition pruning can use the added `IN` predicate, including when the date list is produced by a subquery. date_dim is unpartitioned and small enough to broadcast at every TPC-DS scale factor (73,049 rows).

Leave `spark.sql.optimizer.dynamicPartitionPruning.enabled=true` (the Spark default). `date_dim` can be broadcast with `spark.sql.autoBroadcastJoinThreshold`; it does not grow with scale factor. Do not add a blanket BROADCAST hint on customer or item: those tables grow.

Iceberg `write.*.mode` in this benchmark is merge-on-read. Reads still see delete files, so a table with many deletes should be compacted before a timing run. `CALL ... rewrite_data_files` is the Iceberg compaction. Partition pruning, not Z-order, is the lever for these day keys.

## Equivalence check

Run the original query and the tuned query on the same snapshot and compare the full result, including duplicate rows and order. A `LIMIT` in the original query is kept. Do not replace this check with a row count alone: query 2 returns one row per matching `date_dim` day, not one row per week.

Because the SQL is unchanged, the two runs are the same statement.
