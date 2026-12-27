ALTER TABLE ${catalog}.${database}.customer_address EXECUTE remove_orphan_files(retention_threshold => '7d');
