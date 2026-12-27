ALTER TABLE ${catalog}.${database}.catalog_page EXECUTE remove_orphan_files(retention_threshold => '7d');
