---
name: feature-worktree
description: >-
  Develop features and fixes in isolated Git worktrees, prioritizing T3 Code's
  per-thread worktree management and retaining a safe manual Git fallback.
---

# Feature Worktree Workflow

Use one isolated worktree per implementation task. T3 Code should own worktree creation when the task runs in T3 Code; do not create a nested worktree inside the one T3 Code has already assigned.

## 1. Track and claim in Beads first

1. Inspect or create the Beads issue with `bd show <id>` or `bd create`.
2. Claim it with `bd update <id> --claim`.
3. Keep implementation scopes and file/API contracts non-overlapping across active work.

## 2. T3 Code workflow (preferred)

1. Start a new T3 Code thread and choose **New worktree** in the Workspace selector before sending the first implementation prompt.
2. Confirm the base branch shown under the composer. Prefer the latest remote default branch when starting fresh.
3. Let T3 Code create and manage the worktree and branch. T3 Code's configured branch prefix is normally `t3/`; set or verify it in **Settings → Worktrees**. Do not assume the worktree lives under this repository's `.worktrees/` directory.
4. Work only in the checkout assigned to the thread. Do not run `git worktree add`, switch branches, or create a second worktree from inside it.
5. The repository's `t3.json` opts new threads into worktrees and runs the safe setup script on worktree creation. Setup only installs JavaScript dependencies when a committed `package-lock.json` is present; it refuses symlinked or out-of-checkout `node_modules`.
6. Use a separate T3 Code thread/worktree for each parallel implementation task. Current checkout is appropriate for read-only inspection or explicitly serialized edits.

## 3. Manual Git fallback (outside T3 Code)

When T3 Code is not managing the workspace, create a feature worktree from the default branch:

```bash
git worktree add -b codex/<slug> ../<repo>-<slug> origin/main
```

If `origin/main` is not the repository's default branch, substitute the actual remote default branch. Work only inside the new directory. Do not use this fallback from within a T3-managed worktree.

## 4. Isolation boundaries

- Git worktrees isolate files and branches, **not** shared services, ports, Docker names, or database volumes.
- Automated tests must not write to a shared live database. Use mocks/in-memory storage by default; use an ephemeral database with its own volume and port for integration tests.
- Do not start, stop, or restart a live application stack without explicit approval.
- Never share `node_modules` across worktrees. Run `scripts/guard_node_modules.py` before dependency installation; the T3 setup script performs this check automatically for locked npm projects.
- Follow `.agents/skills/dependency-pinning/SKILL.md` for dependency changes.

## 5. Verify, record, and hand off

1. Run applicable gates from `.agents/skills/quality-gates/SKILL.md` (or `make check`).
2. Record verification evidence and branch/worktree details in Beads.
3. Inspect the complete diff before committing. Commit, push, or open a PR only when authorized.
4. Use T3 Code's Git actions to commit, push, and open a PR when working in T3 Code; do not bypass its assigned workspace.

## 6. Cleanup

Prefer T3 Code's **Settings → Worktrees → Cleanup** controls for T3-managed worktrees. Keep worktrees with uncommitted changes. For manually created worktrees, remove them only after verifying they are clean and no task is using them:

```bash
git worktree remove ../<repo>-<slug>
git branch -d codex/<slug>
```
