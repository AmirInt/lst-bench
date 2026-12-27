ALTER TABLE ${catalog}.${database}.time_dim EXECUTE remove_orphan_files(retention_threshold => '7d');
