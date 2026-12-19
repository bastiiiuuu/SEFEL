-- Additive. Existing issued quotes and archived PDFs keep their legacy format.
ALTER TABLE budgets
  ADD COLUMN IF NOT EXISTS sale_gross_override VARCHAR(1000) NULL,
  ADD COLUMN IF NOT EXISTS sale_overhead VARCHAR(1000) NULL,
  ADD COLUMN IF NOT EXISTS sale_pricing_snapshot VARCHAR(1000) NULL;
