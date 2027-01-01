"""Ensure native adapters surface shared Beads and Impeccable startup guidance."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class TestStartupIntegrations(unittest.TestCase):
    def test_claude_session_start_checks_impeccable_directory(self):
        config = json.loads((ROOT / ".claude/settings.json").read_text())
        commands = [hook["command"] for hook in config["hooks"]["SessionStart"][0]["hooks"]]
        self.assertTrue(any('[ -d .impeccable ]' in command for command in commands))
        self.assertTrue(any('npx -y impeccable@latest check' in command for command in commands))
        self.assertTrue(any('install --scope=project --providers=pi,opencode,codex,claude -y' in command for command in commands))

    def test_codex_session_start_checks_impeccable_directory(self):
        config = json.loads((ROOT / ".codex/hooks.json").read_text())
        commands = [hook["command"] for hook in config["hooks"]["SessionStart"][0]["hooks"]]
        self.assertTrue(any('[ -d .impeccable ]' in command for command in commands))
        self.assertTrue(any('npx -y impeccable@latest check' in command for command in commands))

    def test_opencode_uses_directory_detection_and_cli_check(self):
        source = (ROOT / ".opencode/plugins/agent-guard.ts").read_text()
        self.assertIn('existsSync(resolve(root, ".impeccable"))', source)
        self.assertIn('["-y", "impeccable@latest", "check"]', source)
        self.assertIn('install --scope=project --providers=pi,opencode,codex,claude -y', source)

    def test_pi_uses_directory_detection_and_cli_check(self):
        source = (ROOT / ".pi/extensions/agent-guard.ts").read_text()
        self.assertIn('existsSync(resolve(repositoryRoot, ".impeccable"))', source)
        self.assertIn('["-y", "impeccable@latest", "check"]', source)
        self.assertIn('install --scope=project --providers=pi,opencode,codex,claude -y', source)

    def test_shared_instructions_cover_approval_and_no_custom_skill(self):
        agents = (ROOT / "AGENTS.md").read_text()
        claude = (ROOT / "CLAUDE.md").read_text()
        self.assertIn("Impeccable design tooling (all agents)", agents)
        self.assertIn("explicit user approval", agents)
        self.assertIn("explicit user approval", claude)
        self.assertNotIn(".agents/skills/impeccable", agents + claude)

    def test_bootstrap_does_not_require_impeccable_assets(self):
        bootstrap = (ROOT / "scripts/bootstrap.py").read_text()
        self.assertNotIn("impeccable_tooling.py", bootstrap)
        self.assertNotIn(".agents/skills/impeccable/SKILL.md", bootstrap)


if __name__ == "__main__":
    unittest.main()
