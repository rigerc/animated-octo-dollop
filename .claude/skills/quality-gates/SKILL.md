---
name: quality-gates
description: Run the required verification matrix for changed areas before handoff.
---

# Quality gates

Inspect git status and changed paths, then run all gates matching touched paths.

- Harness, hooks, scripts: make check.
- Backend: python3 api/scripts/run_tests.py or the project test command.
- API contracts: regenerate OpenAPI and run contract tests.
- Frontend: run typecheck, build, and E2E tests.
- Dependencies: verify exact pins and run applicable pip-audit, npm audit, and bandit.
- Containers: docker compose config -q and build only; never change a live instance.
- Beads: verify acceptance criteria and record evidence. Do not close unverified work.

Report exact commands and pass/fail results. Never commit, push, or merge without explicit authorization.
