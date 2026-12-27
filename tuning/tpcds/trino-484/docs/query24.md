# Query 24 tuning — Trino 484, Iceberg on Polaris

Original: `core/run/trino-484/scripts/tpcds/single_user/query24.sql`
Tuned SQL: `tuning/tpcds/trino-484/queries/query24.sql`

## What the query reads

Tables: store, store_sales, store_returns, item, customer.

Partitioned fact tables and day keys:

- `store_sales` partitioned by `ss_sold_date_sk`
- `store_returns` partitioned by `sr_returned_date_sk`

## Rewrite

The SQL is unchanged. Query 24 filters item color and store, not a sale date.

## How to read the plan

Iceberg identity partitions on the day key. A predicate on that key lets the coordinator skip day files before workers open them. date_dim itself is not partitioned.

Run `SET SESSION ${catalog}.dynamic_filtering_wait_timeout = '10s'` on the same connection before the query. The default wait is 1s, and a date_dim subquery can miss that window, which is what made query 6 open every store_sales day file.

Do not repartition these fact tables by year for one query. Other TPC-DS queries filter a few days or one month. `ALTER TABLE ... EXECUTE optimize` merges a day only when that day has more than one file. There is no secondary index. Compression is already ZSTD.

## Equivalence check

Run the original query and the tuned query on the same snapshot and compare the full result, including duplicate rows and order. A `LIMIT` in the original query is kept. Do not replace this check with a row count alone: query 2 returns one row per matching `date_dim` day, not one row per week.

Because the SQL is unchanged, the two runs are the same statement.
