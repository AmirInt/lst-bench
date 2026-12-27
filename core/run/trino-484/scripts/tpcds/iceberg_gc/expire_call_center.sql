ALTER TABLE ${catalog}.${database}.call_center EXECUTE expire_snapshots(retention_threshold => '7d');
