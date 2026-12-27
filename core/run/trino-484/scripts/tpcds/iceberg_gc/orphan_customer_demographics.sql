ALTER TABLE ${catalog}.${database}.customer_demographics EXECUTE remove_orphan_files(retention_threshold => '7d');
