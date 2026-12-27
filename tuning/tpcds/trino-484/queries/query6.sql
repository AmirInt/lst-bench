SELECT
  "a"."ca_state" "STATE"
, "count"(*) "cnt"
FROM
  ${catalog}.${database}.customer_address ${asof_trino} a
, ${catalog}.${database}.customer ${asof_trino} c
, ${catalog}.${database}.store_sales ${asof_trino} s
, ${catalog}.${database}.item ${asof_trino} i
WHERE ("a"."ca_address_sk" = "c"."c_current_addr_sk")
   AND ("c"."c_customer_sk" = "s"."ss_customer_sk")
   AND ("s"."ss_item_sk" = "i"."i_item_sk")
   AND ("s"."ss_sold_date_sk" IN (
      SELECT "d_date_sk"
      FROM
        ${catalog}.${database}.date_dim ${asof_trino}
      WHERE ("d_month_seq" = (
         SELECT DISTINCT "d_month_seq"
         FROM
           ${catalog}.${database}.date_dim ${asof_trino}
         WHERE ("d_year" = 1998)
            AND ("d_moy" = 3)
      ))
   ))
   AND ("i"."i_current_price" > (DECIMAL '1.2' * (
         SELECT "avg"("j"."i_current_price")
         FROM
           ${catalog}.${database}.item ${asof_trino} j
         WHERE ("j"."i_category" = "i"."i_category")
      )))
GROUP BY "a"."ca_state"
HAVING ("count"(*) >= 10)
ORDER BY "cnt" ASC, "a"."ca_state" ASC
LIMIT 100;
