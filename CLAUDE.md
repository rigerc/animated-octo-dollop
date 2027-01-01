# Claude Code Instructions

This repository uses a multi-agent engineering harness compatible with Claude Code, Codex CLI, OpenCode, T3 Code, and Beads.

## Engineering invariants

- Keep authoritative state in the primary database/store; avoid hidden duplicated state.
- Prefer deterministic logic and validation before LLM behavior.
- Keep HTTP routers thin, database access isolated, and domain logic modular.
- Make retries safe and mutating operations idempotent.
- Avoid destructive schema changes and unrequested infrastructure.

## Security and supply chain

- Never read, print, log, or commit real secrets (`.env`, `.env.*`, tokens, private keys, `cookies.txt`). `.env.example` is the only permitted environment template.
- Never manually edit `.beads/**`, `.dolt/**`, or `.beads.gate.lock`; use the `bd` CLI.
- `scripts/agent_guard.py` is the shared pre-tool policy engine for Claude Code, Codex CLI, OpenCode, and Pi. Keep policy logic centralized there; agent-specific files should only adapt native hook inputs/decisions. Changes must be covered by shared policy tests and adapter tests.
- Pin dependencies exactly and avoid floating Docker tags. Run relevant audits when dependencies or security-sensitive paths change.
- Direct pushes to `main` are permitted when explicitly authorized by the user or orchestrator. Prefer isolated feature branches/worktrees for normal development.
- Do not start, stop, or restart a live application stack without explicit approval.
- In T3 Code, use the pre-created thread worktree; never run `git worktree add` or switch branches inside a T3-managed linked checkout. Do not assume its path is `.worktrees/`.
- Git worktrees isolate files and branches, not shared live database volumes, ports, Docker resources, or external services.

## Workflow

- Read the applicable directory-level `AGENTS.md` before changing files.
- Use the shared workflows in `.agents/skills/` for feature worktrees, quality gates, dependency pinning, and PR review replies.
- Use read-only review and data-guard agents before handoff where appropriate.
- Run `make check` for harness changes and all applicable project gates before declaring work complete.
- Never commit, push, or merge without explicit user or orchestrator authorization.

## Beads

Use `bd` for durable task tracking. Run `bd prime` when context is missing or stale. Check or create the issue before coding, claim work, record verification evidence, and never close unverified work.

- Local linked Git worktrees in this repository normally share the primary repository's `.beads` workspace. Initialize Beads once from the primary checkout; do not run `bd init` in every T3 worktree or create per-worktree databases by default.
- `BEADS_DIR`, a worktree `.beads/redirect`, or a worktree-local `.beads` database with metadata can override normal discovery. If `bd` appears to use an unexpected workspace, inspect the configuration and preserve any local issue data before changing or deleting it.
- Local worktrees share Beads issue state directly. Do not run `bd dolt pull/push` just because T3 Code created another local worktree. Use those commands for configured cross-clone/machine synchronization; synchronize frequently for true multi-writer workflows and coordinate issue ownership.
- See `.agents/skills/feature-worktree/SKILL.md` and the [Beads Git Worktrees Guide](https://beads.gascity.com/reference/worktrees) for discovery and recovery details.

## Beads initialization

When the shared startup check reports that `bd` is installed but Beads is not initialized, tell the user and recommend `bd init --prefix <project-slug>` from the primary checkout. Offer to run it, but execute only after explicit user approval; then run `bd prime`. Never initialize automatically. Missing CLI and unknown/error states are distinct; never run init to repair a failed probe.

## Impeccable design tooling

Impeccable setup is primary-checkout-only. Detect a linked Git worktree by comparing `git rev-parse --git-dir` with `git rev-parse --git-common-dir`. In a linked worktree, never recommend, offer, or run Impeccable installation, and skip its startup check. From the primary checkout only, for frontend/UI work, check for the project-local `.impeccable/` directory. If present, run `npx -y impeccable@latest check`. This is read-only: it reports installation and update availability but does not install or update. If it says Impeccable is not installed in the project, recommend the project install command below. If absent, explain the benefit and recommend `npx -y impeccable@latest install --scope=project --providers=pi,opencode,codex,claude -y`; offer to run it, but require explicit user approval. Do not add a harness-owned Impeccable skill or wrapper. After installation/reload, run `/impeccable init` (Codex uses `$impeccable init`) with the user. The CLI requires Node.js 22.18.0 or later. Enable automatic hooks only after approval and review of provider trust requirements.
