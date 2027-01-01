# agent-harness-starter

A production-ready, multi-agent starter harness for building software with **Claude Code**, **Codex CLI**, **OpenCode**, **T3 Code**, **Beads (`bd`)**, and local **Software Factory** workflows.

Designed to work both as a **GitHub Template Repository** for brand-new apps and as a **drop-in overlay** (`scripts/bootstrap.py`) for existing repositories.

## What Is Included

| Layer | Files | Purpose |
| :---- | :---- | :------ |
| **Root & Domain Instructions** | `AGENTS.md`, `CLAUDE.md`, `presets/*/AGENTS.md`, `.agents/rules/*.md` | Slim root invariants + directory-scoped `AGENTS.md` attached via directory-scoped rules referenced by Claude Code and other agents (zero text duplication). |
| **Claude Code Hooks** | `.claude/settings.json`, `scripts/claude_code_guard.py` | `SessionStart` (`bd prime`) and `PreToolUse` guardrails (secrets except `.env.example`, `.beads/**`/`.dolt/**` write block, `git push` to `main` block, live-instance start/stop block, `.worktrees/**` edits allowed). |
| **T3 Code** | `t3.json`, `scripts/t3_worktree_setup.py` | Defaults new threads to isolated worktrees and runs only inside linked worktrees and installs npm dependencies only from committed lockfiles, with per-worktree `node_modules` protection. |
| **Codex CLI & OpenCode** | `.codex/config.toml`, `.codex/hooks.json`, `opencode.json`, `.opencode/` | Native Beads hooks for Codex CLI plus matching permissions, read-only subagents, and commands for OpenCode. |
| **Shared Skills** | `.agents/skills/{feature-worktree,quality-gates,review-reply,dependency-pinning}/SKILL.md` | Reusable workflows shared across Claude Code, Codex CLI, OpenCode, and T3 Code. |
| **Read-Only Subagents** | `.agents/agents/{reviewer,data-guard}.md` | Independent code reviewer (`model: pro`) and security/data-integrity auditor (`model: flash`), both strictly read-only (`enable_write_tools: false`). |
| **Safety & Hygiene Scripts** | `scripts/bootstrap.py`, `scripts/post_merge_beads.py`, `scripts/guard_node_modules.py`, `scripts/t3_worktree_setup.py`, `scripts/check_public_hygiene.py`, `githooks/post-merge` | Project bootstrapping, post-merge Beads verification reminders, worktree `node_modules` symlink guard, and automated privacy/hygiene linting. |
| **Optional Stack Preset** | `presets/fastapi-react-postgres/` | Ready-to-stamp FastAPI + OpenAPI contract test + PostgreSQL SQL migrations + React/TypeScript/Playwright + pinned Docker Compose baseline. |

## Quick Start

### Option A: Start a New Repo (GitHub Template)

1. Click **Use this template** on GitHub and clone your new repository.
2. Run the bootstrapper to configure your project name, Beads prefix, and optional stack preset:

```bash
python3 scripts/bootstrap.py \
  --target . \
  --project-name my-app \
  --bead-prefix my-app \
  --preset fastapi-react-postgres
```

3. Activate local git hooks (post-merge Beads reminder):

```bash
make hooks
```

4. Open the repository as a T3 Code project. New threads default to **New worktree**; T3 Code creates the branch and checkout. Its worktree-create script runs `scripts/t3_worktree_setup.py`, which runs `npm ci` only in directories containing both `package.json` and a committed `package-lock.json`. Configure the branch prefix (recommended: `t3/`) and cleanup policy in T3 Code → Settings → Worktrees.

5. Verify the harness and tests:

```bash
make check
```

### Option B: Apply the Harness to an Existing Repo

Clone this repository once and run `bootstrap.py` targeting any existing project directory (existing files are preserved unless `--force` is passed):

```bash
python3 scripts/bootstrap.py \
  --target /path/to/your-existing-repo \
  --project-name my-existing-app \
  --bead-prefix my-existing-app \
  --preset minimal
```

