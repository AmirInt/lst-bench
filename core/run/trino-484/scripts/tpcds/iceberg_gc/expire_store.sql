ALTER TABLE ${catalog}.${database}.store EXECUTE expire_snapshots(retention_threshold => '7d');
