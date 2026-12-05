ALTER TABLE project_log_entries
    ADD COLUMN IF NOT EXISTS author_account VARCHAR(180) NULL;
