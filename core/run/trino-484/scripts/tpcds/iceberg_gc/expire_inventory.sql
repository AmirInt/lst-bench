ALTER TABLE ${catalog}.${database}.inventory EXECUTE expire_snapshots(retention_threshold => '7d');
