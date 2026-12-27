ALTER TABLE ${catalog}.${database}.promotion EXECUTE expire_snapshots(retention_threshold => '7d');
