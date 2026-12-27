SELECT
  "i_item_desc"
, "w_warehouse_name"
, "d1"."d_week_seq"
, "sum"((CASE WHEN ("p_promo_sk" IS NULL) THEN 1 ELSE 0 END)) "no_promo"
, "sum"((CASE WHEN ("p_promo_sk" IS NOT NULL) THEN 1 ELSE 0 END)) "promo"
, "count"(*) "total_cnt"
FROM
  ((((((((((${catalog}.${database}.catalog_sales ${asof_trino}
INNER JOIN ${catalog}.${database}.inventory ${asof_trino} ON ("cs_item_sk" = "inv_item_sk"))
INNER JOIN ${catalog}.${database}.warehouse ${asof_trino} ON ("w_warehouse_sk" = "inv_warehouse_sk"))
INNER JOIN ${catalog}.${database}.item ${asof_trino} ON ("i_item_sk" = "cs_item_sk"))
INNER JOIN ${catalog}.${database}.customer_demographics ${asof_trino} ON ("cs_bill_cdemo_sk" = "cd_demo_sk"))
INNER JOIN ${catalog}.${database}.household_demographics ${asof_trino} ON ("cs_bill_hdemo_sk" = "hd_demo_sk"))
INNER JOIN ${catalog}.${database}.date_dim ${asof_trino} d1 ON ("cs_sold_date_sk" = "d1"."d_date_sk"))
INNER JOIN ${catalog}.${database}.date_dim ${asof_trino} d2 ON ("inv_date_sk" = "d2"."d_date_sk"))
INNER JOIN ${catalog}.${database}.date_dim ${asof_trino} d3 ON ("cs_ship_date_sk" = "d3"."d_date_sk"))
LEFT JOIN ${catalog}.${database}.promotion ${asof_trino} ON ("cs_promo_sk" = "p_promo_sk"))
LEFT JOIN ${catalog}.${database}.catalog_returns ${asof_trino} ON ("cr_item_sk" = "cs_item_sk")
   AND ("cr_order_number" = "cs_order_number"))
WHERE ("d1"."d_week_seq" = "d2"."d_week_seq")
   AND ("inv_quantity_on_hand" < "cs_quantity")
   AND ("d3"."d_date" > ("d1"."d_date" + INTERVAL  '5' DAY))
   AND ("hd_buy_potential" = '501-1000')
   AND ("d1"."d_year" = 1999)
   AND (inv_date_sk IN (SELECT d_date_sk FROM ${catalog}.${database}.date_dim ${asof_trino} WHERE "d_week_seq" IN (SELECT "d_week_seq" FROM ${catalog}.${database}.date_dim ${asof_trino} WHERE ("d_year" = 1999))))
   AND ("cd_marital_status" = 'S')

   AND (cs_sold_date_sk IN (SELECT d_date_sk FROM ${catalog}.${database}.date_dim ${asof_trino} WHERE (("d_year" = 1999))))
GROUP BY "i_item_desc", "w_warehouse_name", "d1"."d_week_seq"
ORDER BY "total_cnt" DESC, "i_item_desc" ASC, "w_warehouse_name" ASC, "d1"."d_week_seq" ASC
LIMIT 100;
