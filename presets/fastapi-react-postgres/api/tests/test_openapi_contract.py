"""Verify committed OpenAPI contract matches live FastAPI app schema."""
from __future__ import annotations

import json
import unittest
from importlib.util import find_spec
from pathlib import Path

if find_spec("fastapi"):
    from main import app
else:
    app = None


class TestOpenAPIContract(unittest.TestCase):
    @unittest.skipIf(app is None, "fastapi is not installed")
    def test_health_endpoint_is_documented(self) -> None:
        schema = app.openapi()
        paths = schema.get("paths", {})
        self.assertIn("/health", paths)
        get_op = paths["/health"]["get"]
        self.assertTrue(get_op.get("summary"))
        self.assertIn("200", get_op.get("responses", {}))

    @unittest.skipIf(app is None, "fastapi is not installed")
    def test_committed_openapi_matches_generated_schema(self) -> None:
        target = Path(__file__).resolve().parents[1] / "openapi.json"
        if not target.is_file():
            self.skipTest("Run `python3 api/scripts/export_openapi.py` to generate initial openapi.json")
        generated = json.dumps(app.openapi(), indent=2, ensure_ascii=True) + "\n"
        committed = target.read_text(encoding="utf-8")
        self.assertEqual(
            committed,
            generated,
            "api/openapi.json is stale; run `python3 api/scripts/export_openapi.py`",
        )


if __name__ == "__main__":
    unittest.main()
