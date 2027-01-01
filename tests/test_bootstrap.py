"""Unit tests for scripts/bootstrap.py."""
from __future__ import annotations
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
import bootstrap  # noqa: E402

class TestBootstrap(unittest.TestCase):
    def test_minimal_preset_overlays_without_clobbering_existing(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            target = Path(tmpdir)
            (target / "AGENTS.md").write_text("# Custom Existing\n", encoding="utf-8")
            copied, skipped = bootstrap.bootstrap_project(target=target, project_name="Solar App", preset="minimal")
            self.assertIn("AGENTS.md", skipped)
            self.assertEqual((target / "AGENTS.md").read_text(encoding="utf-8"), "# Custom Existing\n")
            self.assertIn("CLAUDE.md", copied)
            self.assertIn("t3.json", copied)
            self.assertTrue((target / "t3.json").is_file())
            self.assertTrue((target / "scripts" / "t3_worktree_setup.py").is_file())
            self.assertTrue((target / ".claude" / "settings.json").is_file())
            self.assertTrue((target / "scripts" / "claude_code_guard.py").is_file())
            self.assertTrue((target / "scripts" / "agent_guard.py").is_file())
            self.assertTrue((target / "scripts" / "codex_pre_tool_use.py").is_file())
            self.assertTrue((target / ".pi" / "extensions" / "agent-guard.ts").is_file())
            self.assertTrue((target / ".opencode" / "plugins" / "agent-guard.ts").is_file())
            self.assertTrue((target / ".codex" / "hooks.json").is_file())
            self.assertTrue((target / "opencode.json").is_file())

    def test_fastapi_react_postgres_preset_stamps_all_layers(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            target = Path(tmpdir)
            copied, skipped = bootstrap.bootstrap_project(target=target, project_name="Orbit Tracker", bead_prefix="orbit", preset="fastapi-react-postgres")
            self.assertEqual(skipped, [])
            self.assertGreater(len(copied), 15)
            for expected in (
                "api/AGENTS.md", "api/main.py", "api/scripts/export_openapi.py",
                "api/scripts/run_tests.py", "api/tests/test_openapi_contract.py",
                "api/requirements.txt", "api/constraints.txt", "api/Dockerfile",
                "web/AGENTS.md", "web/package.json", "web/Dockerfile",
                "db/AGENTS.md", "db/migrations/001_init.sql", "infra/AGENTS.md",
                "infra/docker-compose.yml", "infra/.env.example",
                ".agents/rules/backend.md", ".agents/rules/frontend.md",
                ".agents/rules/database.md", ".agents/rules/infra.md",
            ):
                self.assertTrue((target / expected).is_file(), f"Missing {expected}")
            main_py = (target / "api" / "main.py").read_text(encoding="utf-8")
            self.assertIn("Orbit Tracker", main_py)
            self.assertNotIn("__PROJECT_NAME__", main_py)
            compose = (target / "infra" / "docker-compose.yml").read_text(encoding="utf-8")
            self.assertIn("name: orbit-tracker", compose)

if __name__ == "__main__":
    unittest.main()
