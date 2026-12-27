ALTER TABLE ${catalog}.${database}.web_returns EXECUTE remove_orphan_files(retention_threshold => '7d');
