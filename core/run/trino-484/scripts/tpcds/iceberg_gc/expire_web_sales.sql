ALTER TABLE ${catalog}.${database}.web_sales EXECUTE expire_snapshots(retention_threshold => '7d');
