SELECT
  "i_brand_id" "brand_id"
, "i_brand" "brand"
, "sum"("ss_ext_sales_price") "ext_price"
FROM
  ${catalog}.${database}.date_dim ${asof_trino}
, ${catalog}.${database}.store_sales ${asof_trino}
, ${catalog}.${database}.item ${asof_trino}
WHERE ("d_date_sk" = "ss_sold_date_sk")
   AND ("ss_item_sk" = "i_item_sk")
   AND ("i_manager_id" = 20)
   AND ("d_moy" = 12)
   AND ("d_year" = 1998)

   AND (ss_sold_date_sk IN (SELECT d_date_sk FROM ${catalog}.${database}.date_dim ${asof_trino} WHERE (("d_moy" = 12)) AND (("d_year" = 1998))))
GROUP BY "i_brand", "i_brand_id"
ORDER BY "ext_price" DESC, "i_brand_id" ASC
LIMIT 100;
