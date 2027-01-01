"""Tests for the read-only Impeccable status and explicit CLI wrapper."""
from __future__ import annotations

import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))
import impeccable_tooling  # noqa: E402


class Result:
    def __init__(self, returncode=0, stdout="", stderr=""):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


class TestImpeccableTooling(unittest.TestCase):
    def test_missing_installation_is_recommended_without_running_npx(self):
        with tempfile.TemporaryDirectory() as directory:
            output = io.StringIO()
            with patch.object(impeccable_tooling.shutil, "which", side_effect=lambda name: "/usr/bin/" + name if name in ("node", "npx") else None):
                with patch.object(impeccable_tooling.subprocess, "run", return_value=Result(stdout="v22.1.0")) as run:
                    with redirect_stdout(output):
                        self.assertEqual(impeccable_tooling.status(Path(directory)), 0)
            run.assert_called_once_with(["/usr/bin/node", "--version"], capture_output=True, text=True, check=False)
            self.assertIn("npx impeccable install", output.getvalue())

    def test_installed_project_reports_init_step(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            marker = root / ".agents/skills/impeccable"
            marker.mkdir(parents=True)
            (marker / "SKILL.md").write_text("name: impeccable")
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(impeccable_tooling.status(root), 0)
            self.assertIn("Impeccable is installed", output.getvalue())
            self.assertIn("/impeccable init", output.getvalue())

    def test_cli_action_requires_supported_node_and_uses_npx(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(impeccable_tooling.shutil, "which", side_effect=lambda name: "/usr/bin/" + name):
                with patch.object(impeccable_tooling.subprocess, "run", side_effect=[
                    Result(stdout="v22.0.0"), Result(returncode=0)
                ]) as run:
                    self.assertEqual(impeccable_tooling.run_cli(Path(directory), ["install"]), 0)
            self.assertEqual(run.call_args_list[1].args[0], ["/usr/bin/npx", "--yes", "impeccable@latest", "install"])
            self.assertEqual(run.call_args_list[1].kwargs["cwd"], Path(directory))

    def test_check_action_maps_to_official_cli(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(impeccable_tooling.shutil, "which", side_effect=lambda name: "/usr/bin/" + name):
                with patch.object(impeccable_tooling.subprocess, "run", side_effect=[
                    Result(stdout="v22.0.0"), Result(returncode=0)
                ]) as run:
                    self.assertEqual(impeccable_tooling.run_cli(Path(directory), ["check"]), 0)
            self.assertEqual(run.call_args_list[1].args[0], ["/usr/bin/npx", "--yes", "impeccable@latest", "check"])

    def test_old_node_blocks_mutating_command(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(impeccable_tooling.shutil, "which", side_effect=lambda name: "/usr/bin/" + name):
                with patch.object(impeccable_tooling.subprocess, "run", return_value=Result(stdout="v16.20.0")) as run:
                    self.assertEqual(impeccable_tooling.run_cli(Path(directory), ["install"]), 1)
            self.assertEqual(run.call_count, 1)

    def test_user_scope_install_is_detected(self):
        with tempfile.TemporaryDirectory() as directory:
            user_skill = Path(directory) / ".claude/skills/impeccable/SKILL.md"
            user_skill.parent.mkdir(parents=True)
            user_skill.write_text("name: impeccable")
            with patch.object(impeccable_tooling.Path, "home", return_value=Path(directory)):
                self.assertIn(str(user_skill) + " (user scope)", impeccable_tooling.installed(Path(directory) / "project"))


if __name__ == "__main__":
    unittest.main()
