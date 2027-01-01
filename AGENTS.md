# AGENTS.md

## 1. Mission & Core Engineering Invariants

This repository uses a multi-agent engineering harness (compatible with **Antigravity**, **Codex CLI**, **OpenCode**, and **Beads**). Replace this overview with your project's mission after running `scripts/bootstrap.py`.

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

Place area-specific rules in directory-level `AGENTS.md` files (loaded automatically by Codex/OpenCode and via thin `.agents/rules/*.md` `trigger: glob` includes in Antigravity so text is never duplicated).

## 4. Branching, Worktrees & Runtime Safety

- Create feature branches from `main` with prefix `codex/` in an isolated worktree under `.worktrees/` (see `.agents/skills/feature-worktree/SKILL.md`):
  `git worktree add -b codex/<slug> .worktrees/<slug> main`
- Parallel work rule: keep at most two implementation Beads `in_progress` globally, each in its own branch/worktree with verified non-overlapping file and contract scope.
- Editing project files inside `.worktrees/**` is expected. Never push directly to `main`, and never commit or push without explicit user or orchestrator authority.
- **Database isolation in worktrees:** automated tests should run without touching any shared live database volume. Never run migrations or test writes from a worktree against the live instance's database; if real DB testing is required, use a separate ephemeral container/database and destroy it afterward.
- Do not start, stop, or restart a live running application stack (`docker compose up/down/stop/restart`, `make dev/stop`, dev servers) without explicit approval; read-only inspection, `docker compose build`, and automated tests are allowed.
- Never manually edit `.beads/**` or `.dolt/**` — use the `bd` CLI exclusively.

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
bd ready                                # Find available work
bd show <id>                            # View issue details and acceptance criteria
bd update <id> --claim                  # Claim work before coding
bd update <id> --notes "PR/verification" # Record progress, verification, or PR URL
bd dep add <dependent> <blocker>        # Link native blocking dependency
bd close <id> --reason "Verified in PR" # Close completed, verified work
bd prime                                # Refresh Beads context
```

### Rules

- Use `bd` for ALL task tracking — do NOT use markdown TODO lists or ad hoc `MEMORY.md` files (use `bd remember` for persistent project memory).
- Never edit `.beads/**` or `.dolt/**` directly; mutate state only via `bd`.
- Reference the Bead ID in PR titles/commits (e.g., `Closes <id>`) so post-merge checks (`make beads-check` / `githooks/post-merge`) can detect merged work.

### Issue Lifecycle, PR Checks & Session Completion

Conservative profile is the default (subordinate to explicit user/orchestrator instructions):

1. **Before coding:** check or create the issue (`bd show <id>` / `bd create`) and claim it (`bd update <id> --claim`).
2. **During work:** keep scope bounded; file follow-ups via `bd create` and link blockers via `bd dep add`.
3. **Before PR / handoff:**
   - Run all applicable quality gates (`.agents/skills/quality-gates/SKILL.md`).
   - Verify acceptance criteria against `bd show <id>` and record verification evidence / PR link via `bd update <id> --notes "..."`.
   - Leave PR-backed issues open/in-review until verified merge, or close verified completed work via `bd close <id> --reason "..."` per active workflow. Never close unverified work and never leave merged work open.
4. **Post-merge on `main`:** run `make beads-check` (or rely on `githooks/post-merge` enabled via `make hooks`), verify each referenced Bead with `bd show <id>`, close only after verification, and refresh `bd ready`.
5. **Git & sync policy:** do **not** run `git commit`, `git push`, or `bd dolt push` unless explicitly authorized by the user or active orchestrator profile.
<!-- END BEADS INTEGRATION -->
