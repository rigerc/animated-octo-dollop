"""Unit tests for scripts/bootstrap.py."""
from __future__ import annotations

import json
import sys
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
import bootstrap  # noqa: E402


class TestBootstrap(unittest.TestCase):
    def _starter(self, root: Path) -> Path:
        for rel in bootstrap.CORE_PATHS:
            path = root / rel
            if rel in {".codex", ".opencode", ".claude", ".pi", ".agents/agents",
                       ".agents/skills"}:
                path.mkdir(parents=True, exist_ok=True)
                (path / "sample.txt").write_text("sample", encoding="utf-8")
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("project=__PROJECT_NAME__ prefix=__BEAD_PREFIX__\n",
                                encoding="utf-8")
        for rel in bootstrap.REQUIRED_FILES:
            required = root / rel
            if not required.is_file():
                required.parent.mkdir(parents=True, exist_ok=True)
                required.write_text("required harness asset\n", encoding="utf-8")
        return root

    def test_overlay_preserves_existing_files_and_renders_project_values(self):
        with tempfile.TemporaryDirectory() as source, tempfile.TemporaryDirectory() as target:
            starter = self._starter(Path(source))
            target_root = Path(target)
            (target_root / "AGENTS.md").write_text("# Custom\n", encoding="utf-8")
            copied, skipped = bootstrap.bootstrap_project(
                target=target_root, project_name="Solar App",
                starter_root=starter,
            )
            self.assertIn("AGENTS.md", skipped)
            self.assertEqual((target_root / "AGENTS.md").read_text(), "# Custom\n")
            self.assertIn("CLAUDE.md", copied)
            self.assertIn(bootstrap.HARNESS_MARKER, copied)
            self.assertIn("Solar App", (target_root / "CLAUDE.md").read_text())
            self.assertTrue((target_root / ".claude" / "sample.txt").is_file())
            marker = json.loads((target_root / bootstrap.HARNESS_MARKER).read_text())
            self.assertEqual(marker["project_name"], "Solar App")
            self.assertEqual(marker["bead_prefix"], "solar-app")

    def test_template_clone_marks_existing_harness_ready(self):
        with tempfile.TemporaryDirectory() as source:
            starter = self._starter(Path(source))
            copied, skipped = bootstrap.bootstrap_project(
                target=starter, project_name="Template Clone",
                starter_root=starter, if_needed=True,
            )
            self.assertEqual(skipped, [])
            self.assertEqual(copied, [bootstrap.HARNESS_MARKER])
            self.assertTrue((starter / bootstrap.HARNESS_MARKER).is_file())
            copied_again, skipped_again = bootstrap.bootstrap_project(
                target=starter, project_name="Template Clone",
                starter_root=starter, if_needed=True,
            )
            self.assertEqual((copied_again, skipped_again), ([], []))

    def test_existing_marker_does_not_hide_missing_harness_assets(self):
        with tempfile.TemporaryDirectory() as source:
            starter = self._starter(Path(source))
            bootstrap.bootstrap_project(
                target=starter, starter_root=starter, if_needed=True,
            )
            (starter / ".claude" / "settings.json").unlink()
            with self.assertRaises(FileNotFoundError):
                bootstrap.bootstrap_project(
                    target=starter, starter_root=starter, if_needed=True,
                )

    def test_bootstrap_installs_git_hooks_for_template_and_overlay(self):
        with tempfile.TemporaryDirectory() as source, tempfile.TemporaryDirectory() as target:
            starter = self._starter(Path(source))
            hooks = starter / "githooks" / "post-merge"
            hooks.parent.mkdir(parents=True, exist_ok=True)
            hooks.write_text("#!/bin/sh\\nexit 0\\n", encoding="utf-8")
            target_root = Path(target)
            subprocess.run(["git", "init", "-q", str(target_root)], check=True)
            bootstrap.bootstrap_project(target=target_root, starter_root=starter)
            configured = subprocess.run(
                ["git", "-C", str(target_root), "config", "--local", "--get", "core.hooksPath"],
                check=True, capture_output=True, text=True,
            )
            self.assertEqual(configured.stdout.strip(), "githooks")

            # Bootstrap is idempotent and repairs a removed hooksPath setting.
            subprocess.run(
                ["git", "-C", str(target_root), "config", "--local", "--unset", "core.hooksPath"],
                check=True,
            )
            bootstrap.bootstrap_project(
                target=target_root, starter_root=starter, if_needed=True,
            )
            configured_again = subprocess.run(
                ["git", "-C", str(target_root), "config", "--local", "--get", "core.hooksPath"],
                check=True, capture_output=True, text=True,
            )
            self.assertEqual(configured_again.stdout.strip(), "githooks")

    def test_self_bootstrap_fails_if_checked_in_assets_are_missing(self):
        with tempfile.TemporaryDirectory() as source:
            starter = Path(source)
            (starter / "AGENTS.md").write_text("only one file", encoding="utf-8")
            with self.assertRaises(FileNotFoundError):
                bootstrap.bootstrap_project(
                    target=starter, starter_root=starter, if_needed=True,
                )


if __name__ == "__main__":
    unittest.main()
