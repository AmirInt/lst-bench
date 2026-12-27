#!/usr/bin/env python3
"""Generate equivalent TPC-DS rewrites and per-query tuning notes.

The rewrite only adds a partition predicate that the original query already
implies through an inner join to date_dim. Original benchmark SQL is not modified.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent

FACT_DATE = {
    "store_sales": "ss_sold_date_sk",
    "store_returns": "sr_returned_date_sk",
    "catalog_sales": "cs_sold_date_sk",
    "catalog_returns": "cr_returned_date_sk",
    "web_sales": "ws_sold_date_sk",
    "web_returns": "wr_returned_date_sk",
    "inventory": "inv_date_sk",
}

DATE_COL = re.compile(
    r"\b(d_date_sk|d_date_id|d_date|d_month_seq|d_week_seq|d_quarter_seq|d_year|"
    r"d_dow|d_moy|d_dom|d_qoy|d_fy_year|d_fy_quarter_seq|d_fy_week_seq|d_day_name|"
    r"d_quarter_name|d_holiday|d_weekend|d_following_holiday|d_first_dom|d_last_dom|"
    r"d_same_day_ly|d_same_day_lq|d_current_day|d_current_week|d_current_month|"
    r"d_current_quarter|d_current_year)\b",
    re.I,
)

ENGINES = {
    "trino-484": {
        "src": ROOT / "core/run/trino-484/scripts/tpcds/single_user",
        "asof": "${asof_trino}",
        "title": "Trino 484, Iceberg on Polaris",
        "partition_note": (
            "Iceberg identity partitions on the day key. A predicate on that key "
            "lets the coordinator skip day files before workers open them. "
            "date_dim itself is not partitioned."
        ),
        "runtime": (
            "Run `SET SESSION ${catalog}.dynamic_filtering_wait_timeout = '10s'` "
            "on the same connection before the query. The default wait is 1s, and "
            "a date_dim subquery can miss that window, which is what made query 6 "
            "open every store_sales day file."
        ),
        "storage": (
            "Do not repartition these fact tables by year for one query. Other "
            "TPC-DS queries filter a few days or one month. `ALTER TABLE ... EXECUTE "
            "optimize` merges a day only when that day has more than one file. "
            "There is no secondary index. Compression is already ZSTD."
        ),
    },
    "spark-iceberg": {
        "src": ROOT / "core/run/spark-3.3.1/scripts/tpcds/single_user",
        "asof": "${asof}",
        "title": "Spark, Iceberg",
        "partition_note": (
            "The Spark tables are `PARTITIONED BY` the same day key. Spark dynamic "
            "partition pruning can use the added `IN` predicate, including when the "
            "date list is produced by a subquery. date_dim is unpartitioned and small "
            "enough to broadcast at every TPC-DS scale factor (73,049 rows)."
        ),
        "runtime": (
            "Leave `spark.sql.optimizer.dynamicPartitionPruning.enabled=true` "
            "(the Spark default). `date_dim` can be broadcast with "
            "`spark.sql.autoBroadcastJoinThreshold`; it does not grow with scale factor. "
            "Do not add a blanket BROADCAST hint on customer or item: those tables grow."
        ),
        "storage": (
            "Iceberg `write.*.mode` in this benchmark is merge-on-read. Reads still "
            "see delete files, so a table with many deletes should be compacted "
            "before a timing run. `CALL ... rewrite_data_files` is the Iceberg "
            "compaction. Partition pruning, not Z-order, is the lever for these day keys."
        ),
    },
    "spark-delta": {
        "src": ROOT / "core/run/spark-3.3.1/scripts/tpcds/single_user",
        "asof": "${asof}",
        "title": "Spark, Delta",
        "partition_note": (
            "The Delta tables are partitioned by the same day key. A predicate on "
            "that key skips partitions. Delta data skipping on non-partition columns "
            "uses file min/max stats and does not replace the partition predicate. "
            "date_dim is unpartitioned."
        ),
        "runtime": (
            "Leave dynamic partition pruning enabled. Broadcast `date_dim` through "
            "the auto-broadcast threshold; it stays at 73,049 rows. The Delta "
            "experiment uses deletion vectors (`delta.enableDeletionVectors=true`), "
            "so a read after deletes still pays to apply those vectors until "
            "`OPTIMIZE` rewrites the files."
        ),
        "storage": (
            "`OPTIMIZE` compacts small files inside a partition. `ZORDER BY` the day "
            "key is redundant with partitioning by that key. Z-order a non-partition "
            "filter column only after the day predicate is in place, and only if a "
            "measured plan still scans most files inside the selected days. Do not "
            "change the partition column to year: short date-range queries would read "
            "a whole year."
        ),
    },
}


def strip_quotes(sql: str) -> str:
    return sql.replace('"', "")


def split_top(text: str, sep: str) -> list[str]:
    keyword = sep.strip().upper()
    parts, buf, depth = [], [], 0
    i = 0
    upper = text.upper()
    while i < len(text):
        ch = text[i]
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if (
            depth == 0
            and upper.startswith(keyword, i)
            and (i == 0 or not (text[i - 1].isalnum() or text[i - 1] == "_"))
            and (
                i + len(keyword) == len(text)
                or not (text[i + len(keyword)].isalnum() or text[i + len(keyword)] == "_")
            )
        ):
            parts.append("".join(buf).strip())
            buf = []
            i += len(keyword)
            continue
        buf.append(ch)
        i += 1
    parts.append("".join(buf).strip())
    return [p for p in parts if p]


def scopes(sql: str) -> list[tuple[int, int]]:
    """Inclusive-exclusive spans of the full query and every parenthesized subquery."""
    found = [(0, len(sql))]
    stack = []
    for i, ch in enumerate(sql):
        if ch == "(":
            stack.append(i)
        elif ch == ")" and stack:
            start = stack.pop()
            found.append((start + 1, i))
    return found


def scope_text(sql: str, span: tuple[int, int]) -> str:
    return sql[span[0] : span[1]]


def has_top_level_or(where: str) -> bool:
    return any(p.upper() == "OR" or p.upper().startswith("OR ") for p in [where]) and bool(
        re.search(r"(?i)(?:^|\s)OR(?:\s|$)", _depth0(where))
    )


def _depth0(text: str) -> str:
    out, depth = [], 0
    for ch in text:
        if ch == "(":
            depth += 1
            out.append(" ")
        elif ch == ")":
            depth -= 1
            out.append(" ")
        elif depth == 0:
            out.append(ch)
        else:
            out.append(" ")
    return "".join(out)


def where_clause(scope: str) -> str | None:
    # The first WHERE in the text can belong to a nested subquery. Use the
    # WHERE that sits at parenthesis depth 0 in this scope.
    masked = _depth0_keep(scope)
    m = re.search(r"(?is)\bWHERE\b", masked)
    if not m:
        return None
    rest = scope[m.end() :]
    masked_rest = _depth0_keep(rest)
    end = re.search(r"(?is)\b(GROUP\s+BY|ORDER\s+BY|HAVING|LIMIT|UNION|INTERSECT|EXCEPT)\b", masked_rest)
    if end:
        return rest[: end.start()]
    return rest


def _depth0_keep(text: str) -> str:
    out, depth = [], 0
    for ch in text:
        if ch == "(":
            depth += 1
            out.append(" ")
        elif ch == ")":
            depth = max(0, depth - 1)
            out.append(" ")
        elif depth == 0:
            out.append(ch)
        else:
            out.append(" ")
    return "".join(out)


def date_aliases(scope: str) -> set[str]:
    aliases = set()
    for m in re.finditer(
        r"(?is)date_dim\s*(?:\$\{asof(?:_trino)?\})?\s*(?:AS\s+)?([A-Za-z_][A-Za-z0-9_]*)?",
        scope,
    ):
        alias = m.group(1)
        if alias and alias.upper() not in {
            "WHERE",
            "ON",
            "JOIN",
            "LEFT",
            "RIGHT",
            "INNER",
            "GROUP",
            "ORDER",
            "UNION",
        }:
            aliases.add(alias.lower())
        else:
            aliases.add("date_dim")
    return aliases


def fact_scans(scope: str) -> list[tuple[str, str, str]]:
    """Return (table, alias, date_col) for fact scans in this scope."""
    found = []
    for table, col in FACT_DATE.items():
        for m in re.finditer(
            rf"(?is)(?:FROM|JOIN|,|\()\s*(?:\$\{{catalog\}}\.\$\{{database\}}\.)?{table}\b\s*(?:\$\{{asof(?:_trino)?\}})?\s*(?:AS\s+)?([A-Za-z_][A-Za-z0-9_]*)?",
            scope,
        ):
            prefix = scope[max(0, m.start() - 24) : m.start()].upper()
            if "LEFT" in prefix:
                continue
            alias = m.group(1)
            if alias and alias.upper() in {
                "WHERE",
                "ON",
                "JOIN",
                "LEFT",
                "RIGHT",
                "INNER",
                "GROUP",
                "ORDER",
                "UNION",
                "SET",
            }:
                alias = None
            item = (table, (alias or table).lower(), col)
            if item not in found:
                found.append(item)
    return found


def joined_date_alias(scope: str, fact_alias: str, date_col: str, aliases: set[str]) -> str | None:
    text = strip_quotes(scope).lower()
    fact_alias = fact_alias.lower()
    for alias in aliases:
        patterns = [
            rf"\b{re.escape(fact_alias)}\.{date_col}\s*=\s*{re.escape(alias)}\.d_date_sk\b",
            rf"\b{re.escape(alias)}\.d_date_sk\s*=\s*{re.escape(fact_alias)}\.{date_col}\b",
            rf"\b{date_col}\s*=\s*{re.escape(alias)}\.d_date_sk\b",
            rf"\b{re.escape(alias)}\.d_date_sk\s*=\s*{date_col}\b",
            rf"\b{date_col}\s*=\s*d_date_sk\b",
            rf"\bd_date_sk\s*=\s*{date_col}\b",
        ]
        if alias == "date_dim":
            patterns.extend(
                [
                    rf"\b{re.escape(fact_alias)}\.{date_col}\s*=\s*d_date_sk\b",
                    rf"\bd_date_sk\s*=\s*{re.escape(fact_alias)}\.{date_col}\b",
                ]
            )
        if any(re.search(p, text) for p in patterns):
            # The unqualified d_date_sk form is only safe when this scope has one date_dim.
            if "d_date_sk" in text and (alias != "date_dim" or len(aliases) == 1 or f"{alias}.d_date_sk" in text or True):
                if len(aliases) > 1 and alias == "date_dim" and f"{alias}.d_date_sk" not in text:
                    continue
                return alias
    return None


def local_predicates(where: str, alias: str, aliases: set[str]) -> list[str]:
    if where is None:
        return []
    if re.search(r"(?i)(?:^|\s)OR(?:\s|$)", _depth0(where)):
        # A top-level OR can make a date predicate optional. Do not push it.
        # A parenthesized OR is one AND-term and is handled below.
        terms_probe = split_top(where, " AND ")
        if len(terms_probe) == 1 and re.search(r"(?i)\bOR\b", where):
            pass
        elif re.search(r"(?i)(?:^|\s)OR(?:\s|$)", _depth0(where)):
            return []
    kept = []
    for term in split_top(where, " AND "):
        plain = strip_quotes(term)
        cols = set(c.lower() for c in DATE_COL.findall(plain))
        if not cols:
            continue
        # Reject terms that mention another date_dim alias.
        other = False
        for other_alias in aliases:
            if other_alias == alias:
                continue
            if re.search(rf"\b{re.escape(other_alias)}\.", plain, re.I):
                other = True
        if other:
            continue
        # Reject terms that mention a non-date column.
        identifiers = set(re.findall(r"\b[A-Za-z_][A-Za-z0-9_]*\b", plain))
        sql_words = {
            "and", "or", "not", "in", "between", "is", "null", "like", "case", "when",
            "then", "else", "end", "cast", "as", "date", "interval", "day", "select",
            "distinct", "from", "where", "decimal", "int", "integer", "varchar",
            "substring", "trim", "coalesce", "extract", "year", "month", "exists",
            "date_add", "date_sub", "datediff", "to_date",
        }
        bad = False
        for ident in identifiers:
            low = ident.lower()
            if low in sql_words or low in cols or low == alias or low == "date_dim":
                continue
            if low.startswith("d_"):
                continue
            # numbers and functions already skipped; leftover identifiers are other columns
            if low in {"catalog", "database", "asof", "asof_trino"}:
                continue
            bad = True
            break
        if bad:
            continue
        kept.append(term.strip())
    return kept


def unqualify(predicate: str, alias: str) -> str:
    text = predicate
    text = re.sub(rf'(?i)"{re.escape(alias)}"\s*\.', "", text)
    text = re.sub(rf"(?i)\b{re.escape(alias)}\.", "", text)
    text = re.sub(r'(?i)"date_dim"\s*\.', "", text)
    text = re.sub(r"(?i)\bdate_dim\.", "", text)
    return text


def date_subquery(engine: dict, predicates: list[str], alias: str) -> str:
    body = " AND ".join(f"({unqualify(p, alias)})" for p in predicates)
    return (
        f"SELECT d_date_sk FROM ${{catalog}}.${{database}}.date_dim {engine['asof']} "
        f"WHERE {body}"
    )


def inject_after_scan(sql: str, table: str, alias: str, predicate_sql: str) -> str:
    """Add the partition predicate to the WHERE of the SELECT that scans this table.

    The insertion is textual and only happens once per scan occurrence that does
    not already contain the same predicate.
    """
    pattern = re.compile(
        rf"(?is)((?:\$\{{catalog\}}\.\$\{{database\}}\.)?{table}\b(?:\s*\$\{{asof(?:_trino)?\}})?(?:\s+(?:AS\s+)?{re.escape(alias)})?)"
    )
    # Work from the end so offsets stay valid. Caller injects per scope instead.
    return sql


def rewrite_scope(scope: str, engine: dict) -> tuple[str, list[str]]:
    aliases = date_aliases(scope)
    if not aliases:
        return scope, []
    where = where_clause(scope)
    if where is None:
        return scope, []
    if re.search(r"(?is)\bLEFT\s+JOIN\b[^)]*date_dim", scope):
        return scope, []
    notes = []
    new_scope = scope
    scans = fact_scans(scope)
    # Also catch renamed date keys: inner projection handled by caller via parent.
    for table, alias, col in scans:
        date_alias = joined_date_alias(scope, alias, col, aliases)
        if not date_alias:
            continue
        preds = local_predicates(where, date_alias, aliases)
        if not preds:
            continue
        qual = f"{alias}.{col}" if alias != table or re.search(rf"(?i)\b{re.escape(alias)}\.{col}\b", strip_quotes(scope)) else col
        # Prefer the qualified form when the scope uses qualified columns.
        if re.search(rf'(?i)(?:"{re.escape(alias)}"|{re.escape(alias)})\s*\.\s*"?{col}"?', scope):
            qual = f"{alias}.{col}"
        clause = f"{qual} IN ({date_subquery(engine, preds, date_alias)})"
        if clause in new_scope or f"{col} IN (SELECT d_date_sk" in strip_quotes(new_scope) and qual.split(".")[-1] in clause:
            if clause in new_scope:
                continue
        # Insert before GROUP BY / end of this scope's WHERE, once.
        marker = clause
        if marker in new_scope:
            continue
        inserted = insert_predicate(new_scope, marker)
        if inserted != new_scope:
            new_scope = inserted
            notes.append(
                f"Added `{qual} IN (SELECT d_date_sk FROM date_dim WHERE ...)` "
                f"from the date_dim predicates already applied to `{date_alias}`."
            )
    return new_scope, notes


def insert_predicate(scope: str, predicate: str) -> str:
    where = where_clause(scope)
    if where is None:
        return scope
    # Insert at the end of the WHERE text, before GROUP BY etc.
    idx = scope.find(where)
    if idx < 0:
        return scope
    end = idx + len(where)
    addition = "\n   AND (" + predicate + ")\n"
    return scope[:end] + addition + scope[end:]


def propagate_renamed_keys(sql: str, engine: dict) -> tuple[str, list[str]]:
    """Push a parent date filter into a UNION/subquery branch that renamed the day key."""
    notes = []
    # Find branches: SELECT <fact_date> [AS] <alias> FROM fact WHERE? 
    branch = re.compile(
        r"(?is)SELECT\s+(?:\"?(?P<col>ss_sold_date_sk|sr_returned_date_sk|cs_sold_date_sk|"
        r"cr_returned_date_sk|ws_sold_date_sk|wr_returned_date_sk|inv_date_sk)\"?)"
        r"(?:\s+AS)?\s+\"?(?P<renamed>[A-Za-z_][A-Za-z0-9_]*)\"?\s*,"
        r".{0,400}?FROM\s+(?:\$\{catalog\}\.\$\{database\}\.)?(?P<table>store_sales|store_returns|"
        r"catalog_sales|catalog_returns|web_sales|web_returns|inventory)\b"
        r"(?:\s*\$\{asof(?:_trino)?\})?"
    )
    # Simpler line-oriented pass over the already scope-rewritten SQL.
    return sql, notes


def rewrite_query(sql: str, engine: dict) -> tuple[str, list[str]]:
    notes: list[str] = []
    # Rewrite innermost scopes first so inserted text is not reparsed as a new fact scan
    # in a way that double-applies. We rebuild from the original spans only.
    spans = sorted(scopes(sql), key=lambda s: (s[1] - s[0]))
    pieces = []
    # Apply rewrites on a working copy, innermost first, using unique scope text replacement
    # only when the scope text occurs once.
    # Push renamed day keys first. A later scope rewrite must see those new
    # predicates, otherwise it collects them again and unbalances the subquery.
    working, prop_notes = push_into_renamed_branches(sql, engine)
    notes.extend(prop_notes)
    # Rewrite from the right. A nested scope is finished before the scope that
    # contains it, and a finished span is not rewritten again.
    done: list[tuple[int, int]] = []
    for start, end in sorted(scopes(working), key=lambda s: s[0], reverse=True):
        if any(not (end <= a or start >= b) for a, b in done):
            continue
        original_scope = working[start:end]
        rewritten, scope_notes = rewrite_scope(original_scope, engine)
        if rewritten != original_scope:
            working = working[:start] + rewritten + working[end:]
            done.append((start, start + len(rewritten)))
            notes.extend(scope_notes)
    return working, notes


def push_into_renamed_branches(sql: str, engine: dict) -> tuple[str, list[str]]:
    notes = []
    plain = strip_quotes(sql)
    # Parent scopes that filter a renamed day key through date_dim.
    for renamed in ("date_sk", "sold_date_sk"):
        if not re.search(rf"(?i)\b{renamed}\s*=\s*(?:[A-Za-z_][A-Za-z0-9_]*\.)?d_date_sk\b", plain):
            if not re.search(rf"(?i)\b(?:[A-Za-z_][A-Za-z0-9_]*\.)?d_date_sk\s*=\s*{renamed}\b", plain):
                continue
        # Collect date predicates from scopes that mention this renamed key and date_dim.
        preds = []
        for span in scopes(sql):
            scope = sql[span[0] : span[1]]
            if not re.search(rf"(?i)\b{renamed}\b", strip_quotes(scope)):
                continue
            aliases = date_aliases(scope)
            if not aliases:
                continue
            where = where_clause(scope)
            if not where:
                continue
            for alias in aliases:
                preds.extend(local_predicates(where, alias, aliases))
        # Unique predicates, keep order.
        uniq = []
        for p in preds:
            if p not in uniq:
                uniq.append(p)
        if not uniq:
            continue
        subquery = date_subquery(engine, uniq, "date_dim")
        # Unqualify aliases inside predicates for the subquery. Predicates may still
        # carry an alias; strip any date alias.
        for alias in set(re.findall(r"\b([A-Za-z_][A-Za-z0-9_]*)\.", strip_quotes(" ".join(uniq)))):
            subquery = subquery  # unqualify happens per predicate below
        cleaned = []
        for p in uniq:
            q = p
            for alias in date_aliases(sql) | {"date_dim", "d", "dt", "d1", "d2", "d3"}:
                q = unqualify(q, alias)
            cleaned.append(q)
        subquery = (
            f"SELECT d_date_sk FROM ${{catalog}}.${{database}}.date_dim {engine['asof']} WHERE "
            + " AND ".join(f"({c})" for c in cleaned)
        )
        branch_re = re.compile(
            r"(?is)(\"?((?:ss_sold_date_sk|sr_returned_date_sk|cs_sold_date_sk|cr_returned_date_sk|"
            r"ws_sold_date_sk|wr_returned_date_sk))\"?\s+(?:AS\s+)?\"?" + renamed + r"\"?"
            r".{0,500}?FROM\s+\(?\s*(?:\$\{catalog\}\.\$\{database\}\.)?(store_sales|store_returns|catalog_sales|"
            r"catalog_returns|web_sales|web_returns)\b(?:\s*\$\{asof(?:_trino)?\})?)"
            r"(?!\s*WHERE)"
        )

        def repl(m: re.Match) -> str:
            table = m.group(3)
            col = FACT_DATE[table]
            if m.group(2).lower() != col:
                return m.group(0)
            clause = f"{col} IN ({subquery})"
            return f"{m.group(1)}\n      WHERE ({clause})"

        new_sql, n = branch_re.subn(repl, sql)
        if n and new_sql != sql:
            sql = new_sql
            notes.append(
                f"Pushed the `{renamed}` date filter into each sales/returns branch "
                f"as a predicate on the partition column."
            )
    return move_where_past_left_join(sql), notes


def _balanced_end(sql: str, open_at: int) -> int:
    depth = 0
    for i in range(open_at, len(sql)):
        if sql[i] == "(":
            depth += 1
        elif sql[i] == ")":
            depth -= 1
            if depth == 0:
                return i
    return -1


def move_where_past_left_join(sql: str) -> str:
    """A day filter inserted before LEFT JOIN is not valid SQL. Move it after the join."""
    where_re = re.compile(r"(?i)\n\s*WHERE\s+\(\w+_date_sk\s+IN\s+\(")
    join_re = re.compile(r"(?i)\s*LEFT\s+(?:OUTER\s+)?JOIN\b")
    while True:
        moved = False
        for m in where_re.finditer(sql):
            open_at = sql.find("(", m.start())
            end = _balanced_end(sql, open_at)
            if end < 0:
                continue
            after = end + 1
            if not join_re.match(sql, after):
                continue
            # Find the derived-table close: the first ')' at depth 0 after the join.
            depth = 0
            close = -1
            i = after
            while i < len(sql):
                ch = sql[i]
                if ch == "(":
                    depth += 1
                elif ch == ")":
                    if depth == 0:
                        close = i
                        break
                    depth -= 1
                i += 1
            if close < 0:
                continue
            where_text = sql[m.start() : end + 1]
            join_text = sql[after:close]
            sql = sql[: m.start()] + "\n" + join_text.lstrip("\n") + where_text + sql[close:]
            moved = True
            break
        if not moved:
            return sql


HAND_TRINO = {}
HAND_SPARK = {}


def hand_queries(engine_key: str) -> dict[int, str]:
    asof = ENGINES[engine_key]["asof"]
    q = "${catalog}.${database}"
    if engine_key == "trino-484":
        return {
            1: f"""WITH
  returns AS (
   SELECT
     "sr_customer_sk"
   , "sr_store_sk"
   , "sum"("sr_return_amt") "ctr_total_return"
   FROM
     {q}.store_returns {asof}
   WHERE ("sr_returned_date_sk" IN (
      SELECT "d_date_sk"
      FROM
        {q}.date_dim {asof}
      WHERE ("d_year" = 1999)
   ))
   GROUP BY "sr_customer_sk", "sr_store_sk"
)
, scored AS (
   SELECT
     "sr_customer_sk"
   , "sr_store_sk"
   , "ctr_total_return"
   , "avg"("ctr_total_return") OVER (PARTITION BY "sr_store_sk") "store_avg"
   FROM
     returns
)
SELECT "c_customer_id"
FROM
  scored
