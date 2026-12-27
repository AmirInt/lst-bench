ALTER TABLE ${catalog}.${database}.store EXECUTE remove_orphan_files(retention_threshold => '7d');
