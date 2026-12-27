ALTER TABLE ${catalog}.${database}.household_demographics EXECUTE remove_orphan_files(retention_threshold => '7d');
