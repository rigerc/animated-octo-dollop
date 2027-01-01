#!/usr/bin/env python3
"""Load Beads context when initialized; otherwise print an explicit init prompt.

This startup check is intentionally non-mutating: it never runs `bd init`.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
from pathlib import Path


def project_prefix(root: Path) -> str:
    return re.sub(r"[^a-z0-9]+", "-", root.name.lower()).strip("-") or "project"


def has_workspace_metadata(root: Path) -> bool:
    """Detect configured Beads data, including BEADS_DIR and worktree redirects."""
    candidates: list[Path] = []
    configured = os.environ.get("BEADS_DIR")
    if configured:
        path = Path(configured).expanduser()
        candidates.append((root / path).resolve() if not path.is_absolute() else path.resolve())
    candidates.append(root / ".beads")
    seen: set[Path] = set()
    redirect_seen = False
    for candidate in candidates:
        current = candidate.resolve()
        for _ in range(5):
            if current in seen:
                break
            seen.add(current)
            if any((current / marker).exists() for marker in ("config.yaml", "metadata.json", "beads.db")) or (current / "dolt").is_dir():
                return True
            redirect = current / "redirect"
            if not redirect.is_file():
                break
            redirect_seen = True
            try:
                target = Path(redirect.read_text(encoding="utf-8").strip()).expanduser()
            except OSError:
                break
            if not str(target):
                break
            current = (current / target).resolve() if not target.is_absolute() else target.resolve()
    return redirect_seen


def is_uninitialized_error(message: str) -> bool:
    """Only classify Beads' explicit missing-database errors as uninitialized."""
    normalized = message.lower()
    return any(marker in normalized for marker in (
        "no beads database found",
        "no beads workspace found",
        "beads workspace is not initialized",
        "beads is not initialized",
    ))


def run_startup(root: Path, *, codex_hook: str | None = None) -> int:
    bd = shutil.which("bd")
    if not bd:
        print("Beads CLI (bd) is not installed or is not on PATH. Tell the user the CLI must be installed before workspace initialization; do not suggest bd init yet.")
        return 0
    try:
        probe = subprocess.run(
            [bd, "list", "--all", "--json"],
            cwd=root, capture_output=True, text=True, check=False,
        )
    except OSError as exc:
        print(f"Beads CLI could not be executed ({exc}). Workspace state is unknown; do NOT run bd init.")
        return 0

    if probe.returncode != 0:
        if has_workspace_metadata(root):
            detail = probe.stderr.strip() or probe.stdout.strip() or "unknown bd error"
            print("Beads metadata exists but the CLI probe failed. This is a detection/runtime error, not an uninitialized workspace. Do NOT run bd init. Diagnose the existing workspace first. " + detail)
        elif os.environ.get("BEADS_DIR"):
            print("BEADS_DIR is set but no initialized workspace metadata was found there. Treat this as a workspace-path/configuration problem; inspect BEADS_DIR before considering bd init. Do NOT initialize automatically.")
        elif is_uninitialized_error(probe.stderr + "\\n" + probe.stdout) and codex_hook in (None, "SessionStart"):
            print(
                "Beads is not initialized. For every supported agent, you MUST proactively tell the user and recommend "
                f"bd init --prefix {project_prefix(root)} from the primary checkout. "
                "Offer to run this command for the user. You MAY execute it only "
                "after explicit user approval; never initialize automatically. "
                "After successful initialization, run bd prime."
            )
        else:
            detail = probe.stderr.strip() or probe.stdout.strip() or "unknown bd error"
            print("Beads workspace state is unknown because the CLI probe failed without a recognized missing-database error. Diagnose the CLI/runtime issue first; do NOT run bd init. " + detail)
        return 0

    try:
        payload = json.loads(probe.stdout)
    except json.JSONDecodeError:
        print("Beads probe returned invalid JSON; workspace state is unknown. Do NOT run bd init.")
        return 0
    if not isinstance(payload, (list, dict)):
        print("Beads probe returned an unexpected JSON shape; do NOT run bd init.")
        return 0

    if codex_hook:
        lifecycle = subprocess.run(
            [bd, "codex-hook", codex_hook],
            cwd=root, capture_output=True, text=True, check=False,
        )
        lifecycle_output = lifecycle.stdout.strip()
        if lifecycle.returncode != 0:
            detail = lifecycle.stderr.strip() or lifecycle_output
            print(f"Beads Codex {codex_hook} hook failed. " + detail)
        elif lifecycle_output:
            print(lifecycle_output)
        if codex_hook != "SessionStart":
            return 0

    try:
        prime = subprocess.run(
            [bd, "prime"], cwd=root, capture_output=True, text=True, check=False,
        )
    except OSError as exc:
        print(f"Beads was detected, but bd prime could not execute ({exc}).")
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
    parser.add_argument("--codex-hook",
                        choices=("SessionStart", "UserPromptSubmit", "PreCompact", "PostCompact"),
                        help="Run a Beads Codex lifecycle hook only when a workspace exists.")
    args = parser.parse_args()
    return run_startup(args.root.resolve(), codex_hook=args.codex_hook)


if __name__ == "__main__":
    raise SystemExit(main())
