ALTER TABLE spans ADD COLUMN IF NOT EXISTS result_signal text NOT NULL DEFAULT 'unknown';
ALTER TABLE spans ADD COLUMN IF NOT EXISTS error_code text;
ALTER TABLE spans ADD COLUMN IF NOT EXISTS retry_count integer;
