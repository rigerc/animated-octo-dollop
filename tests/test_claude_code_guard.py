"""Unit tests for Claude Code PreToolUse guardrails."""
from __future__ import annotations
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "claude_code_guard.py"

def run_hook(tool: str, tool_input: dict, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT)],
        input=json.dumps({"tool_name": tool, "tool_input": tool_input}),
        text=True,
        capture_output=True,
        cwd=cwd,
    )

class TestClaudeCodeGuard(unittest.TestCase):
    def test_blocks_secret_reads_and_writes(self):
        for tool in ("Read", "Write", "Edit"):
            self.assertEqual(run_hook(tool, {"file_path": ".env"}).returncode, 2)
        self.assertEqual(run_hook("Read", {"file_path": ".env.example"}).returncode, 0)

    def test_blocks_beads_manual_edits_but_allows_reads(self):
        self.assertEqual(run_hook("Edit", {"file_path": ".beads/issues.json"}).returncode, 2)
        self.assertEqual(run_hook("Read", {"file_path": ".beads/issues.json"}).returncode, 0)

    def test_allows_main_push_and_blocks_live_lifecycle(self):
        self.assertEqual(run_hook("Bash", {"command": "git push origin main"}).returncode, 0)
        for command in ("docker compose down", "make dev"):
            self.assertEqual(run_hook("Bash", {"command": command}).returncode, 2)

    def test_blocks_nested_worktree_creation_from_linked_checkout(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".git").write_text("gitdir: /tmp/t3-managed-worktree\n", encoding="utf-8")
            result = run_hook("Bash", {"command": "git worktree add ../nested feature/nested"}, cwd=root)
            self.assertEqual(result.returncode, 2)
            self.assertIn("nested worktree", result.stderr)

    def test_invalid_hook_input_fails_closed(self):
        result = subprocess.run([sys.executable, str(SCRIPT)], input="{", text=True, capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn("failed closed", result.stderr)

    def test_allows_feature_push(self):
        self.assertEqual(run_hook("Bash", {"command": "git push origin feature/example"}).returncode, 0)

if __name__ == "__main__":
    unittest.main()
