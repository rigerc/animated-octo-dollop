"""Export FastAPI OpenAPI schema to api/openapi.json."""
from __future__ import annotations

import json
import sys
from pathlib import Path

API_ROOT = Path(__file__).resolve().parents[1]
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

from main import app  # noqa: E402


def main() -> int:
    target = API_ROOT / "openapi.json"
    schema = json.dumps(app.openapi(), indent=2, ensure_ascii=True) + "\n"
    target.write_text(schema, encoding="utf-8")
    print(f"Wrote OpenAPI schema to {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
