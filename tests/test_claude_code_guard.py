"""Unit tests for Claude Code PreToolUse guardrails."""
from __future__ import annotations
import json
import subprocess
import sys
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "claude_code_guard.py"

def run_hook(tool: str, tool_input: dict) -> tuple[int, dict | None]:
    result = subprocess.run([sys.executable, str(SCRIPT)], input=json.dumps({"tool_name":tool,"tool_input":tool_input}), text=True, capture_output=True)
    try: payload = json.loads(result.stdout) if result.stdout.strip() else None
    except json.JSONDecodeError: payload = None
    return result.returncode, payload

class TestClaudeCodeGuard(unittest.TestCase):
    def test_blocks_secret_reads_and_writes(self):
        for tool in ("Read", "Write", "Edit"):
            _, payload = run_hook(tool, {"file_path":".env"})
            self.assertEqual(payload["reason"] != "", True)
        _, payload = run_hook("Read", {"file_path":".env.example"})
        self.assertIsNone(payload)

    def test_blocks_beads_manual_edits_but_allows_reads(self):
        _, payload = run_hook("Edit", {"file_path":".beads/issues.json"})
        self.assertEqual(payload["decision"], "block")
        _, payload = run_hook("Read", {"file_path":".beads/issues.json"})
        self.assertIsNone(payload)

    def test_blocks_main_push_and_live_lifecycle(self):
        for command in ("git push origin main", "docker compose down", "make dev"):
            _, payload = run_hook("Bash", {"command":command})
            self.assertEqual(payload["decision"], "block")

    def test_allows_feature_push(self):
        _, payload = run_hook("Bash", {"command":"git push origin feature/example"})
        self.assertIsNone(payload)

if __name__ == "__main__":
    unittest.main()
