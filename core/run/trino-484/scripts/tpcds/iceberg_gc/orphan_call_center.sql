ALTER TABLE ${catalog}.${database}.call_center EXECUTE remove_orphan_files(retention_threshold => '7d');
