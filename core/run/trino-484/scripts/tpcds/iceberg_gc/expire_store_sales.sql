ALTER TABLE ${catalog}.${database}.store_sales EXECUTE expire_snapshots(retention_threshold => '7d');
