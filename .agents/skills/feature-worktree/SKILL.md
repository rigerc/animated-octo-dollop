---
name: feature-worktree
description: >-
  End-to-end procedure for developing a feature or bugfix in an isolated git
  worktree under .worktrees/ with Beads lifecycle tracking, database isolation,
  supply-chain pinning, and PR close checks. Use when starting a new feature
  branch/worktree or preparing a worktree change for PR and cleanup.
---

# Feature Worktree Workflow

Use this workflow whenever implementing a feature or fix in an isolated worktree so the main checkout and any live instance stay untouched.

## 1. Track & Claim in Beads First

1. Inspect or create the Beads issue:
   ```bash
   bd show <id>
   # or create one if needed:
   bd create --title="..." --description="..." --type=feature --priority=2
   ```
2. Claim the issue before writing code:
   ```bash
   bd update <id> --claim
   ```
3. Confirm at most two implementation Beads are `in_progress` globally and that file/contract scope does not overlap other active or `in_review` work.

## 2. Create an Isolated Worktree

```bash
git worktree add -b codex/<slug> .worktrees/<slug> main
# or: make worktree SLUG=<slug>
```

Perform all edits inside `.worktrees/<slug>/`. Never mutate unrelated local changes in the main checkout.

## 3. Database & Dependency Isolation in Worktrees

- **Database isolation:** worktrees do **not** clone a shared live database volume. Run automated tests against mocks / in-memory DBs by default. Never run migrations or test writes from a worktree against the live stack's shared `db_data` volume; when real DB verification is required, spin up a separate ephemeral DB container on an unused port/volume and tear it down afterward.
- **`node_modules` isolation:** protect `npm ci` with `scripts/guard_node_modules.py` so a worktree never mutates another checkout through a symlink.
- **Supply-chain discipline:** follow `.agents/skills/dependency-pinning/SKILL.md` for any package or image change.

## 4. OpenAPI & Quality Gates

- If HTTP endpoints changed, ensure `response_model`, `summary`/`description`, and error `responses={...}` are declared, regenerate `api/openapi.json`, and run contract tests.
- Run every applicable gate from `.agents/skills/quality-gates/SKILL.md` (or `make check`).

## 5. Update Beads & Prepare PR

1. File discovered follow-ups via `bd create` and link blockers via `bd dep add`.
2. Record verification commands and branch reference in the Bead:
   ```bash
   bd update <id> --notes "Verified: <commands>. Branch: codex/<slug>."
   ```
3. Reference the Bead in the PR title/body (`Closes <id>`).
4. Commit and push **only** with explicit user or orchestrator authority (never push to `main`).
5. **Post-merge Beads update:** after merging on `main`, run `make beads-check` (or use `githooks/post-merge` enabled via `make hooks`), verify each referenced Bead with `bd show <id>`, close only after verification (`bd close <id> --reason "..."`), and refresh `bd ready`.

## 6. Clean Up Worktree After Merge

```bash
git worktree remove .worktrees/<slug>
git branch -d codex/<slug>
```
