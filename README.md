# agent-harness-starter

A production-ready, multi-agent starter harness for building software with **Google Antigravity**, **Codex CLI**, **OpenCode**, **Beads (`bd`)**, and local **Software Factory** workflows.

Designed to work both as a **GitHub Template Repository** for brand-new apps and as a **drop-in overlay** (`scripts/bootstrap.py`) for existing repositories.

## What Is Included

| Layer | Files | Purpose |
| :---- | :---- | :------ |
| **Root & Domain Instructions** | `AGENTS.md`, `presets/*/AGENTS.md`, `.agents/rules/*.md` | Slim root invariants + directory-scoped `AGENTS.md` attached via directory-scoped rules referenced by Claude Code and other agents (zero text duplication). |
| **Claude Code Hooks** | ``.claude/settings.json`, `scripts/claude_code_guard.py`` | `SessionStart` (`bd prime --max-memories 15` strict protojson, fail-open `{}`) and `PreToolUse` guardrails (secrets except `.env.example`, `.beads/**`/`.dolt/**` write block, `git push` to `main` block, live-instance start/stop block, `.worktrees/**` edits allowed). |
| **Claude Code, Codex CLI & OpenCode** | `.codex/config.toml`, `.codex/hooks.json`, `opencode.json`, `.opencode/` | Native Beads hooks for Codex CLI plus matching permissions, read-only subagents, and commands for OpenCode. |
| **Shared Skills** | `.agents/skills/{feature-worktree,quality-gates,review-reply,dependency-pinning}/SKILL.md` | Reusable workflows shared across Claude Code, Codex CLI, and OpenCode. |
| **Read-Only Subagents** | `.agents/agents/{reviewer,data-guard}.md` | Independent code reviewer (`model: pro`) and security/data-integrity auditor (`model: flash`), both strictly read-only (`enable_write_tools: false`). |
| **Safety & Hygiene Scripts** | `scripts/bootstrap.py`, `scripts/post_merge_beads.py`, `scripts/guard_node_modules.py`, `scripts/check_public_hygiene.py`, `githooks/post-merge` | Project bootstrapping, post-merge Beads verification reminders, worktree `node_modules` symlink guard, and automated privacy/hygiene linting. |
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

4. Verify the harness and tests:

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
- `minimal` — multi-agent harness only (hooks, skills, subagents, Codex/OpenCode config, scripts, CI).
- `fastapi-react-postgres` — harness + domain `AGENTS.md` + `.agents/rules/*.md` + FastAPI/OpenAPI/Postgres/React/Docker starter skeletons.

## Guardrails Built In

1. **Secret Protection:** blocks reading and writing `.env`, `.env.*`, keys (`*.pem`, `*.key`), `cookies.txt`, and token directories while explicitly allowing `.env.example`.
2. **Beads/Dolt Integrity:** blocks direct edits to `.beads/**`, `.dolt/**`, and `.beads.gate.lock` (all mutations go through `bd`).
3. **Branch & Worktree Safety:** blocks `git push` targeting `main` (including bare `git push` while on `main`), allows normal edits inside `.worktrees/**`, and prevents `npm ci` from following symlinked `node_modules` outside a worktree.
4. **Live Instance Protection:** blocks commands that start, stop, or restart a running stack (`docker compose up/down/stop/restart`, `make dev/stop`, `uvicorn`, `vite` dev server) while permitting `docker compose build`, `config`, `ps`, and automated test suites.
5. **Supply-Chain Discipline:** enforces exact dependency pins (`==` + `constraints.txt`, `--save-exact` + `npm ci`, no `:latest` Docker tags) and vulnerability audits (`pip-audit`, `npm audit`).
6. **Post-Merge Beads Verification:** `githooks/post-merge` and `make beads-check` inspect merged commits/PRs and print a verification checklist without auto-closing unverified tasks.

## Testing the Starter Repository

```bash
make check
```

This runs:
- Claude Code guard tests (`tests/test_claude_code_guard.py`)
- Script unit tests (`tests/test_post_merge_beads.py`, `tests/test_guard_node_modules.py`, `tests/test_bootstrap.py`)
- Public-safety hygiene & schema validation (`scripts/check_public_hygiene.py`)

## License

MIT — see [LICENSE](LICENSE).
