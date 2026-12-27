ALTER TABLE ${catalog}.${database}.time_dim EXECUTE expire_snapshots(retention_threshold => '7d');
