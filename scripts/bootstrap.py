#!/usr/bin/env python3
"""Bootstrap a repository with the shared multi-agent agent harness.

Existing files are preserved unless --force is supplied. Startup hooks use
--if-needed and a marker file to make initialization idempotent.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import stat
from pathlib import Path

STARTER_ROOT = Path(__file__).resolve().parents[1]
HARNESS_MARKER = ".agent-harness.json"
HARNESS_VERSION = 1

CORE_PATHS = (
    "AGENTS.md", "CLAUDE.md", ".gitignore", ".pre-commit-config.yaml",
    "Makefile", "t3.json", "opencode.json", ".codex", ".opencode",
    ".claude", ".pi", ".agents/agents", ".agents/skills",
    ".github/pull_request_template.md", "githooks/post-merge",
    "scripts/claude_code_guard.py", "scripts/agent_guard.py",
    "scripts/codex_pre_tool_use.py", "scripts/t3_worktree_setup.py",
    "scripts/post_merge_beads.py", "scripts/guard_node_modules.py",
    "scripts/bootstrap.py",
)

EXECUTABLE_REL_PATHS = frozenset({
    "scripts/claude_code_guard.py", "scripts/agent_guard.py",
    "scripts/codex_pre_tool_use.py", "scripts/t3_worktree_setup.py",
    "scripts/bootstrap.py", "githooks/post-merge",
    "scripts/post_merge_beads.py", "scripts/guard_node_modules.py",
})


def slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")
    if not slug:
        raise ValueError(f"Invalid project name or prefix: {name!r}")
    return slug


def _render_placeholders(text: str, project_name: str, bead_prefix: str) -> str:
    return (
        text.replace("__PROJECT_NAME__", project_name)
        .replace("__PROJECT_SLUG__", slugify(project_name))
        .replace("__BEAD_PREFIX__", bead_prefix)
    )


def _copy_file(src: Path, dst: Path, *, project_name: str, bead_prefix: str,
               force: bool, rel_posix: str, copied: list[str],
               skipped: list[str]) -> None:
    if dst.exists() and not force:
        skipped.append(rel_posix)
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    raw = src.read_bytes()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        shutil.copy2(src, dst)
    else:
        dst.write_text(_render_placeholders(text, project_name, bead_prefix), encoding="utf-8")
    if rel_posix in EXECUTABLE_REL_PATHS or bool(src.stat().st_mode & stat.S_IXUSR):
        dst.chmod(dst.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    copied.append(rel_posix)


def _copy_tree(src_root: Path, dst_root: Path, *, project_name: str,
               bead_prefix: str, force: bool, copied: list[str],
               skipped: list[str], base_rel: Path = Path(".")) -> None:
    for item in sorted(src_root.rglob("*")):
        if not item.is_file() or "__pycache__" in item.parts:
            continue
        rel = base_rel / item.relative_to(src_root)
        _copy_file(item, dst_root / rel, project_name=project_name,
                   bead_prefix=bead_prefix, force=force,
                   rel_posix=rel.as_posix(), copied=copied, skipped=skipped)


def bootstrap_project(*, target: Path, project_name: str,
                      bead_prefix: str | None = None, force: bool = False,
                      if_needed: bool = False,
                      starter_root: Path = STARTER_ROOT) -> tuple[list[str], list[str]]:
    resolved_prefix = slugify(bead_prefix or project_name)
    target_root = target.resolve()
    starter = starter_root.resolve()
    target_root.mkdir(parents=True, exist_ok=True)
    marker = target_root / HARNESS_MARKER
    if if_needed and marker.is_file():
        return [], []

    copied: list[str] = []
    skipped: list[str] = []
    same_dir = target_root == starter
    if not same_dir:
        for rel_str in CORE_PATHS:
            src = starter / rel_str
            if not src.exists():
                continue
            if src.is_dir():
                _copy_tree(src, target_root, project_name=project_name,
                           bead_prefix=resolved_prefix, force=force,
                           copied=copied, skipped=skipped, base_rel=Path(rel_str))
            else:
                _copy_file(src, target_root / rel_str, project_name=project_name,
                           bead_prefix=resolved_prefix, force=force,
                           rel_posix=rel_str, copied=copied, skipped=skipped)
        marker_payload = {
            "harness": "agent-harness-starter",
            "version": HARNESS_VERSION,
            "project_name": project_name,
            "bead_prefix": resolved_prefix,
        }
        marker.write_text(json.dumps(marker_payload, indent=2) + "\n", encoding="utf-8")
        copied.append(HARNESS_MARKER)
    return copied, skipped


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", type=Path, required=True,
                        help="Target project directory.")
    parser.add_argument("--project-name", required=True,
                        help="Human-readable or slug project name.")
    parser.add_argument("--bead-prefix", default=None,
                        help="Beads issue prefix (defaults to project name).")
    parser.add_argument("--if-needed", action="store_true",
                        help="Do nothing when .agent-harness.json already exists.")
    parser.add_argument("--force", action="store_true",
                        help="Overwrite existing files in target directory.")
    args = parser.parse_args()
    copied, skipped = bootstrap_project(
        target=args.target, project_name=args.project_name,
        bead_prefix=args.bead_prefix, force=args.force, if_needed=args.if_needed,
    )
    prefix = slugify(args.bead_prefix or args.project_name)
    if args.if_needed and not copied and not skipped:
        print("Agent harness already initialized; no changes made.")
        return 0
    print(f"Bootstrapped '{args.project_name}' (bead-prefix={prefix})")
    print(f"  Written: {len(copied)} file(s)")
    if skipped:
        print(f"  Skipped existing: {len(skipped)} file(s) (pass --force to overwrite)")
    print("Next steps:")
    print(f"  cd {args.target}")
    print("  make hooks")
    print(f"  bd init --prefix {prefix}")
    print("  make test-agent-guards")
    print("  T3 Code: open this repo as a project; new threads default to isolated worktrees")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
