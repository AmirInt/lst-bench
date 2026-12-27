# Query 2 tuning — Spark, Iceberg

Original: `core/run/spark-3.3.1/scripts/tpcds/single_user/query2.sql`
Tuned SQL: `tuning/tpcds/spark-iceberg/queries/query2.sql`

## What the query reads

Tables: web_sales, catalog_sales, date_dim.

Partitioned fact tables and day keys:

- `web_sales` partitioned by `ws_sold_date_sk`
- `catalog_sales` partitioned by `cs_sold_date_sk`

## Rewrite

wswscs is joined once for 2000 and once for 2001, and the year filter is not on the sales partition column. The rewrite keeps every date whose week appears in 2000 or 2001, including the few boundary days of those weeks, and filters ws_sold_date_sk and cs_sold_date_sk. The y and z joins to date_dim are unchanged, so the day-level fanout of the original result stays the same.

## Partition predicates to confirm in the plan

- `WHERE ws_sold_date_sk IN (SELECT d_date_sk FROM week_dates)`
- `WHERE cs_sold_date_sk IN (SELECT d_date_sk FROM week_dates)`

In the scan of that table, the day-key predicate should be present before the join. If the scan still opens every day file, the date list was not available when splits were assigned.

## How to read the plan

The Spark tables are `PARTITIONED BY` the same day key. Spark dynamic partition pruning can use the added `IN` predicate, including when the date list is produced by a subquery. date_dim is unpartitioned and small enough to broadcast at every TPC-DS scale factor (73,049 rows).

Leave `spark.sql.optimizer.dynamicPartitionPruning.enabled=true` (the Spark default). `date_dim` can be broadcast with `spark.sql.autoBroadcastJoinThreshold`; it does not grow with scale factor. Do not add a blanket BROADCAST hint on customer or item: those tables grow.

Iceberg `write.*.mode` in this benchmark is merge-on-read. Reads still see delete files, so a table with many deletes should be compacted before a timing run. `CALL ... rewrite_data_files` is the Iceberg compaction. Partition pruning, not Z-order, is the lever for these day keys.

## Equivalence check

Run the original query and the tuned query on the same snapshot and compare the full result, including duplicate rows and order. A `LIMIT` in the original query is kept. Do not replace this check with a row count alone: query 2 returns one row per matching `date_dim` day, not one row per week.
