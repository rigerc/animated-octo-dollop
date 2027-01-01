"""Tests for the non-mutating Beads startup helper."""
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
import beads_startup  # noqa: E402


class Result:
    def __init__(self, returncode=0, stdout="", stderr=""):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


class TestBeadsStartup(unittest.TestCase):
    def setUp(self):
        patcher = patch.object(beads_startup.shutil, "which", return_value="/usr/bin/bd")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_initialized_workspace_runs_prime(self):
        with tempfile.TemporaryDirectory(prefix="sample-app-") as directory:
            calls = []
            def run(args, **kwargs):
                calls.append(args)
                return Result(stdout="[]" if args[1:4] == ["list", "--all", "--json"] else "Beads tasks")
            output = io.StringIO()
            with patch.object(beads_startup.subprocess, "run", side_effect=run):
                with redirect_stdout(output):
                    self.assertEqual(beads_startup.run_startup(Path(directory)), 0)
            self.assertEqual([call[1:] for call in calls], [
                ["list", "--all", "--json"], ["prime"],
            ])
            self.assertIn("Beads tasks", output.getvalue())
            self.assertNotIn("init", output.getvalue())

    def test_uninitialized_workspace_suggests_init_without_running_it(self):
        with tempfile.TemporaryDirectory(prefix="sample-app-") as directory:
            calls = []
            def run(args, **kwargs):
                calls.append(args)
                return Result(returncode=1, stderr="no beads database found")
            output = io.StringIO()
            with patch.object(beads_startup.subprocess, "run", side_effect=run):
                with redirect_stdout(output):
                    self.assertEqual(beads_startup.run_startup(Path(directory)), 0)
            self.assertEqual(len(calls), 1)
            self.assertIn("bd init --prefix sample-app", output.getvalue())
            self.assertIn("explicit user approval", output.getvalue())

    def test_missing_cli_is_reported_separately(self):
        with tempfile.TemporaryDirectory() as directory:
            output = io.StringIO()
            with patch.object(beads_startup.shutil, "which", return_value=None):
                with patch.object(beads_startup.subprocess, "run") as run:
                    with redirect_stdout(output):
                        self.assertEqual(beads_startup.run_startup(Path(directory)), 0)
            run.assert_not_called()
            self.assertIn("not installed", output.getvalue())
            self.assertNotIn("bd init --prefix", output.getvalue())

    def test_existing_workspace_metadata_with_probe_failure_is_not_uninitialized(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".beads").mkdir()
            (root / ".beads" / "config.yaml").write_text("issue-prefix: sample\\n")
            output = io.StringIO()
            with patch.object(beads_startup.subprocess, "run",
                              return_value=Result(returncode=1, stderr="Dolt unavailable")):
                with redirect_stdout(output):
                    self.assertEqual(beads_startup.run_startup(root), 0)
            self.assertIn("detection/runtime error", output.getvalue())
            self.assertNotIn("bd init --prefix", output.getvalue())

    def test_redirected_shared_workspace_is_detected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shared = root / "shared-beads"
            shared.mkdir()
            (shared / "config.yaml").write_text("issue-prefix: sample\\n")
            local = root / ".beads"
            local.mkdir()
            (local / "redirect").write_text(str(shared))
            self.assertTrue(beads_startup.has_workspace_metadata(root))

    def test_beads_dir_override_is_detected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            external = root / "external"
            external.mkdir()
            (external / "dolt").mkdir()
            with patch.dict("os.environ", {"BEADS_DIR": str(external)}):
                self.assertTrue(beads_startup.has_workspace_metadata(root))

    def test_invalid_probe_json_does_not_recommend_init(self):
        with tempfile.TemporaryDirectory() as directory:
            output = io.StringIO()
            with patch.object(beads_startup.subprocess, "run",
                              return_value=Result(stdout="not json")):
                with redirect_stdout(output):
                    self.assertEqual(beads_startup.run_startup(Path(directory)), 0)
            self.assertIn("state is unknown", output.getvalue())
            self.assertNotIn("bd init --prefix", output.getvalue())

    def test_generic_cli_failure_is_not_misclassified_as_uninitialized(self):
        with tempfile.TemporaryDirectory() as directory:
            output = io.StringIO()
            with patch.object(beads_startup.subprocess, "run",
                              return_value=Result(returncode=1, stderr="database lock timeout")):
                with redirect_stdout(output):
                    self.assertEqual(beads_startup.run_startup(Path(directory)), 0)
            self.assertIn("state is unknown", output.getvalue())
            self.assertNotIn("bd init --prefix", output.getvalue())

    def test_misconfigured_beads_dir_is_not_misclassified_as_uninitialized(self):
        with tempfile.TemporaryDirectory() as directory:
            output = io.StringIO()
            with patch.dict("os.environ", {"BEADS_DIR": str(Path(directory) / "missing")}):
                with patch.object(beads_startup.subprocess, "run",
                                  return_value=Result(returncode=1, stderr="no beads database found")):
                    with redirect_stdout(output):
                        self.assertEqual(beads_startup.run_startup(Path(directory)), 0)
            self.assertIn("BEADS_DIR is set", output.getvalue())
            self.assertNotIn("bd init --prefix", output.getvalue())


if __name__ == "__main__":
    unittest.main()
