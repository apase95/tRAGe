ALTER TABLE spans ADD COLUMN IF NOT EXISTS retry_after text;
CREATE INDEX IF NOT EXISTS chunks_embedding_cache_idx ON chunks (embedding_model, content_hash);
