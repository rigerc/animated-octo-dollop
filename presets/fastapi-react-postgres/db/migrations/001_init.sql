-- 001_init.sql — append-only SQL migration baseline (UTC timestamps, tenant-scoped).

CREATE TABLE IF NOT EXISTS schema_migrations (
    filename TEXT PRIMARY KEY,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
