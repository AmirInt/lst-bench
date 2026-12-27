ALTER TABLE ${catalog}.${database}.web_returns EXECUTE expire_snapshots(retention_threshold => '7d');
