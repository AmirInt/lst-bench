ALTER TABLE ${catalog}.${database}.catalog_sales EXECUTE remove_orphan_files(retention_threshold => '7d');