, {q}.store {asof}
, {q}.customer {asof}
WHERE ("ctr_total_return" > ("store_avg" * DECIMAL '1.2'))
   AND ("s_store_sk" = "sr_store_sk")
   AND ("s_state" = 'TN')
   AND ("sr_customer_sk" = "c_customer_sk")
ORDER BY "c_customer_id" ASC
LIMIT 100;
""",
            2: f"""WITH
  week_dates AS (
   SELECT
     "d_date_sk"
   , "d_week_seq"
   , "d_day_name"
   FROM
     {q}.date_dim {asof}
   WHERE ("d_week_seq" IN (
      SELECT "d_week_seq"
      FROM
        {q}.date_dim {asof}
      WHERE ("d_year" IN (2000, 2001))
   ))
)
, wscs AS (
   SELECT
     "sold_date_sk"
   , "sales_price"
   FROM
     (
      SELECT
        "ws_sold_date_sk" "sold_date_sk"
      , "ws_ext_sales_price" "sales_price"
      FROM
        {q}.web_sales {asof}
      WHERE ("ws_sold_date_sk" IN (SELECT "d_date_sk" FROM week_dates))
   )
UNION ALL (
      SELECT
        "cs_sold_date_sk" "sold_date_sk"
      , "cs_ext_sales_price" "sales_price"
      FROM
        {q}.catalog_sales {asof}
      WHERE ("cs_sold_date_sk" IN (SELECT "d_date_sk" FROM week_dates))
   ) )
