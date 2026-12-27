SELECT
  "w_state"
, "i_item_id"
, "sum"((CASE WHEN (CAST("d_date" AS DATE) < CAST('2002-05-18' AS DATE)) THEN ("cs_sales_price" - COALESCE("cr_refunded_cash", 0)) ELSE 0 END)) "sales_before"
, "sum"((CASE WHEN (CAST("d_date" AS DATE) >= CAST('2002-05-18' AS DATE)) THEN ("cs_sales_price" - COALESCE("cr_refunded_cash", 0)) ELSE 0 END)) "sales_after"
FROM
  (${catalog}.${database}.catalog_sales ${asof_trino}
LEFT JOIN ${catalog}.${database}.catalog_returns ${asof_trino} ON ("cs_order_number" = "cr_order_number")
   AND ("cs_item_sk" = "cr_item_sk"))
, ${catalog}.${database}.warehouse ${asof_trino}
, ${catalog}.${database}.item ${asof_trino}
, ${catalog}.${database}.date_dim ${asof_trino}
WHERE ("i_current_price" BETWEEN DECIMAL '0.99' AND DECIMAL '1.49')
   AND ("i_item_sk" = "cs_item_sk")
   AND ("cs_warehouse_sk" = "w_warehouse_sk")
   AND ("cs_sold_date_sk" = "d_date_sk")
   AND (CAST("d_date" AS DATE) BETWEEN (CAST('2002-05-18' AS DATE) - INTERVAL  '30' DAY) AND (CAST('2002-05-18' AS DATE) + INTERVAL  '30' DAY))

   AND (cs_sold_date_sk IN (SELECT d_date_sk FROM ${catalog}.${database}.date_dim ${asof_trino} WHERE ((CAST("d_date" AS DATE) BETWEEN (CAST('2002-05-18' AS DATE) - INTERVAL  '30' DAY) AND (CAST('2002-05-18' AS DATE) + INTERVAL  '30' DAY)))))
GROUP BY "w_state", "i_item_id"
ORDER BY "w_state" ASC, "i_item_id" ASC
LIMIT 100;
