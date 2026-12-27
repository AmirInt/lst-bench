SELECT
  "i_item_id"
, "avg"("cs_quantity") "agg1"
, "avg"("cs_list_price") "agg2"
, "avg"("cs_coupon_amt") "agg3"
, "avg"("cs_sales_price") "agg4"
FROM
  ${catalog}.${database}.catalog_sales ${asof_trino}
, ${catalog}.${database}.customer_demographics ${asof_trino}
, ${catalog}.${database}.date_dim ${asof_trino}
, ${catalog}.${database}.item ${asof_trino}
, ${catalog}.${database}.promotion ${asof_trino}
WHERE ("cs_sold_date_sk" = "d_date_sk")
   AND ("cs_item_sk" = "i_item_sk")
   AND ("cs_bill_cdemo_sk" = "cd_demo_sk")
   AND ("cs_promo_sk" = "p_promo_sk")
   AND ("cd_gender" = 'F')
   AND ("cd_marital_status" = 'M')
   AND ("cd_education_status" = '4 yr Degree')
   AND (("p_channel_email" = 'N')
      OR ("p_channel_event" = 'N'))
   AND ("d_year" = 2000)

   AND (cs_sold_date_sk IN (SELECT d_date_sk FROM ${catalog}.${database}.date_dim ${asof_trino} WHERE (("d_year" = 2000))))
GROUP BY "i_item_id"
ORDER BY "i_item_id" ASC
LIMIT 100;
