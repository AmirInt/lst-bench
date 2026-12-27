WITH
  returns AS (
   SELECT
     "sr_customer_sk"
   , "sr_store_sk"
   , "sum"("sr_return_amt") "ctr_total_return"
   FROM
     ${catalog}.${database}.store_returns ${asof_trino}
   WHERE ("sr_returned_date_sk" IN (
      SELECT "d_date_sk"
      FROM
        ${catalog}.${database}.date_dim ${asof_trino}
      WHERE ("d_year" = 1999)
   ))
   GROUP BY "sr_customer_sk", "sr_store_sk"
)
, scored AS (
   SELECT
     "sr_customer_sk"
   , "sr_store_sk"
   , "ctr_total_return"
   , "avg"("ctr_total_return") OVER (PARTITION BY "sr_store_sk") "store_avg"
   FROM
     returns
)
SELECT "c_customer_id"
FROM
  scored
, ${catalog}.${database}.store ${asof_trino}
, ${catalog}.${database}.customer ${asof_trino}
WHERE ("ctr_total_return" > ("store_avg" * DECIMAL '1.2'))
   AND ("s_store_sk" = "sr_store_sk")
   AND ("s_state" = 'TN')
   AND ("sr_customer_sk" = "c_customer_sk")
ORDER BY "c_customer_id" ASC
LIMIT 100;
