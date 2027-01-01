#!/usr/bin/env python3
"""Project-scoped Impeccable tooling helper.

Status checks are local and read-only. Install/update/detect only run when the
corresponding explicit action is requested by the user or an approved agent.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
from pathlib import Path

SKILL_MARKERS = (
    ".claude/skills/impeccable/SKILL.md",
    ".agents/skills/impeccable/SKILL.md",
    ".opencode/skills/impeccable/SKILL.md",
    ".pi/skills/impeccable/SKILL.md",
    ".gemini/skills/impeccable/SKILL.md",
    ".cursor/skills/impeccable/SKILL.md",
    ".github/skills/impeccable/SKILL.md",
)


def installed(root: Path) -> list[str]:
    found = [rel for rel in SKILL_MARKERS if (root / rel).is_file()]
    # The official installer supports user-scope installs as well as project scope.
    user_markers = (
        Path.home() / ".claude/skills/impeccable/SKILL.md",
        Path.home() / ".agents/skills/impeccable/SKILL.md",
        Path.home() / ".pi/agent/skills/impeccable/SKILL.md",
    )
    found.extend(str(path) + " (user scope)" for path in user_markers if path.is_file())
    return found


def node_version(node: str) -> tuple[int, int, int] | None:
    result = subprocess.run([node, "--version"], capture_output=True, text=True, check=False)
    if result.returncode:
        return None
    match = re.search(r"(\d+)\.(\d+)\.(\d+)", result.stdout)
    return tuple(map(int, match.groups())) if match else None


def status(root: Path) -> int:
    markers = installed(root)
    if markers:
        print("Impeccable is installed for this project (" + ", ".join(markers) + ").")
        if not (root / "PRODUCT.md").is_file():
            print("Agent instruction: offer to run /impeccable init (Codex: $impeccable init) with the user to create PRODUCT.md.")
        elif not (root / "DESIGN.md").is_file():
            print("Agent instruction: if this project has an existing visual system, offer /impeccable document to capture it in DESIGN.md.")
        print("For UI work, use Impeccable commands and review output; automatic checks are opt-in via /impeccable hooks on.")
        return 0
    print(
        "Impeccable is not installed in this project. For frontend/UI work, tell the user "
        "what it provides (design commands, project context, and deterministic UI anti-pattern checks), "
        "recommend npx impeccable install, and offer to run it after explicit approval. "
        "Do not install automatically. The installer supports project or user scope and selects "
        "the provider build for the chosen coding agent."
    )
    node = shutil.which("node")
    npx = shutil.which("npx")
    if not node or not npx:
        print("Node.js and npm/npx are required; Impeccable requires Node.js 18.19 or later.")
    else:
        version = node_version(node)
        if version is None or version < (18, 19, 0):
            print("The installed Node.js version does not meet Impeccable's minimum (18.19.0).")
    return 0


def run_cli(root: Path, command: list[str]) -> int:
    npx = shutil.which("npx")
    node = shutil.which("node")
    if not npx or not node:
        print("Impeccable requires Node.js 18.19+ and npm/npx. Install or upgrade Node.js first.")
        return 1
    version = node_version(node)
    if version is None or version < (18, 19, 0):
        print("Impeccable requires Node.js 18.19.0 or later.")
        return 1
    result = subprocess.run([npx, "--yes", "impeccable@latest", *command], cwd=root, check=False)
    return result.returncode


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--status", action="store_true", help="Read local installation status (no network or changes).")
    action.add_argument("--install", action="store_true", help="Run the interactive project/user installer.")
    action.add_argument("--update", action="store_true", help="Update the selected Impeccable installation.")
    action.add_argument("--check", action="store_true", help="Check whether an Impeccable update is available.")
    action.add_argument("--detect", metavar="TARGET", help="Run the deterministic detector against a path or URL.")
    args = parser.parse_args()
    root = args.root.resolve()
    if args.status:
        return status(root)
    if args.install:
        return run_cli(root, ["install"])
    if args.update:
        return run_cli(root, ["update"])
    if args.check:
        return run_cli(root, ["check"])
    if args.detect:
        return run_cli(root, ["detect", args.detect])
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
