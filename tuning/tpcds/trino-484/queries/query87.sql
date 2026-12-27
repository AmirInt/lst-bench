SELECT "count"(*)
FROM
  (
(
      SELECT DISTINCT
        "c_last_name"
      , "c_first_name"
      , "d_date"
      FROM
        ${catalog}.${database}.store_sales ${asof_trino}
      , ${catalog}.${database}.date_dim ${asof_trino}
      , ${catalog}.${database}.customer ${asof_trino}
      WHERE ("store_sales"."ss_sold_date_sk" = "date_dim"."d_date_sk")
         AND ("store_sales"."ss_customer_sk" = "customer"."c_customer_sk")
         AND ("d_month_seq" BETWEEN 1189 AND (1189 + 11))
   
   AND (store_sales.ss_sold_date_sk IN (SELECT d_date_sk FROM ${catalog}.${database}.date_dim ${asof_trino} WHERE (("d_month_seq" BETWEEN 1189 AND (1189 + 11)))))
) EXCEPT (
      SELECT DISTINCT
        "c_last_name"
      , "c_first_name"
      , "d_date"
      FROM
        ${catalog}.${database}.catalog_sales ${asof_trino}
      , ${catalog}.${database}.date_dim ${asof_trino}
      , ${catalog}.${database}.customer ${asof_trino}
      WHERE ("catalog_sales"."cs_sold_date_sk" = "date_dim"."d_date_sk")
         AND ("catalog_sales"."cs_bill_customer_sk" = "customer"."c_customer_sk")
         AND ("d_month_seq" BETWEEN 1189 AND (1189 + 11))
   
   AND (catalog_sales.cs_sold_date_sk IN (SELECT d_date_sk FROM ${catalog}.${database}.date_dim ${asof_trino} WHERE (("d_month_seq" BETWEEN 1189 AND (1189 + 11)))))
) EXCEPT (
      SELECT DISTINCT
        "c_last_name"
      , "c_first_name"
      , "d_date"
      FROM
        ${catalog}.${database}.web_sales ${asof_trino}
      , ${catalog}.${database}.date_dim ${asof_trino}
      , ${catalog}.${database}.customer ${asof_trino}
      WHERE ("web_sales"."ws_sold_date_sk" = "date_dim"."d_date_sk")
         AND ("web_sales"."ws_bill_customer_sk" = "customer"."c_customer_sk")
         AND ("d_month_seq" BETWEEN 1189 AND (1189 + 11))
   
   AND (web_sales.ws_sold_date_sk IN (SELECT d_date_sk FROM ${catalog}.${database}.date_dim ${asof_trino} WHERE (("d_month_seq" BETWEEN 1189 AND (1189 + 11)))))
) )  cool_cust;
