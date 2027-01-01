#!/usr/bin/env python3
"""Load Beads context when initialized; otherwise print an explicit init prompt.

This startup check is intentionally non-mutating: it never runs `bd init`.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path


def project_prefix(root: Path) -> str:
    return re.sub(r"[^a-z0-9]+", "-", root.name.lower()).strip("-") or "project"


def run_startup(root: Path, *, codex_session_hook: bool = False) -> int:
    try:
        probe = subprocess.run(
            ["bd", "list", "--all", "--json"],
            cwd=root, capture_output=True, text=True, check=False,
        )
    except FileNotFoundError:
        print("Beads CLI (bd) is not installed; install it to use Beads task context.")
        return 0

    if probe.returncode != 0:
        print(
            "Beads is not initialized for this repository. "
            f"If this project uses Beads, initialize it from the primary checkout with: "
            f"bd init --prefix {project_prefix(root)}"
        )
        return 0

    if codex_session_hook:
        lifecycle = subprocess.run(
            ["bd", "codex-hook", "SessionStart"],
            cwd=root, capture_output=True, text=True, check=False,
        )
        lifecycle_output = lifecycle.stdout.strip()
        if lifecycle.returncode != 0:
            detail = lifecycle.stderr.strip() or lifecycle_output
            print("Beads Codex SessionStart hook failed. " + detail)
        elif lifecycle_output:
            print(lifecycle_output)

    try:
        prime = subprocess.run(
            ["bd", "prime"], cwd=root, capture_output=True, text=True, check=False,
        )
    except FileNotFoundError:
        print("Beads CLI (bd) is not installed; install it to use Beads task context.")
        return 0
    if prime.returncode != 0:
        detail = prime.stderr.strip() or prime.stdout.strip()
        print("Beads workspace was detected, but bd prime failed. " + detail)
        return 0
    output = prime.stdout.strip()
    if output:
        print(output)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--codex-session-hook", action="store_true",
                        help="Also run the Beads Codex SessionStart lifecycle hook.")
    args = parser.parse_args()
    return run_startup(args.root.resolve(), codex_session_hook=args.codex_session_hook)


if __name__ == "__main__":
    raise SystemExit(main())