, wswscs AS (
   SELECT
     "d_week_seq"
   , "sum"((CASE WHEN ("d_day_name" = 'Sunday') THEN "sales_price" ELSE null END)) "sun_sales"
   , "sum"((CASE WHEN ("d_day_name" = 'Monday') THEN "sales_price" ELSE null END)) "mon_sales"
   , "sum"((CASE WHEN ("d_day_name" = 'Tuesday') THEN "sales_price" ELSE null END)) "tue_sales"
   , "sum"((CASE WHEN ("d_day_name" = 'Wednesday') THEN "sales_price" ELSE null END)) "wed_sales"
   , "sum"((CASE WHEN ("d_day_name" = 'Thursday') THEN "sales_price" ELSE null END)) "thu_sales"
   , "sum"((CASE WHEN ("d_day_name" = 'Friday') THEN "sales_price" ELSE null END)) "fri_sales"
   , "sum"((CASE WHEN ("d_day_name" = 'Saturday') THEN "sales_price" ELSE null END)) "sat_sales"
   FROM
     wscs
   , week_dates
   WHERE ("d_date_sk" = "sold_date_sk")
   GROUP BY "d_week_seq"
)
SELECT
  "d_week_seq1"
, "round"(("sun_sales1" / "sun_sales2"), 2)
, "round"(("mon_sales1" / "mon_sales2"), 2)
, "round"(("tue_sales1" / "tue_sales2"), 2)
, "round"(("wed_sales1" / "wed_sales2"), 2)
, "round"(("thu_sales1" / "thu_sales2"), 2)
, "round"(("fri_sales1" / "fri_sales2"), 2)
, "round"(("sat_sales1" / "sat_sales2"), 2)
FROM
  (
   SELECT
     "wswscs"."d_week_seq" "d_week_seq1"
   , "sun_sales" "sun_sales1"
   , "mon_sales" "mon_sales1"
   , "tue_sales" "tue_sales1"
   , "wed_sales" "wed_sales1"
   , "thu_sales" "thu_sales1"
   , "fri_sales" "fri_sales1"
   , "sat_sales" "sat_sales1"
   FROM
     wswscs
   , {q}.date_dim {asof}
   WHERE ("date_dim"."d_week_seq" = "wswscs"."d_week_seq")
      AND ("d_year" = 2000)
)  y
, (
   SELECT
     "wswscs"."d_week_seq" "d_week_seq2"
   , "sun_sales" "sun_sales2"
   , "mon_sales" "mon_sales2"
   , "tue_sales" "tue_sales2"
   , "wed_sales" "wed_sales2"
   , "thu_sales" "thu_sales2"
   , "fri_sales" "fri_sales2"
   , "sat_sales" "sat_sales2"
   FROM
     wswscs
   , {q}.date_dim {asof}
   WHERE ("date_dim"."d_week_seq" = "wswscs"."d_week_seq")
      AND ("d_year" = (2000 + 1))
)  z
WHERE ("d_week_seq1" = ("d_week_seq2" - 53))
ORDER BY "d_week_seq1" ASC;
""",
            6: f"""SELECT
  "a"."ca_state" "STATE"
