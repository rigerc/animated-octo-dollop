"""Regression tests for the shared multi-agent security policy."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "scripts" / "agent_guard.py"
CODEX_ADAPTER = ROOT / "scripts" / "codex_pre_tool_use.py"


def run_engine(tool: str, tool_input: dict, cwd: Path | None = None) -> dict:
    result = subprocess.run(
        [sys.executable, str(ENGINE)],
        input=json.dumps({"tool_name": tool, "tool_input": tool_input, "cwd": str(cwd or ROOT)}),
        text=True,
        capture_output=True,
        cwd=cwd or ROOT,
        check=True,
    )
    return json.loads(result.stdout)


class TestSharedAgentGuard(unittest.TestCase):
    def test_secret_files_blocked_for_file_and_shell_tools(self):
        for tool in ("Read", "read", "Write", "write", "Edit", "edit"):
            self.assertFalse(run_engine(tool, {"file_path": ".env"})["allowed"])
        self.assertFalse(run_engine("bash", {"command": "cat .env"})["allowed"])
        self.assertTrue(run_engine("read", {"file_path": ".env.example"})["allowed"])

    def test_beads_and_dolt_mutations_blocked_but_reads_allowed(self):
        self.assertFalse(run_engine("write", {"filePath": ".beads/issues.json"})["allowed"])
        self.assertFalse(run_engine("edit", {"path": ".dolt/config.yaml"})["allowed"])
        self.assertTrue(run_engine("read", {"filePath": ".beads/issues.json"})["allowed"])
        self.assertFalse(run_engine("bash", {"command": "echo bad > .beads/issues.json"})["allowed"])

    def test_apply_patch_paths_are_checked(self):
        patch = "*** Begin Patch\\n*** Update File: .beads/issues.json\\n@@\\n-old\\n+new\\n*** End Patch"
        self.assertFalse(run_engine("apply_patch", {"command": patch})["allowed"])

    def test_main_push_allowed_but_bare_push_and_live_service_operations_blocked(self):
        for command in ("docker compose down", "make dev", "make api"):
            self.assertFalse(run_engine("bash", {"command": command})["allowed"])
        for command in (
            "git push origin main",
            "git push origin HEAD:refs/heads/main",
            "git push origin feature/example",
            "git push origin feature/main-fix",
        ):
            self.assertTrue(run_engine("bash", {"command": command})["allowed"])
        self.assertFalse(run_engine("bash", {"command": "git push"})["allowed"])

    def test_catastrophic_deletion_and_database_commands_are_blocked(self):
        for command in (
            "rm -rf /",
            "rm -fr /*",
            "rm -rf ~",
            'rm -rf "$HOME"',
            "rm -rf *",
            "cd build && rm -rf .",
            "sudo rm -rf / --no-preserve-root",
            'psql -c "drop database production"',
            "DROP TABLE users",
        ):
            result = run_engine("bash", {"command": command})
            self.assertFalse(result["allowed"], command)
            self.assertIn("blocked", result["reason"].lower())

    def test_narrow_cleanup_commands_remain_allowed(self):
        for command in (
            "rm -rf build/",
            "rm -rf /tmp/scratch/out",
            "rm -rf ./dist node_modules",
            "rm notes.txt",
            "git status --short",
        ):
            self.assertTrue(run_engine("bash", {"command": command})["allowed"], command)

    def test_environment_credential_disclosure_is_blocked_without_echoing_input(self):
        for command in (
            "echo $OPENAI_API_KEY",
            'echo "${AWS_SECRET_ACCESS_KEY}"',
            "printenv AWS_SECRET_ACCESS_KEY",
            "printenv GITHUB_TOKEN",
        ):
            result = run_engine("bash", {"command": command})
            self.assertFalse(result["allowed"], command)
            self.assertIn("credential", result["reason"].lower())
            self.assertNotIn(command, result["reason"])

    def test_non_secret_environment_output_remains_allowed(self):
        for command in ("printenv PATH", 'echo "password reset flow complete"', 'echo "$HOME"'):
            self.assertTrue(run_engine("bash", {"command": command})["allowed"], command)

    def test_linked_worktree_blocks_nested_creation_and_branch_switching(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".git").write_text("gitdir: /tmp/worktree\\n", encoding="utf-8")
            for command in (
                "git worktree add ../nested feature/nested",
                "git switch feature/other",
                "git switch -c feature/other",
                "git checkout feature/other",
                "git checkout -b feature/other",
            ):
                self.assertFalse(run_engine("bash", {"command": command}, root)["allowed"])
            self.assertTrue(run_engine("bash", {"command": "git status --short"}, root)["allowed"])

    def test_codex_adapter_returns_native_deny_decision(self):
        event = {
            "hook_event_name": "PreToolUse",
            "tool_name": "Bash",
            "tool_input": {"command": "docker compose down"},
            "cwd": str(ROOT),
        }
        result = subprocess.run(
            [sys.executable, str(CODEX_ADAPTER)],
            input=json.dumps(event),
            text=True,
            capture_output=True,
            cwd=ROOT,
            check=True,
        )
        decision = json.loads(result.stdout)
        self.assertEqual(decision["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_native_adapters_are_present_and_use_shared_engine(self):
        opencode = (ROOT / ".opencode" / "plugins" / "agent-guard.ts").read_text(encoding="utf-8")
        pi = (ROOT / ".pi" / "extensions" / "agent-guard.ts").read_text(encoding="utf-8")
        codex_hooks = json.loads((ROOT / ".codex" / "hooks.json").read_text(encoding="utf-8"))
        self.assertIn("scripts/agent_guard.py", opencode)
        self.assertIn("scripts/agent_guard.py", pi)
        self.assertIn("PreToolUse", codex_hooks["hooks"])
        self.assertIn("codex_pre_tool_use.py", json.dumps(codex_hooks))


if __name__ == "__main__":
    unittest.main()
