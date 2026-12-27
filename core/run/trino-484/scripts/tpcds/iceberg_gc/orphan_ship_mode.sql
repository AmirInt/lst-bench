ALTER TABLE ${catalog}.${database}.ship_mode EXECUTE remove_orphan_files(retention_threshold => '7d');
