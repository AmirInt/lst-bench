# Trino 484, Iceberg on Polaris TPC-DS tuning

These queries are rewrites of the benchmark SQL. They are meant to return the same result. The benchmark files under `scripts/tpcds/single_user` are unchanged.

Rewritten queries: 82 of 99.

Iceberg identity partitions on the day key. A predicate on that key lets the coordinator skip day files before workers open them. date_dim itself is not partitioned.

Run `SET SESSION ${catalog}.dynamic_filtering_wait_timeout = '10s'` on the same connection before the query. The default wait is 1s, and a date_dim subquery can miss that window, which is what made query 6 open every store_sales day file.

Do not repartition these fact tables by year for one query. Other TPC-DS queries filter a few days or one month. `ALTER TABLE ... EXECUTE optimize` merges a day only when that day has more than one file. There is no secondary index. Compression is already ZSTD.

Each query has a note in `docs/queryN.md`.
