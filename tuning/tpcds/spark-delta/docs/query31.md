# Query 31 tuning — Spark, Delta

Original: `core/run/spark-3.3.1/scripts/tpcds/single_user/query31.sql`
Tuned SQL: `tuning/tpcds/spark-delta/queries/query31.sql`

## What the query reads

Tables: store_sales, date_dim, customer, web_sales, store.

Partitioned fact tables and day keys:

- `store_sales` partitioned by `ss_sold_date_sk`
- `web_sales` partitioned by `ws_sold_date_sk`

## Rewrite

The tuned query is the original query plus partition predicates:

- Pushed 1999 Q1-Q3 into the `ss_sold_date_sk` scan. The outer query never reads another quarter.
- Pushed 1999 Q1-Q3 into the `ws_sold_date_sk` scan. The outer query never reads another quarter.

Each added predicate is implied by the original inner join to `date_dim` and the original `date_dim` filters. `d_date_sk` is unique, so the extra `IN` list does not drop or duplicate rows. The original join stays in the query, so columns taken from `date_dim` are unchanged.

## Partition predicates to confirm in the plan

- `AND (ss_sold_date_sk IN (SELECT d_date_sk FROM ${catalog}.${database}.date_dim ${asof} WHERE d_year = 1999 AND d_qoy IN (1, 2, 3)))`
- `AND (ws_sold_date_sk IN (SELECT d_date_sk FROM ${catalog}.${database}.date_dim ${asof} WHERE d_year = 1999 AND d_qoy IN (1, 2, 3)))`

In the scan of that table, the day-key predicate should be present before the join. If the scan still opens every day file, the date list was not available when splits were assigned.

## How to read the plan

The Delta tables are partitioned by the same day key. A predicate on that key skips partitions. Delta data skipping on non-partition columns uses file min/max stats and does not replace the partition predicate. date_dim is unpartitioned.

Leave dynamic partition pruning enabled. Broadcast `date_dim` through the auto-broadcast threshold; it stays at 73,049 rows. The Delta experiment uses deletion vectors (`delta.enableDeletionVectors=true`), so a read after deletes still pays to apply those vectors until `OPTIMIZE` rewrites the files.

`OPTIMIZE` compacts small files inside a partition. `ZORDER BY` the day key is redundant with partitioning by that key. Z-order a non-partition filter column only after the day predicate is in place, and only if a measured plan still scans most files inside the selected days. Do not change the partition column to year: short date-range queries would read a whole year.

## Equivalence check

Run the original query and the tuned query on the same snapshot and compare the full result, including duplicate rows and order. A `LIMIT` in the original query is kept. Do not replace this check with a row count alone: query 2 returns one row per matching `date_dim` day, not one row per week.
