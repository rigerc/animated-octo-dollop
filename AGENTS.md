# AGENTS.md

## 1. Mission & Core Engineering Invariants

This repository uses a multi-agent engineering harness (compatible with **Claude Code**, **Codex CLI**, **OpenCode**, **T3 Code**, and **Beads**). Replace this overview with your project's mission after running `scripts/bootstrap.py`.

Hard invariants:

1. **Single source of truth** — keep authoritative state in your primary database/store; avoid hidden duplicated state.
2. **Deterministic before probabilistic** — compute deterministic logic and validations before any LLM/AI layer.
3. **Strict layer boundaries** — keep HTTP routers thin, database access isolated in a dedicated DB layer, and domain logic modular.
4. **Idempotency everywhere** — syncs, migrations, and mutating endpoints must handle retries safely; no silent failures.
5. **Backward compatibility & production safety** — avoid destructive schema changes and unrequested infrastructure (queues, workers, microservices).

## 2. Security, Secrets & Supply Chain

- Never read, print, log, or commit real secrets (`.env`, `.env.*`, tokens, private keys, `cookies.txt`). Only `.env.example` is tracked and readable as a template.
- Logs must never emit API keys, OAuth tokens, passwords, session/CSRF tokens, or raw sensitive payloads.
- **Dependency pinning:** never add dependencies without explicit justification or upgrade unrelated packages opportunistically.
  - Pin exact versions (`==` + `constraints.txt` in Python; `--save-exact` + `npm ci` + `package-lock.json` integrity in Node/web; no floating `>=`/`^`/`~` or `:latest` Docker tags).
  - Run security audits (`pip-audit`, `npm audit`, `bandit`) whenever dependencies or security-sensitive paths change. See `.agents/skills/dependency-pinning/SKILL.md`.

## 3. Domain Rules (Source of Truth per Area)

Place area-specific rules in directory-level `AGENTS.md` files (loaded automatically by Codex/OpenCode and referenced from `CLAUDE.md` for Claude Code so text is never duplicated).

## 4. Branching, Worktrees & Runtime Safety

- **T3 Code first:** for implementation tasks launched in T3 Code, select **New worktree** before the first prompt and let T3 Code create/manage the branch and directory. The repository's `t3.json` sets `defaultThreadEnvMode: "worktree"`; T3 Code's worktree path and branch prefix are configured in its Worktrees settings.
- Never run `git worktree add`, `git switch`, or `git checkout` to create/switch branches inside a T3-managed worktree. Do not assume T3-managed worktrees live under `.worktrees/`.
- Outside T3 Code, use the manual Git fallback in `.agents/skills/feature-worktree/SKILL.md`. Keep parallel implementation scopes non-overlapping.
- Editing project files inside any assigned worktree is expected. Direct pushes to `main` are permitted by the agent guard; never commit or push any branch without explicit user or orchestrator authority.
- **Isolation boundary:** Git worktrees isolate files and branches, not databases, ports, Docker names, or other shared services. Automated tests must not write to shared live database volumes; use mocks or a separate ephemeral database.
- Never share `node_modules` across worktrees. Use `scripts/guard_node_modules.py`; T3 Code runs `scripts/t3_worktree_setup.py` on worktree creation to install npm dependencies only when a committed lockfile exists.
- Do not start, stop, or restart a live running application stack (`docker compose up/down/stop/restart`, `make dev/stop`, dev servers) without explicit approval.
- Never manually edit `.beads/**` or `.dolt/**` — use the `bd` CLI exclusively.
- **Shared agent enforcement:** `scripts/agent_guard.py` is the canonical pre-tool policy engine. Claude Code, Codex CLI, OpenCode, and Pi use native adapters around it. Keep policy changes in the shared engine and add regression coverage for every adapter; do not fork policy logic into agent-specific scripts.
- Codex project hooks require trust review after changes (`/hooks`). OpenCode loads `.opencode/plugins/agent-guard.ts`; Pi loads `.pi/extensions/agent-guard.ts`. If an adapter cannot load or evaluate the policy, it must fail closed rather than silently allow the tool.
- **Shared Beads workspace:** linked Git worktrees in the same repository normally use the primary repository's shared `.beads` workspace. Initialize once from the primary checkout; do not run `bd init` per worktree or create per-worktree databases by default. `BEADS_DIR`, `.beads/redirect`, and a worktree-local database with metadata can override discovery, so inspect workspace selection before changing configuration or cleaning up unexpected `.beads` directories.
- **Dolt synchronization:** local linked worktrees share issue state directly; they do not need `bd dolt pull/push` merely because a worktree was created. Use `bd dolt pull` / `bd dolt push` for configured cross-clone or cross-machine synchronization, and synchronize frequently for genuine multi-writer workflows. Coordinate issue ownership to prevent duplicate work.

