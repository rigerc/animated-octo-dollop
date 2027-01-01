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
    def test_initialized_workspace_runs_prime(self):
        with tempfile.TemporaryDirectory(prefix="sample-app-") as directory:
            calls = []
            def run(args, **kwargs):
                calls.append(args)
                return Result(stdout="Beads tasks")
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
                return Result(returncode=1, stderr="no workspace")
            output = io.StringIO()
            with patch.object(beads_startup.subprocess, "run", side_effect=run):
                with redirect_stdout(output):
                    self.assertEqual(beads_startup.run_startup(Path(directory)), 0)
            self.assertEqual(len(calls), 1)
            self.assertIn("bd init --prefix sample-app", output.getvalue())

    def test_missing_cli_is_non_fatal(self):
        with tempfile.TemporaryDirectory() as directory:
            output = io.StringIO()
            with patch.object(beads_startup.subprocess, "run", side_effect=FileNotFoundError):
                with redirect_stdout(output):
                    self.assertEqual(beads_startup.run_startup(Path(directory)), 0)
            self.assertIn("not installed", output.getvalue())


if __name__ == "__main__":
    unittest.main()
