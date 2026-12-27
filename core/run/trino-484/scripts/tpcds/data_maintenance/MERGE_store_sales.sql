-- Iceberg v3 MERGE on fact table (matched update, bounded)
MERGE INTO ${catalog}.${database}.store_sales t
USING (
  SELECT ss_item_sk, ss_ticket_number, ss_sold_date_sk, ss_quantity
  FROM ${catalog}.${database}.store_sales
  WHERE ss_item_sk IN (SELECT i_item_sk FROM ${catalog}.${database}.item ORDER BY i_item_sk LIMIT 5)
  LIMIT 100
) s
ON (
  t.ss_item_sk = s.ss_item_sk
  AND t.ss_ticket_number = s.ss_ticket_number
  AND t.ss_sold_date_sk = s.ss_sold_date_sk
)
WHEN MATCHED THEN UPDATE SET ss_quantity = s.ss_quantity;