, "count"(*) "cnt"
FROM
  {q}.customer_address {asof} a
, {q}.customer {asof} c
, {q}.store_sales {asof} s
, {q}.item {asof} i
WHERE ("a"."ca_address_sk" = "c"."c_current_addr_sk")
   AND ("c"."c_customer_sk" = "s"."ss_customer_sk")
   AND ("s"."ss_item_sk" = "i"."i_item_sk")
   AND ("s"."ss_sold_date_sk" IN (
      SELECT "d_date_sk"
      FROM
        {q}.date_dim {asof}
      WHERE ("d_month_seq" = (
         SELECT DISTINCT "d_month_seq"
         FROM
           {q}.date_dim {asof}
         WHERE ("d_year" = 1998)
            AND ("d_moy" = 3)
      ))
   ))
   AND ("i"."i_current_price" > (DECIMAL '1.2' * (
         SELECT "avg"("j"."i_current_price")
         FROM
           {q}.item {asof} j
         WHERE ("j"."i_category" = "i"."i_category")
      )))
GROUP BY "a"."ca_state"
HAVING ("count"(*) >= 10)
ORDER BY "cnt" ASC, "a"."ca_state" ASC
LIMIT 100;
""",
        }
    # Spark dialect. Query 1 sums sr_return_amt_inc_tax in the Spark script, not sr_return_amt.
    return {
        1: f"""WITH returns AS (
    SELECT
        sr_customer_sk,
        sr_store_sk,
        SUM(sr_return_amt_inc_tax) AS ctr_total_return
    FROM
        {q}.store_returns {asof}
    WHERE
        sr_returned_date_sk IN (
            SELECT d_date_sk
            FROM {q}.date_dim {asof}
            WHERE d_year = 1999
        )
    GROUP BY
        sr_customer_sk,
        sr_store_sk
),
scored AS (
    SELECT
        sr_customer_sk,
        sr_store_sk,
        ctr_total_return,
        AVG(ctr_total_return) OVER (PARTITION BY sr_store_sk) AS store_avg
    FROM
        returns
)
SELECT
    c_customer_id
