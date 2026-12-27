ALTER TABLE ${catalog}.${database}.store_returns EXECUTE remove_orphan_files(retention_threshold => '7d');
