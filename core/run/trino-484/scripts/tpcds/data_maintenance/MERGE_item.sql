-- Iceberg v3 MERGE (matched update) — exercises deletion-vector / MoR write path
MERGE INTO ${catalog}.${database}.item t
USING (
  SELECT i_item_sk, i_current_price
  FROM ${catalog}.${database}.item
  WHERE i_item_sk IN (
    SELECT i_item_sk FROM ${catalog}.${database}.item ORDER BY i_item_sk LIMIT 10
  )
) s
ON (t.i_item_sk = s.i_item_sk)
WHEN MATCHED THEN UPDATE SET i_current_price = s.i_current_price;
