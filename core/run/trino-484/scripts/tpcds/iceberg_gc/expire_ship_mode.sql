ALTER TABLE ${catalog}.${database}.ship_mode EXECUTE expire_snapshots(retention_threshold => '7d');
