# agent-harness-starter

A project-scoped multi-agent engineering harness for **Claude Code**, **Codex CLI**, **OpenCode**, **Pi**, **T3 Code**, **Beads**, and **Impeccable** design tooling.

Use this repository as a GitHub template, or overlay its harness onto an existing repository with `scripts/bootstrap.py`. No global agent configuration or automatic installation is performed at startup; when `.impeccable/` exists, the agent runs the official CLI update check.

## What is included

- **Project instructions:** `AGENTS.md`, `CLAUDE.md`, and shared directory-scoped skills and read-only subagents.
- **Shared policy engine:** `scripts/agent_guard.py` with native Claude Code, Codex CLI, OpenCode, and Pi adapters.
- **Project-scoped startup hooks:** each supported agent verifies the checked-in harness on session start by running `scripts/bootstrap.py --target <repo> --if-needed`. A repository-local `.agent-harness.json` marker makes this check idempotent.
- **T3 Code:** `t3.json` and `scripts/t3_worktree_setup.py` configure isolated worktree threads and lockfile-based dependency setup.
- **Beads:** cross-agent lifecycle hooks, CLI/workspace detection, explicit init recommendations with user-approved execution, context priming, and a post-merge verification reminder.
- **Impeccable:** lightweight project-folder detection and official CLI install/update checks; the upstream installer owns provider-specific skills and hooks.
- **Safety and hygiene:** secret-path protection, Beads/Dolt mutation protection, worktree safety, dependency pinning, and CI checks.

## Quick start: GitHub template

1. Create a repository using this template and clone it.
2. Open the repository with Claude Code, Codex CLI, OpenCode, or Pi. Its project-scoped startup hook verifies the checked-in harness and writes `.agent-harness.json` once.
3. If your workflow uses Beads, the agent checks the `bd` CLI and workspace separately. If the CLI is installed but no workspace exists, it recommends `bd init --prefix my-app` and offers to run it after your confirmation. Initialization is never automatic.
4. For frontend/UI work from the primary checkout, the agent checks for `.impeccable/`. If absent, it recommends `npx -y impeccable@latest install --scope=project --providers=pi,opencode,codex,claude -y` and offers to run it after approval. If present, it runs `npx -y impeccable@latest check`, a read-only check for installation and update availability. If the CLI reports no project installation, the agent recommends the project install command. Impeccable checks and install recommendations are always skipped in linked Git worktrees. The Impeccable CLI requires Node.js 22.18.0 or later. After install/reload, run `/impeccable init` (Codex: `$impeccable init`).
5. Bootstrap automatically activates the checked-in Git hooks by setting the repository-local `core.hooksPath` to `githooks`. Use `make hooks` only to re-activate them manually if that setting is changed.
6. Run `make check`.

The startup hook is local to this repository. Bootstrap activates the repository-local Git hooks (`core.hooksPath=githooks`) without changing global Git configuration. It does not clone another repository or fetch files over the network. Beads startup checks for an existing workspace; when the CLI explicitly reports a missing Beads database and no workspace metadata/configuration exists, it instructs the agent to recommend `bd init` and offer to execute it with user approval. A missing CLI is reported separately. Generic CLI/runtime errors, invalid output, and existing workspace metadata with a failed probe are treated as unknown/detection errors, never as a reason to initialize. If required harness files are missing from a template clone, bootstrap stops with an explicit error rather than silently proceeding with partial policy enforcement.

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

- **Claude Code:** `.claude/settings.json` verifies the harness and checks Beads and detects Impeccable on `SessionStart`; it runs `bd prime` only when a workspace is initialized, otherwise it prints the actionable Beads status; `PreToolUse` delegates to the shared policy engine.
- **Codex CLI:** `.codex/hooks.json` verifies the harness on `SessionStart`, checks Beads and detects Impeccable, primes initialized Beads workspaces without initializing them, retains Beads lifecycle hooks, and enforces pre-tool policy. Review and trust project hooks with `/hooks` after changes.
- **OpenCode:** `.opencode/plugins/agent-guard.ts` verifies the harness during plugin setup, checks/primes Beads without initializing it, and registers the shared pre-tool guard.
- **Pi:** `.pi/extensions/agent-guard.ts` verifies the harness on `session_start`, injects Beads and Impeccable detection/update-check results into the agent prompt, primes initialized workspaces, and registers the shared pre-tool guard.

All four native integrations use repository-local files and execute from the Git root. Beads guidance is shared in `AGENTS.md`; native adapters surface startup status where supported. Impeccable is managed by its official CLI, not a harness-owned skill or wrapper.

## Impeccable design workflow

Impeccable startup checks and installation recommendations run only from the primary checkout, never from a linked Git worktree. Adapters detect worktrees by comparing `git rev-parse --git-dir` and `git rev-parse --git-common-dir`. In the primary checkout, agents check only for the project-local `.impeccable/` directory. If present, they run the read-only CLI check (it reports update availability but does not install or update):

```bash
npx -y impeccable@latest check
```

If absent and frontend/UI work is relevant in the primary checkout, recommend this project-scoped, non-interactive install and offer to run it after explicit approval:

```bash
npx -y impeccable@latest install --scope=project --providers=pi,opencode,codex,claude -y
```

The CLI requires Node.js 22.18.0 or later. If `check` reports that Impeccable is not installed in the project, recommend the install command above. After installation, reload the agent and run `/impeccable init` (Codex: `$impeccable init`). Provider-specific skills and hooks are managed by the official installer.

See [Impeccable installation](https://impeccable.style/tutorials/getting-started/) and [CLI reference](https://impeccable.style/docs/cli/).

## Guardrails

1. Protect secrets such as `.env`, private keys, and token files while allowing example templates.
2. Route Beads/Dolt mutations through the `bd` CLI; do not edit their data directories directly.
3. Protect worktree boundaries, including T3-managed worktrees. The shared agent guard permits explicit pushes to `main`; GitHub branch protection and required reviews remain the authoritative controls.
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
