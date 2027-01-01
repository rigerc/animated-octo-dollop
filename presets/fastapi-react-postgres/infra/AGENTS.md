# Infrastructure & Compose Rules (`infra/`)

These rules apply to `infra/` and extend the root `AGENTS.md`.

## Secrets & Exposure

- `infra/.env.example` documents every required environment variable with placeholders only.
- `infra/.env` is local-only and **never** read, logged, or committed by agents.
- Keep PostgreSQL and internal services bound to private/loopback networks only.

## Image Pinning & Live Instance Safety

- Never introduce `:latest` image tags in Dockerfiles or Compose files; pin explicit versions (and prefer `@sha256:...` digests in production).
- Do **not** start, stop, or restart a live running Compose stack (`docker compose up/down/stop/restart/kill`) without explicit user approval.
- Safe validation commands:

```bash
cd infra
docker compose config -q
docker compose build api web
```
