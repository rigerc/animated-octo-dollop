#!/usr/bin/env python3
"""Remind about the post-merge Beads update after merged work lands.

This script never mutates Beads state on its own. It extracts Bead IDs and
merged pull-request numbers from a git revision range and prints the checklist
a human or agent must follow to verify and close completed work cleanly.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

PR_NUMBER_PATTERN = re.compile(r"\bMerge pull request #(\d+)\b")
ISSUE_PREFIX_LINE_RE = re.compile(
    r"^\s*issue-prefix\s*:\s*[\"']?([a-z0-9][a-z0-9-]*)[\"']?\s*$",
    re.MULTILINE,
)

CLOSED_ACTION = "confirm the close reason documents the merged change"
OPEN_ACTION = (
    "verify the change merged, then close with an explicit close reason or update status"
)
NOT_FOUND_ACTION = "not found in local Beads; run `bd dolt pull` and check manually"
UNREADABLE_ACTION = "could not read local Beads; verify the status manually"


@dataclass(frozen=True)
class BeadFollowUp:
    bead_id: str
    status: str
    action: str


def detect_bead_prefixes(workspace: Path, explicit_prefixes: list[str] | None = None) -> list[str]:
    """Determine Bead ID prefixes from CLI flags, .beads/config.yaml, or repo name."""
    prefixes: list[str] = []
    for raw in explicit_prefixes or []:
        for part in raw.split(","):
            cleaned = part.strip().lower()
            if cleaned and cleaned not in prefixes:
                prefixes.append(cleaned)
    if prefixes:
        return prefixes

    config_file = workspace / ".beads" / "config.yaml"
    if config_file.is_file():
        try:
            text = config_file.read_text(encoding="utf-8")
        except OSError:
            text = ""
        match = ISSUE_PREFIX_LINE_RE.search(text)
        if match:
            return [match.group(1).lower()]

    slug = re.sub(r"[^a-z0-9-]+", "-", workspace.name.lower()).strip("-")
    return [slug] if slug else []


def build_bead_id_pattern(prefixes: list[str]) -> re.Pattern[str]:
    if not prefixes:
        return re.compile(r"\b[a-z][a-z0-9-]*-[a-z0-9]{2,}(?:\.[0-9]+)*\b")
    escaped = "|".join(re.escape(p) for p in prefixes)
    return re.compile(rf"\b(?:{escaped})-[a-z0-9]+(?:\.[0-9]+)*\b")


def extract_bead_ids(messages: list[str], prefixes: list[str]) -> list[str]:
    """Return Bead IDs referenced by commit messages, deduplicated in order."""
    pattern = build_bead_id_pattern(prefixes)
    ids: list[str] = []
    for message in messages:
        for bead_id in pattern.findall(message):
            if bead_id not in ids:
                ids.append(bead_id)
    return ids


def extract_pr_numbers(messages: list[str]) -> list[str]:
    """Return merged pull-request numbers, deduplicated in order."""
    numbers: list[str] = []
    for message in messages:
        for number in PR_NUMBER_PATTERN.findall(message):
            if number not in numbers:
                numbers.append(number)
    return numbers


def plan_bead_follow_ups(
    bead_ids: list[str], bead_statuses: dict[str, str] | None
) -> list[BeadFollowUp]:
    """Map each referenced Bead to the required post-merge follow-up."""
    follow_ups: list[BeadFollowUp] = []
    for bead_id in bead_ids:
        if bead_statuses is None:
            follow_ups.append(BeadFollowUp(bead_id, "unknown", UNREADABLE_ACTION))
            continue
        status = bead_statuses.get(bead_id)
        if status == "closed":
            follow_ups.append(BeadFollowUp(bead_id, status, CLOSED_ACTION))
        elif status in {"open", "in_progress", "in_review"}:
            follow_ups.append(BeadFollowUp(bead_id, status, OPEN_ACTION))
        else:
            follow_ups.append(BeadFollowUp(bead_id, status or "unknown", NOT_FOUND_ACTION))
    return follow_ups


def render_checklist(follow_ups: list[BeadFollowUp], pr_numbers: list[str]) -> str:
    """Return the printable post-merge reminder."""
    if not follow_ups and not pr_numbers:
        return "No merged PR or Beads references in this range. Nothing to update."
    lines = ["Post-merge Beads update:"]
    for follow_up in follow_ups:
        lines.append(f"- {follow_up.bead_id} [{follow_up.status}]: {follow_up.action}")
    if pr_numbers:
        joined = ", ".join(f"#{number}" for number in pr_numbers)
        lines.append(
            f"Merged PRs: {joined}. Check their descriptions for Beads referenced "
            "outside commit messages."
        )
    lines.append("Refresh dependencies and unblocked work: bd show <id> and bd ready.")
    lines.append("Sync Beads when authorized: bd dolt pull && bd dolt push.")
    lines.append(
        "Never close or update unverified or third-party work "
        "without an explicit human decision."
    )
    return "\n".join(lines)


def _git_log_messages(workspace: Path, revision_range: str) -> list[str]:
    result = subprocess.run(
        ["git", "-C", str(workspace), "log", "-z", "--format=%B", revision_range],
        check=True,
        capture_output=True,
        text=True,
    )
    return [message for message in result.stdout.split("\0") if message.strip()]


def _bead_statuses(workspace: Path) -> dict[str, str] | None:
    try:
        result = subprocess.run(
            ["bd", "-C", str(workspace), "list", "--all", "--json"],
            check=True,
            capture_output=True,
            text=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, list):
        return None
    return {
        str(issue["id"]): str(issue["status"])
        for issue in payload
        if isinstance(issue, dict) and "id" in issue and "status" in issue
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=Path.cwd())
    parser.add_argument(
        "--range",
        default="ORIG_HEAD..HEAD",
        help="Commit range to scan (default: ORIG_HEAD..HEAD, the post-merge hook range).",
    )
    parser.add_argument(
        "--prefix",
        action="append",
        default=[],
        help="Bead ID prefix(es) to match (auto-detected from .beads/config.yaml if omitted).",
    )
    args = parser.parse_args()

    workspace = args.workspace.resolve()
    try:
        messages = _git_log_messages(workspace, args.range)
    except subprocess.CalledProcessError:
        print("No merge range available (ORIG_HEAD missing?). Nothing to check.")
        return

    prefixes = detect_bead_prefixes(workspace, args.prefix)
    bead_ids = extract_bead_ids(messages, prefixes)
    pr_numbers = extract_pr_numbers(messages)
    follow_ups = plan_bead_follow_ups(bead_ids, _bead_statuses(workspace))
    print(render_checklist(follow_ups, pr_numbers))


if __name__ == "__main__":
    main()
