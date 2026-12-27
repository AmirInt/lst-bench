ALTER TABLE ${catalog}.${database}.catalog_returns EXECUTE expire_snapshots(retention_threshold => '7d');
