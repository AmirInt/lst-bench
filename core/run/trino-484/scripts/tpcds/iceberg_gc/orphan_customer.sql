ALTER TABLE ${catalog}.${database}.customer EXECUTE remove_orphan_files(retention_threshold => '7d');
