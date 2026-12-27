ALTER TABLE ${catalog}.${database}.date_dim EXECUTE remove_orphan_files(retention_threshold => '7d');
