ALTER TABLE ${catalog}.${database}.warehouse EXECUTE remove_orphan_files(retention_threshold => '7d');
