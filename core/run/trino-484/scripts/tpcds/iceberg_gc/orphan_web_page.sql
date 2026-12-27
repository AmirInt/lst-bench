ALTER TABLE ${catalog}.${database}.web_page EXECUTE remove_orphan_files(retention_threshold => '7d');
