# Frontend Rules (`web/`)

These rules apply to `web/` and extend the root `AGENTS.md`.

## Stack & Conventions

- React + TypeScript + Vite (`web/src/`).
- Preserve responsive desktop and mobile layouts, dark/light color schemes, and i18n keys.

## Dependency Pinning & Worktree Safety

- Pin exact versions in `web/package.json` (`npm install --save-exact <pkg>@<version>`, avoiding new `^`/`~` ranges).
- Review `web/package-lock.json` diffs and run `npm audit` on any dependency change.
- Always use `npm ci` (never unlocked `npm install`) in CI, Docker builds, and clean installs, guarded by `scripts/guard_node_modules.py` in worktrees.

## Mandatory Playwright E2E Policy

- Any UI/UX, routing, auth, i18n, or API-integration change in `web/src` must include or update Playwright coverage in `web/tests/e2e/`.
- Run local checks before marking frontend work done:

```bash
cd web
npm run typecheck
npm run build
npm run test:e2e
```
