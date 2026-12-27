ALTER TABLE ${catalog}.${database}.store_returns EXECUTE expire_snapshots(retention_threshold => '7d');
