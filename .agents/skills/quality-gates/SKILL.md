---
name: quality-gates
description: >-
  Run the required verification matrix for changed areas across agent hooks,
  backend unit tests, OpenAPI contracts, frontend typecheck/build/E2E,
  dependency pinning audits, and Beads PR readiness. Use before opening a PR or
  declaring work complete.
---

# Quality Gates

Inspect what changed first (`git status --short && git diff --name-only`), then run every gate matching the touched paths. Report exact commands and pass/fail results.

## Gate Matrix

| Changed Area | Required Verification |
| :----------- | :-------------------- |
| Harness, hooks, scripts (`.agents/`, `scripts/`, `tests/`) | `make check` (`test-agent-guards` + `test-scripts` + `hygiene`) |
| Backend (`api/**`, `scripts/**`) | `python3 api/scripts/run_tests.py` (or project `make test`) |
| API routes / Pydantic models | `python3 api/scripts/export_openapi.py` + OpenAPI contract test (`test_openapi_contract.py`) |
| Frontend (`web/**`) | `cd web && npm run typecheck && npm run build && npm run test:e2e` |
| Database migrations (`db/migrations/**`) | Migration runner unit tests + full backend suite |
| Dependencies (`requirements*.txt`, `constraints.txt`, `package*.json`, Dockerfiles) | Exact pin check (`.agents/skills/dependency-pinning/SKILL.md`) + `pip-audit` / `npm audit` / `bandit` |
| Containers (`infra/**`, Dockerfiles) | `docker compose config -q` and `docker compose build` (never `up`/`down` on a live instance) |
| Tracked task / PR prep | Beads lifecycle check (`bd show <id>`, notes/evidence updated, follow-ups filed, ready for close-on-merge) |

## Beads & PR Readiness Checklist

1. Run `bd show <id>` and confirm every acceptance criterion is verified.
2. File any deferred or discovered work via `bd create` (do not leave undocumented TODOs).
3. Update notes with verification commands and branch/PR reference: `bd update <id> --notes "..."`.
4. Confirm PR title/description references the Bead (`Closes <id>`) so `scripts/post_merge_beads.py` detects it after merge.
5. Confirm `.beads/**` was not edited manually (`git diff -- .beads/`).
6. Never commit or push without explicit user or orchestrator authorization.