FROM
    scored,
    {q}.store {asof},
    {q}.customer {asof}
WHERE
    ctr_total_return > (store_avg * 1.2)
    AND s_store_sk = sr_store_sk
    AND s_state = 'TN'
    AND sr_customer_sk = c_customer_sk
ORDER BY
    c_customer_id
LIMIT 100;
""",
        2: f"""WITH week_dates AS (
    SELECT
        d_date_sk,
        d_week_seq,
        d_day_name
    FROM
        {q}.date_dim {asof}
    WHERE
        d_week_seq IN (
            SELECT d_week_seq
            FROM {q}.date_dim {asof}
            WHERE d_year IN (2000, 2001)
        )
),
wscs AS (
    SELECT sold_date_sk, sales_price
    FROM (
        SELECT
            ws_sold_date_sk AS sold_date_sk,
            ws_ext_sales_price AS sales_price
        FROM {q}.web_sales {asof}
        WHERE ws_sold_date_sk IN (SELECT d_date_sk FROM week_dates)
        UNION ALL
        SELECT
            cs_sold_date_sk AS sold_date_sk,
            cs_ext_sales_price AS sales_price
        FROM {q}.catalog_sales {asof}
        WHERE cs_sold_date_sk IN (SELECT d_date_sk FROM week_dates)
    )
),
wswscs AS (
    SELECT
        d_week_seq,
        SUM(CASE WHEN d_day_name = 'Sunday' THEN sales_price ELSE NULL END) AS sun_sales,
        SUM(CASE WHEN d_day_name = 'Monday' THEN sales_price ELSE NULL END) AS mon_sales,
        SUM(CASE WHEN d_day_name = 'Tuesday' THEN sales_price ELSE NULL END) AS tue_sales,
        SUM(CASE WHEN d_day_name = 'Wednesday' THEN sales_price ELSE NULL END) AS wed_sales,
        SUM(CASE WHEN d_day_name = 'Thursday' THEN sales_price ELSE NULL END) AS thu_sales,
        SUM(CASE WHEN d_day_name = 'Friday' THEN sales_price ELSE NULL END) AS fri_sales,
        SUM(CASE WHEN d_day_name = 'Saturday' THEN sales_price ELSE NULL END) AS sat_sales
    FROM
        wscs,
        week_dates
    WHERE
        d_date_sk = sold_date_sk
    GROUP BY
        d_week_seq
)
SELECT
    d_week_seq1,
    ROUND(sun_sales1 / sun_sales2, 2),
    ROUND(mon_sales1 / mon_sales2, 2),
    ROUND(tue_sales1 / tue_sales2, 2),
    ROUND(wed_sales1 / wed_sales2, 2),
    ROUND(thu_sales1 / thu_sales2, 2),
    ROUND(fri_sales1 / fri_sales2, 2),
    ROUND(sat_sales1 / sat_sales2, 2)
