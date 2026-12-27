ALTER TABLE ${catalog}.${database}.item EXECUTE remove_orphan_files(retention_threshold => '7d');