## Beads startup and initialization (all agents)

At session start, use the output from `scripts/beads_startup.py` as the workspace status. If the `bd` CLI is installed but the repository has no initialized Beads workspace, proactively tell the user and recommend `bd init --prefix <project-slug>` from the primary checkout. Offer to run it on the user's behalf; run it only after explicit user approval, then run `bd prime`. Never initialize automatically or from a linked worktree. If `bd` is missing, explain that the CLI must be installed first. If workspace metadata exists but the probe fails, or the probe output is malformed, treat the state as unknown and diagnose it; do not recommend `bd init` as a repair for a detection/runtime error.

## Impeccable design tooling (all agents)

- Impeccable setup is primary-checkout-only. First detect whether the current checkout is a linked Git worktree by comparing `git rev-parse --git-dir` with `git rev-parse --git-common-dir`. If they differ, never recommend, offer, or run Impeccable installation, and skip its startup check.
- From the primary checkout only, for frontend/UI work, check whether the project contains an `.impeccable/` directory. If present, run `npx -y impeccable@latest check` at startup. This is read-only: it reports whether the project has an Impeccable skill installation and whether updates are available; it does not install or update. If it reports that Impeccable is not installed, recommend the install command below.
- If `.impeccable/` is absent and UI work is relevant in the primary checkout, explain the benefit and recommend `npx -y impeccable@latest install --scope=project --providers=pi,opencode,codex,claude -y`. Offer to run it, but execute only after explicit user approval.
- Do not add a harness-owned Impeccable skill, wrapper, or custom detector. The official installer owns provider-specific integration and its skill/hooks.
- After installation, reload/restart the coding tool if required, then run `/impeccable init` (Codex: `$impeccable init`) with user participation. Enable automatic checks only after explaining hook/trust requirements and receiving approval (`/impeccable hooks on`).
- The Impeccable CLI contract specifies Node.js 22.18.0 or later. Check `node --version` if the CLI cannot run.
- See https://impeccable.style/docs/cli/ for the official CLI reference.

## 5. Review, PR Threads & Quality Gates

- Run every applicable gate from `.agents/skills/quality-gates/SKILL.md` (or `make check`) before opening a PR or declaring work done.
- Independent review checks requirements, diff, tests, contracts (e.g., OpenAPI drift), dependency pins, and security boundaries for the current revision; any code change invalidates prior review.
- For unresolved GitHub PR review comments, follow `.agents/skills/review-reply/SKILL.md`: fix with regression tests, verify gates, push (when authorized), reply **in the same review thread** with summary + commit hash + validation command/result, and resolve only after posting that reply.
- Never auto-merge pull requests. Ambiguous product or security decisions belong in a dedicated `decision` Bead with blocking edges (`bd dep add <dependent> <blocker>`) only on affected work.

<!-- BEGIN BEADS INTEGRATION v:1 profile:minimal -->
## Beads Issue Tracker

This project uses **bd (beads)** for durable task tracking. Run `bd prime` when context is missing or stale.

### Quick Reference

```bash
bd ready
bd show <id>
bd update <id> --claim
bd update <id> --notes "PR/verification"
bd dep add <dependent> <blocker>
bd close <id> --reason "Verified in PR"
bd prime
```

### Rules

- Use `bd` for ALL task tracking — do NOT use markdown TODO lists or ad hoc `MEMORY.md` files (use `bd remember` for persistent project memory).
- Never edit `.beads/**` or `.dolt/**` directly; mutate state only via `bd`.
- Reference the Bead ID in PR titles/commits (e.g., `Closes <id>`) so post-merge checks (`make beads-check` / `githooks/post-merge`) can detect merged work.

### Issue Lifecycle, PR Checks & Session Completion

Conservative profile is the default (subordinate to explicit user/orchestrator instructions):

1. **Before coding:** check or create the issue (`bd show <id>` / `bd create`) and claim it (`bd update <id> --claim`).
2. **During work:** keep scope bounded; file follow-ups via `bd create` and link blockers via `bd dep add`.
3. **Before PR / handoff:** run all applicable quality gates, verify acceptance criteria, and record verification evidence / PR link via `bd update <id> --notes "..."`.
4. **Post-merge on `main`:** run `make beads-check`, verify each referenced Bead, close only after verification, and refresh `bd ready`.
5. **Git & sync policy:** do **not** run `git commit`, `git push`, or `bd dolt push` unless explicitly authorized by the user or active orchestrator profile.
<!-- END BEADS INTEGRATION -->
