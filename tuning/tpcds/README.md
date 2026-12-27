# TPC-DS query tuning

Tuned SQL and a tuning note for every TPC-DS query, for three engines:

- `trino-484/` — Trino 484 reading Iceberg. Queries use `${catalog}`, `${database}`, and `${asof_trino}`.
- `spark-iceberg/` — Spark reading Iceberg
- `spark-delta/` — Spark reading Delta

The rewrite adds a partition predicate only when the original query already restricts the matching date rows. Queries 1, 2, and 6 have a deeper rewrite. Queries 4, 11, 31, 59, 75, and 78 push a year or week filter that the original query applies after grouping. Query 72 filters inventory by week, because a calendar-year filter would drop boundary days. Compare full results before using a tuned query in a benchmark run.

- `trino-484`: 82 of 99 queries rewritten
- `spark-iceberg`: 82 of 99 queries rewritten
- `spark-delta`: 82 of 99 queries rewritten
