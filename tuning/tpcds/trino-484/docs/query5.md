# Query 5 tuning — Trino 484, Iceberg on Polaris

Original: `core/run/trino-484/scripts/tpcds/single_user/query5.sql`
Tuned SQL: `tuning/tpcds/trino-484/queries/query5.sql`

## What the query reads

Tables: store, store_sales, store_returns, date_dim, catalog_page, catalog_sales, catalog_returns, web_site, web_sales, web_returns, item.

Partitioned fact tables and day keys:

- `store_sales` partitioned by `ss_sold_date_sk`
- `store_returns` partitioned by `sr_returned_date_sk`
- `catalog_sales` partitioned by `cs_sold_date_sk`
- `catalog_returns` partitioned by `cr_returned_date_sk`
- `web_sales` partitioned by `ws_sold_date_sk`
- `web_returns` partitioned by `wr_returned_date_sk`

## Rewrite

The tuned query is the original query plus partition predicates:

- Pushed the `date_sk` date filter into each sales/returns branch as a predicate on the partition column.

Each added predicate is implied by the original inner join to `date_dim` and the original `date_dim` filters. `d_date_sk` is unique, so the extra `IN` list does not drop or duplicate rows. The original join stays in the query, so columns taken from `date_dim` are unchanged.

## Partition predicates to confirm in the plan

- `WHERE (ss_sold_date_sk IN (SELECT d_date_sk FROM ${catalog}.${database}.date_dim ${asof_trino} WHERE (("d_date" BETWEEN CAST('2001-08-04' AS DATE) AND (CAST('2001-08-04' AS DATE) + INTERVAL  '14' DAY)))))`
- `WHERE (sr_returned_date_sk IN (SELECT d_date_sk FROM ${catalog}.${database}.date_dim ${asof_trino} WHERE (("d_date" BETWEEN CAST('2001-08-04' AS DATE) AND (CAST('2001-08-04' AS DATE) + INTERVAL  '14' DAY)))))`
- `WHERE (cs_sold_date_sk IN (SELECT d_date_sk FROM ${catalog}.${database}.date_dim ${asof_trino} WHERE (("d_date" BETWEEN CAST('2001-08-04' AS DATE) AND (CAST('2001-08-04' AS DATE) + INTERVAL  '14' DAY)))))`
- `WHERE (cr_returned_date_sk IN (SELECT d_date_sk FROM ${catalog}.${database}.date_dim ${asof_trino} WHERE (("d_date" BETWEEN CAST('2001-08-04' AS DATE) AND (CAST('2001-08-04' AS DATE) + INTERVAL  '14' DAY)))))`
- `WHERE (ws_sold_date_sk IN (SELECT d_date_sk FROM ${catalog}.${database}.date_dim ${asof_trino} WHERE (("d_date" BETWEEN CAST('2001-08-04' AS DATE) AND (CAST('2001-08-04' AS DATE) + INTERVAL  '14' DAY)))))`
- `WHERE (wr_returned_date_sk IN (SELECT d_date_sk FROM ${catalog}.${database}.date_dim ${asof_trino} WHERE (("d_date" BETWEEN CAST('2001-08-04' AS DATE) AND (CAST('2001-08-04' AS DATE) + INTERVAL  '14' DAY))))))`

In the scan of that table, the day-key predicate should be present before the join. If the scan still opens every day file, the date list was not available when splits were assigned.

## How to read the plan

Iceberg identity partitions on the day key. A predicate on that key lets the coordinator skip day files before workers open them. date_dim itself is not partitioned.

Run `SET SESSION ${catalog}.dynamic_filtering_wait_timeout = '10s'` on the same connection before the query. The default wait is 1s, and a date_dim subquery can miss that window, which is what made query 6 open every store_sales day file.

Do not repartition these fact tables by year for one query. Other TPC-DS queries filter a few days or one month. `ALTER TABLE ... EXECUTE optimize` merges a day only when that day has more than one file. There is no secondary index. Compression is already ZSTD.

## Equivalence check

Run the original query and the tuned query on the same snapshot and compare the full result, including duplicate rows and order. A `LIMIT` in the original query is kept. Do not replace this check with a row count alone: query 2 returns one row per matching `date_dim` day, not one row per week.