FROM (
    SELECT
        wswscs.d_week_seq AS d_week_seq1,
        sun_sales AS sun_sales1,
        mon_sales AS mon_sales1,
        tue_sales AS tue_sales1,
        wed_sales AS wed_sales1,
        thu_sales AS thu_sales1,
        fri_sales AS fri_sales1,
        sat_sales AS sat_sales1
    FROM
        wswscs,
        {q}.date_dim {asof}
    WHERE
        date_dim.d_week_seq = wswscs.d_week_seq
        AND d_year = 2000
) y,
(
    SELECT
        wswscs.d_week_seq AS d_week_seq2,
        sun_sales AS sun_sales2,
        mon_sales AS mon_sales2,
        tue_sales AS tue_sales2,
        wed_sales AS wed_sales2,
        thu_sales AS thu_sales2,
        fri_sales AS fri_sales2,
        sat_sales AS sat_sales2
    FROM
        wswscs,
        {q}.date_dim {asof}
    WHERE
        date_dim.d_week_seq = wswscs.d_week_seq
        AND d_year = (2000 + 1)
) z
WHERE
    d_week_seq1 = (d_week_seq2 - 53)
ORDER BY
    d_week_seq1;
""",
        6: f"""SELECT
    a.ca_state AS state,
    COUNT(*) AS cnt
FROM
    {q}.customer_address {asof} a,
    {q}.customer {asof} c,
    {q}.store_sales {asof} s,
    {q}.item {asof} i
WHERE
    a.ca_address_sk = c.c_current_addr_sk
    AND c.c_customer_sk = s.ss_customer_sk
    AND s.ss_item_sk = i.i_item_sk
    AND s.ss_sold_date_sk IN (
        SELECT d_date_sk
        FROM {q}.date_dim {asof}
        WHERE d_month_seq = (
            SELECT DISTINCT d_month_seq
            FROM {q}.date_dim {asof}
            WHERE d_year = 1998
              AND d_moy = 3
        )
    )
    AND i.i_current_price > 1.2 * (
        SELECT AVG(j.i_current_price)
        FROM {q}.item {asof} j
        WHERE j.i_category = i.i_category
    )
GROUP BY
    a.ca_state
HAVING
    COUNT(*) >= 10
ORDER BY
    cnt,
    a.ca_state
