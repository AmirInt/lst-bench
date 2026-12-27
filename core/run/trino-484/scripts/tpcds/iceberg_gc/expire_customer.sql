ALTER TABLE ${catalog}.${database}.customer EXECUTE expire_snapshots(retention_threshold => '7d');
