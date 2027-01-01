"""Unit tests for scripts/post_merge_beads.py."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import post_merge_beads  # noqa: E402


class TestPostMergeBeads(unittest.TestCase):
    def test_detects_prefix_from_beads_config(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / ".beads").mkdir()
            (root / ".beads" / "config.yaml").write_text(
                'issue-prefix: "my-app"\n', encoding="utf-8"
            )
            self.assertEqual(post_merge_beads.detect_bead_prefixes(root), ["my-app"])

    def test_extracts_bead_ids_and_pr_numbers(self) -> None:
        messages = [
            "Merge pull request #42 from user/codex/auth\n\nCloses my-app-a1b",
            "fix: follow-up for my-app-a1b and my-app-c2d.1",
        ]
        self.assertEqual(
            post_merge_beads.extract_bead_ids(messages, ["my-app"]),
            ["my-app-a1b", "my-app-c2d.1"],
        )
        self.assertEqual(post_merge_beads.extract_pr_numbers(messages), ["42"])

    def test_renders_checklist_without_mutating_state(self) -> None:
        follow_ups = post_merge_beads.plan_bead_follow_ups(
            ["my-app-1", "my-app-2", "my-app-3"],
            {"my-app-1": "in_progress", "my-app-2": "closed"},
        )
        rendered = post_merge_beads.render_checklist(follow_ups, ["42"])
        self.assertIn("my-app-1 [in_progress]: verify the change merged", rendered)
        self.assertIn("my-app-2 [closed]: confirm the close reason", rendered)
        self.assertIn("my-app-3 [unknown]: not found in local Beads", rendered)
        self.assertIn("Merged PRs: #42", rendered)


if __name__ == "__main__":
    unittest.main()
