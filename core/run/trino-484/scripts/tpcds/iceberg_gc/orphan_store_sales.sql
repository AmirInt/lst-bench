ALTER TABLE ${catalog}.${database}.store_sales EXECUTE remove_orphan_files(retention_threshold => '7d');
