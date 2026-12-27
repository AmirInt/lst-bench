SELECT
  "i_item_id"
, "s_state"
, GROUPING ("s_state") "g_state"
, "avg"("ss_quantity") "agg1"
, "avg"("ss_list_price") "agg2"
, "avg"("ss_coupon_amt") "agg3"
, "avg"("ss_sales_price") "agg4"
FROM
  ${catalog}.${database}.store_sales ${asof_trino}
, ${catalog}.${database}.customer_demographics ${asof_trino}
, ${catalog}.${database}.date_dim ${asof_trino}
, ${catalog}.${database}.store ${asof_trino}
, ${catalog}.${database}.item ${asof_trino}
WHERE ("ss_sold_date_sk" = "d_date_sk")
   AND ("ss_item_sk" = "i_item_sk")
   AND ("ss_store_sk" = "s_store_sk")
   AND ("ss_cdemo_sk" = "cd_demo_sk")
   AND ("cd_gender" = 'M')
   AND ("cd_marital_status" = 'U')
   AND ("cd_education_status" = 'Secondary')
   AND ("d_year" = 2000)
   AND ("s_state" IN ('TN','TN', 'TN', 'TN', 'TN', 'TN'))

   AND (ss_sold_date_sk IN (SELECT d_date_sk FROM ${catalog}.${database}.date_dim ${asof_trino} WHERE (("d_year" = 2000))))
GROUP BY ROLLUP (i_item_id, s_state)
ORDER BY "i_item_id" ASC, "s_state" ASC
LIMIT 100;
