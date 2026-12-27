ALTER TABLE ${catalog}.${database}.customer_demographics EXECUTE expire_snapshots(retention_threshold => '7d');
