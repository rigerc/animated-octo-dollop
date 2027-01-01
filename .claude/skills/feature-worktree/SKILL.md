---
name: feature-worktree
description: Create and use isolated feature worktrees safely, including T3 Code-managed worktrees.
---

# Feature worktrees

Follow the shared workflow in `.agents/skills/feature-worktree/SKILL.md`.

Key T3 Code rules:
- Choose **New worktree** before the first implementation prompt; T3 Code creates the branch and directory.
- Never create a nested worktree or switch branches inside a T3-managed worktree.
- T3 Code's worktree path is configurable and may be outside the repository; do not assume `.worktrees/`.
- Use separate threads/worktrees for parallel implementation.
- Git worktrees do not isolate databases, ports, or Docker resources.
- Use T3 Code cleanup settings for T3-managed worktrees; preserve uncommitted changes.
- Use the manual Git fallback in the shared skill only outside T3 Code.
