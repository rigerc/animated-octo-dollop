---
name: feature-worktree
description: Create and use isolated feature branches and Git worktrees safely.
---

# Feature worktrees

1. Inspect git status and preserve existing work.
2. Create a branch from main using the codex/<slug> convention and an isolated .worktrees/<slug> directory.
3. Keep parallel changes scoped to non-overlapping files and contracts.
4. Never run worktree tests against shared live database volumes.
5. Never commit or push without explicit user or orchestrator authorization.
