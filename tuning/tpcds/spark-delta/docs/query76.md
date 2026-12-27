# Query 76 tuning — Spark, Delta

Original: `core/run/spark-3.3.1/scripts/tpcds/single_user/query76.sql`
Tuned SQL: `tuning/tpcds/spark-delta/queries/query76.sql`

## What the query reads

Tables: store, customer, store_sales, item, date_dim, web_sales, catalog_sales.

Partitioned fact tables and day keys:

- `store_sales` partitioned by `ss_sold_date_sk`
- `web_sales` partitioned by `ws_sold_date_sk`
- `catalog_sales` partitioned by `cs_sold_date_sk`

## Rewrite

The SQL is unchanged. Query 76 groups by year and quarter and does not restrict either one.

## How to read the plan

The Delta tables are partitioned by the same day key. A predicate on that key skips partitions. Delta data skipping on non-partition columns uses file min/max stats and does not replace the partition predicate. date_dim is unpartitioned.

Leave dynamic partition pruning enabled. Broadcast `date_dim` through the auto-broadcast threshold; it stays at 73,049 rows. The Delta experiment uses deletion vectors (`delta.enableDeletionVectors=true`), so a read after deletes still pays to apply those vectors until `OPTIMIZE` rewrites the files.

`OPTIMIZE` compacts small files inside a partition. `ZORDER BY` the day key is redundant with partitioning by that key. Z-order a non-partition filter column only after the day predicate is in place, and only if a measured plan still scans most files inside the selected days. Do not change the partition column to year: short date-range queries would read a whole year.

## Equivalence check

Run the original query and the tuned query on the same snapshot and compare the full result, including duplicate rows and order. A `LIMIT` in the original query is kept. Do not replace this check with a row count alone: query 2 returns one row per matching `date_dim` day, not one row per week.

Because the SQL is unchanged, the two runs are the same statement.
