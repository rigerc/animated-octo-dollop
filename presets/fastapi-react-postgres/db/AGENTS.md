# Database & Migration Rules (`db/`)

These rules apply to `db/` and extend the root `AGENTS.md`.

## Schema & Migration Policy

- PostgreSQL is the single source of truth for canonical domain state.
- Store all timestamps in UTC (`timestamptz`) and scope domain tables by tenant/user ID.
- Migrations in `db/migrations/` are **SQL-only, append-only, and non-destructive**. Never rewrite historical migrations.

## Worktree Database Isolation

- Worktrees do **not** receive an automatic copy of the shared Docker `db_data` volume.
- Default verification uses backend unit tests (mocks / in-memory DB) and mocked Playwright E2E.
- **Never** run migrations or experimental SQL from a worktree against a shared live `db_data` volume.
- When real PostgreSQL verification is needed, run a separate ephemeral Postgres container on an unused port/volume initialized from `db/migrations/`, verify, and destroy it afterward.
