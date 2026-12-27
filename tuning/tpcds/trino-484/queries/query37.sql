SELECT
  "i_item_id"
, "i_item_desc"
, "i_current_price"
FROM
  ${catalog}.${database}.item ${asof_trino}
, ${catalog}.${database}.inventory ${asof_trino}
, ${catalog}.${database}.date_dim ${asof_trino}
, ${catalog}.${database}.catalog_sales ${asof_trino}
WHERE ("i_current_price" BETWEEN 26 AND (26 + 30))
   AND ("inv_item_sk" = "i_item_sk")
   AND ("d_date_sk" = "inv_date_sk")
   AND (CAST("d_date" AS DATE) BETWEEN CAST('2001-06-09' AS DATE) AND (CAST('2001-06-09' AS DATE) + INTERVAL  '60' DAY))
   AND ("i_manufact_id" IN (744,884,722,693))
   AND ("inv_quantity_on_hand" BETWEEN 100 AND 500)
   AND ("cs_item_sk" = "i_item_sk")

   AND (inv_date_sk IN (SELECT d_date_sk FROM ${catalog}.${database}.date_dim ${asof_trino} WHERE ((CAST("d_date" AS DATE) BETWEEN CAST('2001-06-09' AS DATE) AND (CAST('2001-06-09' AS DATE) + INTERVAL  '60' DAY)))))
GROUP BY "i_item_id", "i_item_desc", "i_current_price"
ORDER BY "i_item_id" ASC
LIMIT 100;
