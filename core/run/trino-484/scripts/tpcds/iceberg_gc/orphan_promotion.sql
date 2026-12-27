ALTER TABLE ${catalog}.${database}.promotion EXECUTE remove_orphan_files(retention_threshold => '7d');
