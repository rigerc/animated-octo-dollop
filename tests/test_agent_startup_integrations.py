"""Ensure native adapters surface the shared Beads/Impeccable startup guidance."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class TestStartupIntegrations(unittest.TestCase):
    def test_claude_session_start_runs_both_read_only_checks(self):
        config = json.loads((ROOT / ".claude/settings.json").read_text())
        commands = [hook["command"] for hook in config["hooks"]["SessionStart"][0]["hooks"]]
        self.assertTrue(any("beads_startup.py" in command for command in commands))
        self.assertTrue(any("impeccable_tooling.py" in command and "--status" in command for command in commands))

    def test_codex_session_start_runs_both_read_only_checks(self):
        config = json.loads((ROOT / ".codex/hooks.json").read_text())
        commands = [hook["command"] for hook in config["hooks"]["SessionStart"][0]["hooks"]]
        self.assertTrue(any("beads_startup.py" in command for command in commands))
        self.assertTrue(any("impeccable_tooling.py" in command and "--status" in command for command in commands))

    def test_opencode_injects_both_statuses_into_session_context(self):
        source = (ROOT / ".opencode/plugins/agent-guard.ts").read_text()
        self.assertIn("scripts/beads_startup.py", source)
        self.assertIn("scripts/impeccable_tooling.py", source)
        self.assertIn("startupContext", source)
        self.assertIn('ctx.session.hook(kind', source)

    def test_pi_injects_both_statuses_into_agent_prompt(self):
        source = (ROOT / ".pi/extensions/agent-guard.ts").read_text()
        self.assertIn("scripts/beads_startup.py", source)
        self.assertIn("scripts/impeccable_tooling.py", source)
        self.assertIn("appendSystemPrompt", source)
        self.assertIn("const beadsContext", source)

    def test_shared_instructions_cover_all_agents_and_approval(self):
        agents = (ROOT / "AGENTS.md").read_text()
        claude = (ROOT / "CLAUDE.md").read_text()
        self.assertIn("Beads startup and initialization (all agents)", agents)
        self.assertIn("Impeccable design tooling (all agents)", agents)
        self.assertIn("explicit user approval", agents)
        self.assertIn("explicit user approval", claude)

    def test_bootstrap_requires_new_tooling_and_skill_assets(self):
        bootstrap = (ROOT / "scripts/bootstrap.py").read_text()
        self.assertIn('"scripts/impeccable_tooling.py"', bootstrap)
        self.assertIn('".agents/skills/impeccable/SKILL.md"', bootstrap)


if __name__ == "__main__":
    unittest.main()
