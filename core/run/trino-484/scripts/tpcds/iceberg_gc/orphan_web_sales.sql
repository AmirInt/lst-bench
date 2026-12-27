ALTER TABLE ${catalog}.${database}.web_sales EXECUTE remove_orphan_files(retention_threshold => '7d');
