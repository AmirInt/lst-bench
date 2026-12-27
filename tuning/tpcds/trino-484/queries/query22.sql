SELECT
  "i_product_name"
, "i_brand"
, "i_class"
, "i_category"
, "avg"("inv_quantity_on_hand") "qoh"
FROM
  ${catalog}.${database}.inventory ${asof_trino}
, ${catalog}.${database}.date_dim ${asof_trino}
, ${catalog}.${database}.item ${asof_trino}
WHERE ("inv_date_sk" = "d_date_sk")
   AND ("inv_item_sk" = "i_item_sk")
   AND ("d_month_seq" BETWEEN 1201 AND (1201 + 11))

   AND (inv_date_sk IN (SELECT d_date_sk FROM ${catalog}.${database}.date_dim ${asof_trino} WHERE (("d_month_seq" BETWEEN 1201 AND (1201 + 11)))))
GROUP BY ROLLUP (i_product_name, i_brand, i_class, i_category)
ORDER BY "qoh" ASC, "i_product_name" ASC, "i_brand" ASC, "i_class" ASC, "i_category" ASC
LIMIT 100;
