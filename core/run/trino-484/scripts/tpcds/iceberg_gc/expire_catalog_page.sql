ALTER TABLE ${catalog}.${database}.catalog_page EXECUTE expire_snapshots(retention_threshold => '7d');
