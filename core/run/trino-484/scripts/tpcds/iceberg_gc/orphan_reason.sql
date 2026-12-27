ALTER TABLE ${catalog}.${database}.reason EXECUTE remove_orphan_files(retention_threshold => '7d');
