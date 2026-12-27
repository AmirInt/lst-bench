ALTER TABLE ${catalog}.${database}.reason EXECUTE expire_snapshots(retention_threshold => '7d');
