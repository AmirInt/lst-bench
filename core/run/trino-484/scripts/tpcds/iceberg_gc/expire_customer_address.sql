ALTER TABLE ${catalog}.${database}.customer_address EXECUTE expire_snapshots(retention_threshold => '7d');
