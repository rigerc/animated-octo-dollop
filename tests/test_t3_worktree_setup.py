"""Tests for T3 Code worktree setup behavior."""
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import t3_worktree_setup  # noqa: E402


def mark_linked_worktree(root: Path) -> None:
    (root / ".git").write_text("gitdir: /tmp/example-worktree\n", encoding="utf-8")


class TestT3WorktreeSetup(unittest.TestCase):
    def test_skips_main_checkout_even_when_lockfile_exists(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".git").mkdir()
            (root / "web").mkdir()
            (root / "web" / "package.json").write_text("{}", encoding="utf-8")
            (root / "web" / "package-lock.json").write_text("{}", encoding="utf-8")
            runner = Mock()
            self.assertEqual(t3_worktree_setup.setup_worktree(root, runner), 0)
            runner.assert_not_called()

    def test_skips_projects_without_committed_npm_lockfiles(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mark_linked_worktree(root)
            (root / "web").mkdir()
            (root / "web" / "package.json").write_text("{}", encoding="utf-8")
            runner = Mock()
            self.assertEqual(t3_worktree_setup.setup_worktree(root, runner), 0)
            runner.assert_not_called()

    def test_runs_npm_ci_only_for_locked_projects(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mark_linked_worktree(root)
            web = root / "web"
            web.mkdir()
            (web / "package.json").write_text("{}", encoding="utf-8")
            (web / "package-lock.json").write_text("{}", encoding="utf-8")
            runner = Mock(return_value=subprocess.CompletedProcess(args=["npm", "ci"], returncode=0))
            self.assertEqual(t3_worktree_setup.setup_worktree(root, runner), 0)
            runner.assert_called_once_with(["npm", "ci"], cwd=web, check=False, text=True)

    def test_refuses_symlinked_node_modules(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "worktree"
            root.mkdir()
            mark_linked_worktree(root)
            web = root / "web"
            other = base / "shared-node-modules"
            web.mkdir()
            other.mkdir()
            (web / "package.json").write_text("{}", encoding="utf-8")
            (web / "package-lock.json").write_text("{}", encoding="utf-8")
            (web / "node_modules").symlink_to(other, target_is_directory=True)
            runner = Mock()
            self.assertEqual(t3_worktree_setup.setup_worktree(root, runner), 2)
            runner.assert_not_called()


if __name__ == "__main__":
    unittest.main()
