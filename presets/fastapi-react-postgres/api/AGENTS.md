# Backend Rules (`api/`)

These rules apply to `api/` and `scripts/` and extend the root `AGENTS.md`.

## Layer Boundaries

- `api/app/routers/`: thin HTTP endpoints only — strict Pydantic validation and service delegation; **no business logic**.
- `api/app/models/`: Pydantic request/response schemas only.
- `api/app/db/`: **all database access lives here** using parameterized SQL. No inline SQL outside `api/app/db/`.
- `api/app/services/`: domain logic, deterministic analytics, external integrations, and optional AI orchestration.

## API, OpenAPI & Auth Contract

- Endpoints must be idempotent, validate inputs strictly, and return explicit typed errors.
- **OpenAPI documentation is mandatory:** every new or changed FastAPI route must define `response_model`, concise `summary`/`description`, and documented error `responses={...}`.
- Regenerate `api/openapi.json` via `python3 api/scripts/export_openapi.py` and keep `api/tests/test_openapi_contract.py` passing.
- Scope all domain queries and mutations by tenant/user ID (`user_id` or `tenant_id`).

## Dependency Pinning & Supply-Chain Safety

- Pin exact versions (`==`) only in `api/requirements.txt` and `api/requirements-dev.txt` — never use `>=`, `~=`, or `*`.
- Update `api/constraints.txt` (full transitive pin set) whenever Python dependencies change, and install with `pip install -r api/requirements.txt -c api/constraints.txt`.
- Run `python3 -m pip-audit -r api/requirements.txt` and `python3 -m bandit -r api/app -ll -ii` on dependency or security-sensitive changes.

## Verification Commands

```bash
python3 api/scripts/run_tests.py
python3 api/scripts/export_openapi.py
```
