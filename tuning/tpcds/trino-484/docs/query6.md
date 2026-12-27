# Query 6 tuning — Trino 484, Iceberg on Polaris

Original: `core/run/trino-484/scripts/tpcds/single_user/query6.sql`
Tuned SQL: `tuning/tpcds/trino-484/queries/query6.sql`

## What the query reads

Tables: customer, store_sales, date_dim, item.

Partitioned fact tables and day keys:

- `store_sales` partitioned by `ss_sold_date_sk`

## Rewrite

date_dim is used only to restrict March 1998. d_date_sk is unique, so replacing the date_dim join with an IN list of that month's date keys returns the same store_sales rows. The partition column is ss_sold_date_sk.

## Partition predicates to confirm in the plan

- `AND ("s"."ss_sold_date_sk" IN (`

In the scan of that table, the day-key predicate should be present before the join. If the scan still opens every day file, the date list was not available when splits were assigned.

## How to read the plan

Iceberg identity partitions on the day key. A predicate on that key lets the coordinator skip day files before workers open them. date_dim itself is not partitioned.

Run `SET SESSION ${catalog}.dynamic_filtering_wait_timeout = '10s'` on the same connection before the query. The default wait is 1s, and a date_dim subquery can miss that window, which is what made query 6 open every store_sales day file.

Do not repartition these fact tables by year for one query. Other TPC-DS queries filter a few days or one month. `ALTER TABLE ... EXECUTE optimize` merges a day only when that day has more than one file. There is no secondary index. Compression is already ZSTD.

## Equivalence check

Run the original query and the tuned query on the same snapshot and compare the full result, including duplicate rows and order. A `LIMIT` in the original query is kept. Do not replace this check with a row count alone: query 2 returns one row per matching `date_dim` day, not one row per week.
