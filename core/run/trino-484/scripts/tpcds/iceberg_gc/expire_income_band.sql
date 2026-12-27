ALTER TABLE ${catalog}.${database}.income_band EXECUTE expire_snapshots(retention_threshold => '7d');
