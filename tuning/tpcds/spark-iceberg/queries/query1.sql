WITH returns AS (
    SELECT
        sr_customer_sk,
        sr_store_sk,
        SUM(sr_return_amt_inc_tax) AS ctr_total_return
    FROM
        ${catalog}.${database}.store_returns ${asof}
    WHERE
        sr_returned_date_sk IN (
            SELECT d_date_sk
            FROM ${catalog}.${database}.date_dim ${asof}
            WHERE d_year = 1999
        )
    GROUP BY
        sr_customer_sk,
        sr_store_sk
),
scored AS (
    SELECT
        sr_customer_sk,
        sr_store_sk,
        ctr_total_return,
        AVG(ctr_total_return) OVER (PARTITION BY sr_store_sk) AS store_avg
    FROM
        returns
)
SELECT
    c_customer_id
FROM
    scored,
    ${catalog}.${database}.store ${asof},
    ${catalog}.${database}.customer ${asof}
WHERE
    ctr_total_return > (store_avg * 1.2)
    AND s_store_sk = sr_store_sk
    AND s_state = 'TN'
    AND sr_customer_sk = c_customer_sk
ORDER BY
    c_customer_id
LIMIT 100;
