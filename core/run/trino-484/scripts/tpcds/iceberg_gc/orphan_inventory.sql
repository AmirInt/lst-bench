ALTER TABLE ${catalog}.${database}.inventory EXECUTE remove_orphan_files(retention_threshold => '7d');
