ALTER TABLE ${catalog}.${database}.web_site EXECUTE expire_snapshots(retention_threshold => '7d');
