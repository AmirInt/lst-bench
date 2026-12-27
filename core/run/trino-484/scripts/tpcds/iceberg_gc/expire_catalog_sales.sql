ALTER TABLE ${catalog}.${database}.catalog_sales EXECUTE expire_snapshots(retention_threshold => '7d');