Available presets:
- `minimal` — multi-agent harness with Claude Code, Codex CLI, OpenCode, shared skills, agents, scripts, and CI.
- `fastapi-react-postgres` — harness + domain `AGENTS.md` + `.agents/rules/*.md` + FastAPI/OpenAPI/Postgres/React/Docker starter skeletons.

## Guardrails Built In

1. **Secret Protection:** blocks reading and writing `.env`, `.env.*`, keys (`*.pem`, `*.key`), `cookies.txt`, and token directories while explicitly allowing `.env.example`.
2. **Beads/Dolt Integrity:** blocks direct edits to `.beads/**`, `.dolt/**`, and `.beads.gate.lock` (all mutations go through `bd`).
3. **Branch & Worktree Safety:** T3 Code creates one branch and checkout per implementation thread by default; agents must not create nested worktrees (Claude Code guard blocks this in linked worktrees) or assume a `.worktrees/` location. The manual fallback is `make worktree-manual`. The npm guard prevents dependency installs from following symlinked `node_modules` outside the current checkout.
4. **Live Instance Protection:** blocks commands that start, stop, or restart a running stack (`docker compose up/down/stop/restart`, `make dev/stop`, `uvicorn`, `vite` dev server) while permitting `docker compose build`, `config`, `ps`, and automated test suites.
5. **Supply-Chain Discipline:** enforces exact dependency pins (`==` + `constraints.txt`, `--save-exact` + `npm ci`, no `:latest` Docker tags) and vulnerability audits (`pip-audit`, `npm audit`).
6. **Post-Merge Beads Verification:** `githooks/post-merge` and `make beads-check` inspect merged commits/PRs and print a verification checklist without auto-closing unverified tasks.

## T3 Code Worktree Behavior

- `t3.json` sets `defaultThreadEnvMode` to `worktree` for repository-wide defaults. Users can still override the workspace choice in T3 Code settings.
- T3 Code manages the worktree directory and branch prefix. Set the preferred `t3/` branch prefix in **Settings → Worktrees**; do not hardcode a path or branch prefix in scripts.
- Worktrees isolate Git files and branches only. They do not isolate ports, databases, Docker resources, or external services.
- The setup script first verifies it is inside a linked Git worktree (so it does not install into the main checkout), then skips projects without `package-lock.json`, validates each `node_modules` target, and runs `npm ci`.
- T3 Code cleanup is configured in **Settings → Worktrees → Cleanup**. Preserve worktrees with uncommitted changes.

## Beads Across Git Worktrees

Beads issue tracking is shared separately from Git branches. Linked worktrees in the same repository normally discover the primary repository's shared `.beads` workspace, so local T3 Code threads see the same issues and dependencies. Issue data is stored in Dolt rather than committed to each feature branch; no Beads sync branch is needed for ordinary local worktrees.

- Initialize once from the primary repository with `bd init` if Beads has not been initialized. Then run normal `bd` commands from any linked worktree.
- Do not run `bd init` in every worktree or create a separate `.beads` database per thread by default.
- `BEADS_DIR`, a worktree `.beads/redirect`, or a worktree-local `.beads` database with its own metadata can intentionally override shared-workspace discovery. Inspect before changing or deleting unexpected `.beads` data.
- Local worktrees do not need `bd dolt pull` / `bd dolt push` just because another worktree exists. Use those commands for configured synchronization between separate clones or machines. For true multi-writer workflows, synchronize frequently and coordinate issue ownership.
- For discovery order, separate-workspace configuration, and troubleshooting, see the [Beads Git Worktrees Guide](https://beads.gascity.com/reference/worktrees).

## Testing the Starter Repository

```bash
make check
```

This runs:
- Claude Code guard tests (`tests/test_claude_code_guard.py`)
- Script unit tests (`tests/test_post_merge_beads.py`, `tests/test_guard_node_modules.py`, `tests/test_bootstrap.py`, `tests/test_t3_worktree_setup.py`)
- Public-safety hygiene & schema validation (`scripts/check_public_hygiene.py`)

## License

MIT — see [LICENSE](LICENSE).
