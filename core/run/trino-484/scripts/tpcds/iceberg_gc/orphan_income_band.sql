ALTER TABLE ${catalog}.${database}.income_band EXECUTE remove_orphan_files(retention_threshold => '7d');
