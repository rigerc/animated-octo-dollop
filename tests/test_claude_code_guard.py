"""Unit tests for Claude Code PreToolUse guardrails."""
from __future__ import annotations
import json
import subprocess
import sys
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "claude_code_guard.py"

def run_hook(tool: str, tool_input: dict) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(SCRIPT)], input=json.dumps({"tool_name": tool, "tool_input": tool_input}), text=True, capture_output=True)

class TestClaudeCodeGuard(unittest.TestCase):
    def test_blocks_secret_reads_and_writes(self):
        for tool in ("Read", "Write", "Edit"):
            result = run_hook(tool, {"file_path": ".env"})
            self.assertEqual(result.returncode, 2)
        self.assertEqual(run_hook("Read", {"file_path": ".env.example"}).returncode, 0)

    def test_blocks_beads_manual_edits_but_allows_reads(self):
        self.assertEqual(run_hook("Edit", {"file_path": ".beads/issues.json"}).returncode, 2)
        self.assertEqual(run_hook("Read", {"file_path": ".beads/issues.json"}).returncode, 0)

    def test_blocks_main_push_and_live_lifecycle(self):
        for command in ("git push origin main", "docker compose down", "make dev"):
            self.assertEqual(run_hook("Bash", {"command": command}).returncode, 2)

    def test_allows_feature_push(self):
        self.assertEqual(run_hook("Bash", {"command": "git push origin feature/example"}).returncode, 0)

if __name__ == "__main__":
    unittest.main()
