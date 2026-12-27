ALTER TABLE ${catalog}.${database}.warehouse EXECUTE expire_snapshots(retention_threshold => '7d');
