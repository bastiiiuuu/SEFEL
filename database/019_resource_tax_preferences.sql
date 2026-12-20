-- Additive: NULL means the resource has not been classified. Issued quotes remain unchanged.
ALTER TABLE resources
  ADD COLUMN IF NOT EXISTS tax_treatment VARCHAR(32) NULL,
  ADD COLUMN IF NOT EXISTS cost_category VARCHAR(32) NULL;
