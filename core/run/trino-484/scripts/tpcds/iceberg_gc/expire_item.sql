ALTER TABLE ${catalog}.${database}.item EXECUTE expire_snapshots(retention_threshold => '7d');
