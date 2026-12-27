ALTER TABLE ${catalog}.${database}.household_demographics EXECUTE expire_snapshots(retention_threshold => '7d');
