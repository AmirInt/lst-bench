ALTER TABLE ${catalog}.${database}.web_site EXECUTE remove_orphan_files(retention_threshold => '7d');
