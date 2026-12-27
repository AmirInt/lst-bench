ALTER TABLE ${catalog}.${database}.catalog_returns EXECUTE remove_orphan_files(retention_threshold => '7d');
