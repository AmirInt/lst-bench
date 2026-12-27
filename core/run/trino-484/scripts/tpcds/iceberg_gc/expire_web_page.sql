ALTER TABLE ${catalog}.${database}.web_page EXECUTE expire_snapshots(retention_threshold => '7d');