LIMIT 100;
""",
    }


HAND_NOTES = {
    1: (
        "The original CTE is referenced twice, so both engines can scan store_returns twice. "
        "The rewrite computes the customer/store totals once, then uses a window for the "
        "per-store average. The year filter is also placed on sr_returned_date_sk. "
        "Spark query 1 sums sr_return_amt_inc_tax; Trino query 1 sums sr_return_amt. "
        "Each rewrite keeps its engine's measure."
    ),
    2: (
        "wswscs is joined once for 2000 and once for 2001, and the year filter is not on "
        "the sales partition column. The rewrite keeps every date whose week appears in "
        "2000 or 2001, including the few boundary days of those weeks, and filters "
        "ws_sold_date_sk and cs_sold_date_sk. The y and z joins to date_dim are unchanged, "
        "so the day-level fanout of the original result stays the same."
    ),
    6: (
        "date_dim is used only to restrict March 1998. d_date_sk is unique, so replacing "
        "the date_dim join with an IN list of that month's date keys returns the same "
        "store_sales rows. The partition column is ss_sold_date_sk."
    ),
}


def tables_in(sql: str) -> list[str]:
    names = re.findall(
        r"(?i)(?:\$\{catalog\}\.\$\{database\}\.)?(store_sales|store_returns|catalog_sales|"
        r"catalog_returns|web_sales|web_returns|inventory|date_dim|customer|customer_address|"
        r"customer_demographics|household_demographics|item|store|warehouse|promotion|"
        r"catalog_page|web_page|web_site|call_center|reason|ship_mode|income_band|time_dim)",
        sql,
    )
    out = []
    for n in names:
        low = n.lower()
        if low not in out:
            out.append(low)
    return out


UNCHANGED_REASON = {
    9: "The SQL is unchanged. Query 9 buckets store_sales by quantity and has no date filter, so every store_sales partition is required.",
    16: "The SQL is unchanged. The date filter is on catalog_sales.cs_ship_date_sk. The table is partitioned by cs_sold_date_sk, and a sale can ship after the sold-date window, so a sold-date partition filter would drop rows.",
    24: "The SQL is unchanged. Query 24 filters item color and store, not a sale date.",
    28: "The SQL is unchanged. Query 28 buckets store_sales by quantity and has no date filter.",
    41: "The SQL is unchanged. Query 41 reads item only.",
    44: "The SQL is unchanged. Query 44 filters one store and has no date filter.",
    62: "The SQL is unchanged. The date filter is on web_sales.ws_ship_date_sk. The table is partitioned by ws_sold_date_sk, and ship date is not the partition key.",
    64: "The SQL is unchanged. Query 64 groups by year and does not restrict the year, so every sales partition is required.",
    76: "The SQL is unchanged. Query 76 groups by year and quarter and does not restrict either one.",
    84: "The SQL is unchanged. Query 84 filters customer city, not a return date.",
    88: "The SQL is unchanged. Query 88 filters sold time, and store_sales is partitioned by sold date, not time.",
    90: "The SQL is unchanged. Query 90 filters sold time, and web_sales is partitioned by sold date, not time.",
    93: "The SQL is unchanged. Query 93 filters return reason, not a return date.",
    94: "The SQL is unchanged. The date filter is on web_sales.ws_ship_date_sk. The table is partitioned by ws_sold_date_sk.",
    95: "The SQL is unchanged. The date filter is on web_sales.ws_ship_date_sk. The table is partitioned by ws_sold_date_sk.",
    96: "The SQL is unchanged. Query 96 filters sold time, and store_sales is partitioned by sold date, not time.",
    99: "The SQL is unchanged. The date filter is on catalog_sales.cs_ship_date_sk. The table is partitioned by cs_sold_date_sk.",
}


def write_doc(path: Path, engine_key: str, n: int, original: str, tuned: str, notes: list[str]) -> None:
    eng = ENGINES[engine_key]
    tables = tables_in(original)
    parts = [t for t in tables if t in FACT_DATE]
    changed = tuned.strip() != original.strip()
    lines = [
        f"# Query {n} tuning — {eng['title']}",
        "",
        f"Original: `core/run/{'trino-484' if engine_key == 'trino-484' else 'spark-3.3.1'}/scripts/tpcds/single_user/query{n}.sql`",
        f"Tuned SQL: `tuning/tpcds/{engine_key}/queries/query{n}.sql`",
        "",
        "## What the query reads",
        "",
        "Tables: " + (", ".join(tables) if tables else "none detected") + ".",
        "",
    ]
    if parts:
        lines.append("Partitioned fact tables and day keys:")
        lines.append("")
        for t in parts:
            lines.append(f"- `{t}` partitioned by `{FACT_DATE[t]}`")
        lines.append("")
    else:
        lines.append("This query does not scan a day-partitioned fact table.")
        lines.append("")
    lines += [
        "## Rewrite",
        "",
    ]
    if n in HAND_NOTES:
        lines.append(HAND_NOTES[n])
        lines.append("")
    elif notes:
        lines.append("The tuned query is the original query plus partition predicates:")
        lines.append("")
        for note in notes:
            lines.append(f"- {note}")
        lines.append("")
        lines.append(
            "Each added predicate is implied by the original inner join to `date_dim` "
            "and the original `date_dim` filters. `d_date_sk` is unique, so the extra "
            "`IN` list does not drop or duplicate rows. The original join stays in the "
            "query, so columns taken from `date_dim` are unchanged."
        )
        lines.append("")
    else:
        lines.append(UNCHANGED_REASON.get(
            n,
            "The SQL is unchanged. This query has no date_dim predicate that can be "
            "moved onto a fact partition column without changing the result, or it "
            "does not read a partitioned fact table. Tuning it is a storage and plan "
            "question, not a rewrite.",
        ))
        lines.append("")
    predicates = [
        line.strip()
        for line in tuned.splitlines()
        if re.search(r"(?i)(?:ss_sold_date_sk|sr_returned_date_sk|cs_sold_date_sk|cr_returned_date_sk|ws_sold_date_sk|wr_returned_date_sk|inv_date_sk)\"?\s+IN\s+\(", line)
    ]
    if predicates:
        lines.append("## Partition predicates to confirm in the plan")
        lines.append("")
        for pred in predicates:
            lines.append(f"- `{pred}`")
        lines.append("")
        lines.append(
            "In the scan of that table, the day-key predicate should be present before the join. "
            "If the scan still opens every day file, the date list was not available when splits were assigned."
        )
        lines.append("")
    lines += [
        "## How to read the plan",
        "",
        eng["partition_note"],
        "",
        eng["runtime"],
        "",
        eng["storage"],
        "",
        "## Equivalence check",
        "",
        "Run the original query and the tuned query on the same snapshot and compare "
        "the full result, including duplicate rows and order. A `LIMIT` in the original "
        "query is kept. Do not replace this check with a row count alone: query 2 "
        "returns one row per matching `date_dim` day, not one row per week.",
        "",
    ]
    if not changed and n not in HAND_NOTES:
        lines.append("Because the SQL is unchanged, the two runs are the same statement.")
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def _date_in(engine: dict, col: str, predicate: str) -> str:
    return (
        f"{col} IN (SELECT d_date_sk FROM ${{catalog}}.${{database}}.date_dim "
        f"{engine['asof']} WHERE {predicate})"
    )


def extra_rewrites(n: int, sql: str, engine_key: str) -> tuple[str, list[str]]:
    """Year filters that sit outside the fact scan, after the scan has already grouped by year."""
    eng = ENGINES[engine_key]
    trino = engine_key == "trino-484"
    notes: list[str] = []

    def add_after(anchor: str, predicate: str, note: str) -> None:
        nonlocal sql
        if anchor not in sql or predicate in sql:
            return
        sql = sql.replace(anchor, anchor + "\n   AND (" + predicate + ")", 1)
        notes.append(note)

    if n == 4:
        years = '"d_year" IN (2001, 2002)' if trino else "d_year IN (2001, 2002)"
        for col in ("ss_sold_date_sk", "cs_sold_date_sk", "ws_sold_date_sk"):
            anchor = f'AND ("{col}" = "d_date_sk")' if trino else f"AND {col} = d_date_sk"
            add_after(
                anchor,
                _date_in(eng, col, years),
                f"Pushed the outer year filter into the `{col}` scan. The outer query only reads 2001 and 2002.",
            )
    elif n == 11:
        years = '"d_year" IN (1999, 2000)' if trino else "d_year IN (1999, 2000)"
        for col in ("ss_sold_date_sk", "ws_sold_date_sk"):
            anchor = f'AND ("{col}" = "d_date_sk")' if trino else f"AND {col} = d_date_sk"
            add_after(
                anchor,
                _date_in(eng, col, years),
                f"Pushed the outer year filter into the `{col}` scan. The outer query only reads 1999 and 2000.",
            )
    elif n == 31:
        pred = (
            '"d_year" = 1999 AND "d_qoy" IN (1, 2, 3)'
            if trino
            else "d_year = 1999 AND d_qoy IN (1, 2, 3)"
        )
        for col, anchor in (
            ("ss_sold_date_sk", 'WHERE ("ss_sold_date_sk" = "d_date_sk")' if trino else "ss_sold_date_sk = d_date_sk"),
            ("ws_sold_date_sk", 'WHERE ("ws_sold_date_sk" = "d_date_sk")' if trino else "ws_sold_date_sk = d_date_sk"),
        ):
            add_after(
                anchor,
                _date_in(eng, col, pred),
                f"Pushed 1999 Q1-Q3 into the `{col}` scan. The outer query never reads another quarter.",
            )
    elif n == 59:
        # A week can start in the previous month. Keep every day of a week that touches the two month ranges.
        pred = (
            '"d_week_seq" IN (SELECT "d_week_seq" FROM ${catalog}.${database}.date_dim '
            + eng["asof"]
            + ' WHERE ("d_month_seq" BETWEEN 1206 AND (1206 + 23)))'
            if trino
            else "d_week_seq IN (SELECT d_week_seq FROM ${catalog}.${database}.date_dim "
            + eng["asof"]
            + " WHERE d_month_seq BETWEEN 1206 AND 1206 + 23)"
        )
        anchor = 'WHERE ("d_date_sk" = "ss_sold_date_sk")' if trino else "d_date_sk = ss_sold_date_sk"
        add_after(
            anchor,
            _date_in(eng, "ss_sold_date_sk", pred),
            "Filtered store_sales to days whose week touches month_seq 1206 through 1229. A month filter would drop boundary days of those weeks.",
        )
    elif n == 72:
        pred = (
            '"d_week_seq" IN (SELECT "d_week_seq" FROM ${catalog}.${database}.date_dim '
            + eng["asof"]
            + ' WHERE ("d_year" = 1999))'
            if trino
            else "d_week_seq IN (SELECT d_week_seq FROM ${catalog}.${database}.date_dim "
            + eng["asof"]
            + " WHERE d_year = 1999)"
        )
        anchor = 'AND ("d1"."d_year" = 1999)' if trino else "AND d1.d_year = 1999"
        if anchor not in sql:
            anchor = "AND d1.d_year = 1999" if "AND d1.d_year = 1999" in sql else anchor
        add_after(
            anchor,
            _date_in(eng, "inv_date_sk", pred),
            "Filtered inventory to days whose week appears in 1999. d_year = 1999 on inventory would drop boundary days of those weeks.",
        )
    elif n == 75:
        years = '"d_year" IN (1999, 2000)' if trino else "d_year IN (1999, 2000)"
        for col in ("cs_sold_date_sk", "ss_sold_date_sk", "ws_sold_date_sk"):
            marker = col
            idx = sql.find(marker)
            if idx < 0:
                continue
            where_at = sql.find("WHERE", idx)
            if where_at < 0:
                continue
            line_end = sql.find("\n", where_at)
            if line_end < 0:
                line_end = len(sql)
            # Spark puts the condition on the line after WHERE.
            if sql[where_at + 5 : line_end].strip() == "":
                line_end = sql.find("\n", line_end + 1)
                if line_end < 0:
                    line_end = len(sql)
            predicate = _date_in(eng, col, years)
            if predicate in sql[where_at : line_end + 120]:
                continue
            sql = sql[:line_end] + "\n      AND (" + predicate + ")" + sql[line_end:]
            notes.append(
                f"Pushed years 1999 and 2000 into the `{col}` scan. The outer query compares those two years only."
            )
    elif n == 78:
        year = '"d_year" = 2001' if trino else "d_year = 2001"
        for col in ("ws_sold_date_sk", "cs_sold_date_sk", "ss_sold_date_sk"):
            idx = sql.find(col)
            if idx < 0:
                continue
            where_at = sql.find("WHERE", idx)
            line_end = sql.find("\n", where_at)
            if sql[where_at + 5 : line_end].strip() == "":
                line_end = sql.find("\n", line_end + 1)
            predicate = _date_in(eng, col, year)
            if predicate in sql:
                continue
            sql = sql[:line_end] + "\n   AND (" + predicate + ")" + sql[line_end:]
            notes.append(
                f"Pushed d_year = 2001 into the `{col}` scan. The outer query keeps ss_sold_year = 2001, and the other channels are joined on that year."
            )
    return sql, notes


def main() -> None:
    summary = []
    for engine_key, eng in ENGINES.items():
        qdir = OUT / engine_key / "queries"
        ddir = OUT / engine_key / "docs"
        qdir.mkdir(parents=True, exist_ok=True)
        ddir.mkdir(parents=True, exist_ok=True)
        hands = hand_queries(engine_key)
        changed = 0
        for n in range(1, 100):
            src = eng["src"] / f"query{n}.sql"
            original = src.read_text(encoding="utf-8")
            rejected = False
            if n in hands:
                tuned = hands[n]
                notes = [HAND_NOTES[n]]
            else:
                tuned, notes = rewrite_query(original, eng)
                tuned, extra_notes = extra_rewrites(n, tuned, engine_key)
                notes.extend(extra_notes)
                broken = (
                    tuned.count("(") != tuned.count(")")
                    or "${cat\n" in tuned
                    or "\nalog." in tuned
                    or "OR (EXISTS)))" in tuned
                    or re.search(r"(?im)^\s*WHERE\s*$\n\s*AND \(", tuned) is not None
                )
                lines = tuned.splitlines()
                broken = broken or any(
                    a.strip() and a.strip() == b.strip() and "IN (SELECT d_date_sk" in a
                    for a, b in zip(lines, lines[1:])
                )
                if broken:
                    tuned, notes, rejected = original, [], True
            if tuned.strip() != original.strip():
                changed += 1
            (qdir / f"query{n}.sql").write_text(tuned if tuned.endswith("\n") else tuned + "\n", encoding="utf-8")
            write_doc(ddir / f"query{n}.md", engine_key, n, original, tuned, notes)
            if rejected:
                doc = ddir / f"query{n}.md"
                doc.write_text(
                    doc.read_text(encoding="utf-8")
                    + "The automatic rewrite was rejected because it did not stay "
                    + "parenthesis-balanced, so this file is the original query.\n",
                    encoding="utf-8",
                )
        summary.append((engine_key, changed))
        readme = [
            f"# {eng['title']} TPC-DS tuning",
            "",
            "These queries are rewrites of the benchmark SQL. They are meant to return "
            "the same result. The benchmark files under `scripts/tpcds/single_user` are unchanged.",
            "",
            f"Rewritten queries: {changed} of 99.",
            "",
            eng["partition_note"],
            "",
            eng["runtime"],
            "",
            eng["storage"],
            "",
            "Each query has a note in `docs/queryN.md`.",
            "",
        ]
        (OUT / engine_key / "README.md").write_text("\n".join(readme), encoding="utf-8")
    index = [
        "# TPC-DS query tuning",
        "",
        "Tuned SQL and a tuning note for every TPC-DS query, for three engines:",
        "",
        "- `trino-484/` — Trino 484 reading Iceberg through Polaris",
        "- `spark-iceberg/` — Spark reading Iceberg",
        "- `spark-delta/` — Spark reading Delta",
        "",
        "The rewrite adds a partition predicate only when the original query already "
        "restricts the matching date rows. Queries 1, 2, and 6 have a deeper rewrite. "
        "Queries 4, 11, 31, 59, 75, and 78 push a year or week filter that the original "
        "query applies after grouping. Query 72 filters inventory by week, because a "
        "calendar-year filter would drop boundary days. Compare full results before "
        "using a tuned query in a benchmark run.",
        "",
    ]
    for engine_key, changed in summary:
        index.append(f"- `{engine_key}`: {changed} of 99 queries rewritten")
    index.append("")
    (OUT / "README.md").write_text("\n".join(index), encoding="utf-8")
    for engine_key, changed in summary:
        print(f"{engine_key}: {changed} rewritten")


if __name__ == "__main__":
    main()
