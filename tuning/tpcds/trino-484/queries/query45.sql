SELECT
  "ca_zip"
, "ca_city"
, "sum"("ws_sales_price")
FROM
  ${catalog}.${database}.web_sales ${asof_trino}
, ${catalog}.${database}.customer ${asof_trino}
, ${catalog}.${database}.customer_address ${asof_trino}
, ${catalog}.${database}.date_dim ${asof_trino}
, ${catalog}.${database}.item ${asof_trino}
WHERE ("ws_bill_customer_sk" = "c_customer_sk")
   AND ("c_current_addr_sk" = "ca_address_sk")
   AND ("ws_item_sk" = "i_item_sk")
   AND (("substr"("ca_zip", 1, 5) IN ('85669', '86197','88274','83405','86475', '85392', '85460', '80348', '81792'))
      OR ("i_item_id" IN (
      SELECT "i_item_id"
      FROM
        ${catalog}.${database}.item ${asof_trino}
      WHERE ("i_item_sk" IN (2, 3, 5, 7, 11, 13, 17, 19, 23, 29))
   )))
   AND ("ws_sold_date_sk" = "d_date_sk")
   AND ("d_qoy" = 2)
   AND ("d_year" = 2000)

   AND (ws_sold_date_sk IN (SELECT d_date_sk FROM ${catalog}.${database}.date_dim ${asof_trino} WHERE (("d_qoy" = 2)) AND (("d_year" = 2000))))
GROUP BY "ca_zip", "ca_city"
ORDER BY "ca_zip" ASC, "ca_city" ASC
LIMIT 100;
