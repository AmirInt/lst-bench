# Query 2 tuning — Trino 484, Iceberg on Polaris

Original: `core/run/trino-484/scripts/tpcds/single_user/query2.sql`
Tuned SQL: `tuning/tpcds/trino-484/queries/query2.sql`

## What the query reads

Tables: web_sales, catalog_sales, date_dim.

Partitioned fact tables and day keys:

- `web_sales` partitioned by `ws_sold_date_sk`
- `catalog_sales` partitioned by `cs_sold_date_sk`

## Rewrite

wswscs is joined once for 2000 and once for 2001, and the year filter is not on the sales partition column. The rewrite keeps every date whose week appears in 2000 or 2001, including the few boundary days of those weeks, and filters ws_sold_date_sk and cs_sold_date_sk. The y and z joins to date_dim are unchanged, so the day-level fanout of the original result stays the same.

## Partition predicates to confirm in the plan

- `WHERE ("ws_sold_date_sk" IN (SELECT "d_date_sk" FROM week_dates))`
- `WHERE ("cs_sold_date_sk" IN (SELECT "d_date_sk" FROM week_dates))`

In the scan of that table, the day-key predicate should be present before the join. If the scan still opens every day file, the date list was not available when splits were assigned.

## How to read the plan

Iceberg identity partitions on the day key. A predicate on that key lets the coordinator skip day files before workers open them. date_dim itself is not partitioned.

Run `SET SESSION ${catalog}.dynamic_filtering_wait_timeout = '10s'` on the same connection before the query. The default wait is 1s, and a date_dim subquery can miss that window, which is what made query 6 open every store_sales day file.

Do not repartition these fact tables by year for one query. Other TPC-DS queries filter a few days or one month. `ALTER TABLE ... EXECUTE optimize` merges a day only when that day has more than one file. There is no secondary index. Compression is already ZSTD.

## Equivalence check

Run the original query and the tuned query on the same snapshot and compare the full result, including duplicate rows and order. A `LIMIT` in the original query is kept. Do not replace this check with a row count alone: query 2 returns one row per matching `date_dim` day, not one row per week.
