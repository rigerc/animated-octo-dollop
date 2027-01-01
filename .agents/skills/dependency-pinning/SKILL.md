---
name: dependency-pinning
description: >-
  Enforce supply-chain safety and reproducible dependency pinning across Python,
  Node/web, and Docker images. Use before adding, upgrading, or auditing any
  third-party package or container base image.
---

# Dependency Pinning & Supply-Chain Policy

Follow these rules whenever adding or updating any external library, lockfile, or container image.

## Core Rules

1. **Justify every new dependency:** do not introduce packages for trivial helpers or upgrade unrelated dependencies opportunistically.
2. **No floating version ranges:** never add `>=`, `~=`, `>`, `^`, `~`, `*`, or mutable `:latest` tags.
3. **Audit before merging:** run vulnerability scanners on every dependency change.

## Python (`api/`)

- Pin exact versions (`==`) in `requirements.txt` and `requirements-dev.txt`.
- Maintain full transitive pins in `constraints.txt` and install via:
  ```bash
  pip install -r api/requirements.txt -c api/constraints.txt
  ```
- Keep runtime and dev dependencies separate.
- Prefer hash-verified installs (`--require-hashes`) when adopting a hash-locked toolchain.
- Run security checks:
  ```bash
  python3 -m pip-audit -r api/requirements.txt
  python3 -m bandit -r api/app -ll -ii
  ```

## Node / Frontend (`web/`)

- Install new packages with exact versions (`npm install --save-exact <pkg>@<version>`).
- Commit `package-lock.json` (which records `sha512` integrity hashes) and inspect its diff for unexpected transitive packages or lifecycle scripts.
- Always use `npm ci` (never unlocked `npm install`) in CI, Dockerfiles, and clean installs, protected by `scripts/guard_node_modules.py` in worktrees.
- Run `npm audit` after any change to `package.json` or `package-lock.json`.

## Docker & Compose (`infra/`)

- Pin base and service images to explicit version tags — never `:latest`.
- For production deployments, prefer immutable image digests (`image@sha256:...`).
- Keep image upgrades in separate, reviewable changes from application library upgrades.
