SELECT
  "ca_state"
, "cd_gender"
, "cd_marital_status"
, "cd_dep_count"
, "count"(*) "cnt1"
, "min"("cd_dep_count")
, "max"("cd_dep_count")
, "avg"("cd_dep_count")
, "cd_dep_employed_count"
, "count"(*) "cnt2"
, "min"("cd_dep_employed_count")
, "max"("cd_dep_employed_count")
, "avg"("cd_dep_employed_count")
, "cd_dep_college_count"
, "count"(*) "cnt3"
, "min"("cd_dep_college_count")
, "max"("cd_dep_college_count")
, "avg"("cd_dep_college_count")
FROM
  ${catalog}.${database}.customer ${asof_trino} c
, ${catalog}.${database}.customer_address ${asof_trino} ca
, ${catalog}.${database}.customer_demographics ${asof_trino}
WHERE ("c"."c_current_addr_sk" = "ca"."ca_address_sk")
   AND ("cd_demo_sk" = "c"."c_current_cdemo_sk")
   AND (EXISTS (
   SELECT *
   FROM
     ${catalog}.${database}.store_sales ${asof_trino}
   , ${catalog}.${database}.date_dim ${asof_trino}
   WHERE ("c"."c_customer_sk" = "ss_customer_sk")
      AND ("ss_sold_date_sk" = "d_date_sk")
      AND ("d_year" = 2000)
      AND ("d_qoy" < 4)

   AND (ss_sold_date_sk IN (SELECT d_date_sk FROM ${catalog}.${database}.date_dim ${asof_trino} WHERE (("d_year" = 2000)) AND (("d_qoy" < 4))))
))
   AND ((EXISTS (
      SELECT *
      FROM
        ${catalog}.${database}.web_sales ${asof_trino}
      , ${catalog}.${database}.date_dim ${asof_trino}
      WHERE ("c"."c_customer_sk" = "ws_bill_customer_sk")
         AND ("ws_sold_date_sk" = "d_date_sk")
         AND ("d_year" = 2000)
         AND ("d_qoy" < 4)
   
   AND (ws_sold_date_sk IN (SELECT d_date_sk FROM ${catalog}.${database}.date_dim ${asof_trino} WHERE (("d_year" = 2000)) AND (("d_qoy" < 4))))
))
      OR (EXISTS (
      SELECT *
      FROM
        ${catalog}.${database}.catalog_sales ${asof_trino}
      , ${catalog}.${database}.date_dim ${asof_trino}
      WHERE ("c"."c_customer_sk" = "cs_ship_customer_sk")
         AND ("cs_sold_date_sk" = "d_date_sk")
         AND ("d_year" = 2000)
         AND ("d_qoy" < 4)
   
   AND (cs_sold_date_sk IN (SELECT d_date_sk FROM ${catalog}.${database}.date_dim ${asof_trino} WHERE (("d_year" = 2000)) AND (("d_qoy" < 4))))
)))
GROUP BY "ca_state", "cd_gender", "cd_marital_status", "cd_dep_count", "cd_dep_employed_count", "cd_dep_college_count"
ORDER BY "ca_state" ASC, "cd_gender" ASC, "cd_marital_status" ASC, "cd_dep_count" ASC, "cd_dep_employed_count" ASC, "cd_dep_college_count" ASC
LIMIT 100;
