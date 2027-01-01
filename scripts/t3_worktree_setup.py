#!/usr/bin/env python3
"""Safely install locked npm dependencies in a newly-created worktree.

T3 Code runs this script from t3.json on worktree creation. Projects without a
committed package-lock.json are intentionally left untouched.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path
from typing import Callable

from guard_node_modules import validate_target

SKIP_DIRS = {".git", ".venv", "node_modules", ".worktrees", ".t3"}


def find_locked_npm_projects(root: Path) -> list[Path]:
    projects: list[Path] = []
    for lockfile in root.rglob("package-lock.json"):
        relative = lockfile.relative_to(root)
        if any(part in SKIP_DIRS for part in relative.parts):
            continue
        if lockfile.is_symlink() or not (lockfile.parent / "package.json").is_file():
            continue
        projects.append(lockfile.parent)
    return sorted(set(projects))


def setup_worktree(
    root: Path,
    runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
) -> int:
    root = root.resolve(strict=True)
    if not (root / ".git").is_file():
        print("T3 Code worktree setup: current checkout is not a linked worktree; skipping.")
        return 0
    projects = find_locked_npm_projects(root)
    if not projects:
        print("T3 Code worktree setup: no package-lock.json found; no dependency install needed.")
        return 0

    for project in projects:
        target = project / "node_modules"
        error = validate_target(target, project)
        if error:
            print(error, file=sys.stderr)
            return 2
        print(f"Installing locked npm dependencies in {project.relative_to(root) or '.'}")
        try:
            result = runner(
                ["npm", "ci"],
                cwd=project,
                check=False,
                text=True,
            )
        except FileNotFoundError:
            print("npm is required to install this project's locked dependencies.", file=sys.stderr)
            return 127
        if result.returncode:
            print(f"npm ci failed in {project}: exit {result.returncode}", file=sys.stderr)
            return result.returncode
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    return setup_worktree(args.root)


if __name__ == "__main__":
    raise SystemExit(main())
