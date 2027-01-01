---
name: impeccable
description: Use Impeccable for frontend design, UI iteration, design critique, accessibility/performance audits, and deterministic anti-pattern detection.
---

# Impeccable workflow

Use this skill for frontend/UI implementation and review. Impeccable supports many coding agents; use the command syntax native to the active agent. Most agents invoke /impeccable; Codex uses $impeccable.

## Check and install

1. Run python3 scripts/impeccable_tooling.py --status. This is a local, read-only check.
2. If absent and the task involves UI, explain that Impeccable adds reusable design commands, product/design context, and deterministic UI checks. Recommend npx -y impeccable install and offer to run python3 scripts/impeccable_tooling.py --install.
3. Never install without explicit user approval. The installer is interactive and asks which coding tool/provider to target and whether to install at project or user scope. Do not pass --force; preserve existing skills.
4. Reload/restart the coding tool if requested by the installer.
5. Check for updates with python3 scripts/impeccable_tooling.py --check; update with --update only after user approval.

## Initialize project context

- Run /impeccable init (Codex: $impeccable init) in the agent chat with the user. It inspects the project, asks for missing product context, and writes PRODUCT.md.
- For an existing UI/design system, use /impeccable document to capture visual rules in DESIGN.md. Review generated context for accuracy.
- Enable automatic checks only if the user approves: /impeccable hooks on. Review provider hook permissions/trust prompts; do not enable hooks silently.

## Use and verify

- Prefer a narrow target and preserve existing product behavior, brand, tokens, components, accessibility, and responsive constraints.
- Use commands such as /impeccable shape, critique, audit, polish, harden, adapt, and optimize as appropriate.
- Run deterministic checks with python3 scripts/impeccable_tooling.py --detect src/ or npx impeccable detect src/.
- Detector exit code 0 means no findings, 2 means findings were reported, and 1 means the scan could not be completed. Fix relevant findings; do not blanket-ignore rules.
- The CLI requires Node.js 18.19+. The wrapper does not install or update anything unless --install or --update is explicitly invoked.

Official references:
- https://impeccable.style/tutorials/getting-started/
- https://impeccable.style/docs/cli/
- https://impeccable.style/docs/hooks/
