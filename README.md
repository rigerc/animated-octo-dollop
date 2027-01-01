# agent-harness-starter

A project-scoped multi-agent engineering harness for **Claude Code**, **Codex CLI**, **OpenCode**, **Pi**, **T3 Code**, **Beads**, and **Impeccable** design tooling.

Use this repository as a GitHub template, or overlay its harness onto an existing repository with `scripts/bootstrap.py`. No global agent configuration or network access is required at agent startup.

## What is included

- **Project instructions:** `AGENTS.md`, `CLAUDE.md`, and shared directory-scoped skills and read-only subagents.
- **Shared policy engine:** `scripts/agent_guard.py` with native Claude Code, Codex CLI, OpenCode, and Pi adapters.
- **Project-scoped startup hooks:** each supported agent verifies the checked-in harness on session start by running `scripts/bootstrap.py --target <repo> --if-needed`. A repository-local `.agent-harness.json` marker makes this check idempotent.
- **T3 Code:** `t3.json` and `scripts/t3_worktree_setup.py` configure isolated worktree threads and lockfile-based dependency setup.
- **Beads:** cross-agent lifecycle hooks, CLI/workspace detection, explicit init recommendations with user-approved execution, context priming, and a post-merge verification reminder.
- **Impeccable:** cross-agent design workflow instructions, local status detection, an approved installer/update wrapper, and deterministic detector tooling for UI quality checks.
- **Safety and hygiene:** secret-path protection, Beads/Dolt mutation protection, worktree safety, dependency pinning, and CI checks.

## Quick start: GitHub template

1. Create a repository using this template and clone it.
2. Open the repository with Claude Code, Codex CLI, OpenCode, or Pi. Its project-scoped startup hook verifies the checked-in harness and writes `.agent-harness.json` once.
3. If your workflow uses Beads, the agent checks the `bd` CLI and workspace separately. If the CLI is installed but no workspace exists, it recommends `bd init --prefix my-app` and offers to run it after your confirmation. Initialization is never automatic.
4. For frontend/UI work, check Impeccable with `make impeccable-status`. If absent, the agent recommends `npx -y impeccable install` and offers to run the interactive provider-aware installer after approval. After install/reload, run `/impeccable init` (Codex: `$impeccable init`) and optionally `/impeccable document`; enable hooks only with approval.
5. Activate the optional Git post-merge hook: `make hooks`.
6. Run `make check`.

The startup hook is local to this repository. It does not install global settings, clone another repository, or fetch files over the network. Beads startup checks for an existing workspace; when the CLI explicitly reports a missing Beads database and no workspace metadata/configuration exists, it instructs the agent to recommend `bd init` and offer to execute it with user approval. A missing CLI is reported separately. Generic CLI/runtime errors, invalid output, and existing workspace metadata with a failed probe are treated as unknown/detection errors, never as a reason to initialize. If required harness files are missing from a template clone, bootstrap stops with an explicit error rather than silently proceeding with partial policy enforcement.

## Overlay onto an existing repository

From a clone of this starter repository, run:

```bash
python3 scripts/bootstrap.py \
  --target /path/to/your-existing-repo \
  --project-name my-existing-app \
  --bead-prefix my-existing-app
```

Existing target files are preserved. Review the copied project instructions and agent settings, then open the target repository in your coding agent. The project-scoped startup hook will verify and mark the installed harness.

Use `--force` only when intentionally replacing existing harness files. The bootstrapper has no stack presets; application architecture and dependencies remain decisions of the target project.

## Agent integrations

- **Claude Code:** `.claude/settings.json` verifies the harness and checks Beads plus Impeccable on `SessionStart`; it runs `bd prime` only when a workspace is initialized, otherwise it prints the actionable Beads status; `PreToolUse` delegates to the shared policy engine.
- **Codex CLI:** `.codex/hooks.json` verifies the harness on `SessionStart`, checks Beads plus Impeccable, primes initialized Beads workspaces without initializing them, retains Beads lifecycle hooks, and enforces pre-tool policy. Review and trust project hooks with `/hooks` after changes.
- **OpenCode:** `.opencode/plugins/agent-guard.ts` verifies the harness during plugin setup, checks/primes Beads without initializing it, and registers the shared pre-tool guard.
- **Pi:** `.pi/extensions/agent-guard.ts` verifies the harness on `session_start`, injects Beads and Impeccable status/instructions into the agent prompt, primes initialized workspaces, and registers the shared pre-tool guard.

All four native integrations use repository-local files and execute from the Git root. Beads and Impeccable guidance is shared in `AGENTS.md` and `.agents/skills/impeccable/SKILL.md`; native adapters surface startup status where supported. Impeccable itself installs the provider-specific skill and design-check hook using its official CLI. Keep policy logic in shared scripts, not agent-specific copies.

## Impeccable design workflow

Impeccable supports Claude Code, Codex CLI, OpenCode, Pi, Gemini CLI, GitHub Copilot and other coding agents. The official installer selects the provider-specific build.

```bash
make impeccable-status                 # local/read-only detection
make impeccable-install                # interactive installer; run only after user approval
make impeccable-check                  # check for an available CLI update
make impeccable-update                 # update after user approval
make impeccable-detect TARGET=src/     # deterministic UI detector
```

After installation, reload the agent and run `/impeccable init` (Codex: `$impeccable init`) to create `PRODUCT.md`. Use `/impeccable document` to capture an existing design system in `DESIGN.md`. Automatic design hooks are separately enabled with `/impeccable hooks on`; review provider hook trust requirements and obtain approval first. The helper does not install or enable anything during startup.

See [Impeccable installation](https://impeccable.style/tutorials/getting-started/), [CLI reference](https://impeccable.style/docs/cli/), and [automatic checks](https://impeccable.style/docs/hooks/).

## Guardrails

1. Protect secrets such as `.env`, private keys, and token files while allowing example templates.
2. Route Beads/Dolt mutations through the `bd` CLI; do not edit their data directories directly.
3. Protect branches and worktree boundaries, including T3-managed worktrees.
4. Prevent accidental start, stop, or restart of a live application stack.
5. Enforce exact dependency pins and vulnerability audits.
6. Fail closed if a native adapter cannot locate or evaluate the shared policy engine.

These hooks are defense-in-depth, not a complete sandbox. Use OS/container permissions, branch protection, secret isolation, and human approval for high-impact actions.

## Beads and Git worktrees

Linked worktrees in one repository normally share the primary checkout's Beads workspace. Initialize Beads once from the primary checkout; do not create a separate database per worktree by default. Inspect `BEADS_DIR`, `.beads/redirect`, or worktree-local Beads metadata before changing workspace configuration.

## Testing

```bash
make check
```

This runs native guard tests, script unit tests, JSON/schema validation, and public-safety hygiene checks.

## License

MIT — see [LICENSE](LICENSE).
