ALTER TABLE ${catalog}.${database}.date_dim EXECUTE expire_snapshots(retention_threshold => '7d');
