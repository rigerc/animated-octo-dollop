#!/usr/bin/env python3
"""Install or verify the project-scoped multi-agent harness.

Run from a template clone to verify its checked-in harness, or from the
starter checkout with --target to overlay the harness onto another repository.
Existing target files are preserved unless --force is supplied.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import stat
import subprocess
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
    "scripts/post_merge_beads.py", "scripts/beads_startup.py", "scripts/guard_node_modules.py",
    "scripts/bootstrap.py",
)

REQUIRED_FILES = (
    "AGENTS.md", "CLAUDE.md", ".gitignore", ".pre-commit-config.yaml",
    "Makefile", "t3.json", "opencode.json", ".github/pull_request_template.md",
    ".codex/hooks.json", ".opencode/plugins/agent-guard.ts",
    ".claude/settings.json", ".pi/extensions/agent-guard.ts",
    ".agents/agents/reviewer.md", ".agents/skills/feature-worktree/SKILL.md",
    "githooks/post-merge", "scripts/agent_guard.py",
    "scripts/claude_code_guard.py", "scripts/codex_pre_tool_use.py",
    "scripts/t3_worktree_setup.py", "scripts/post_merge_beads.py",
    "scripts/beads_startup.py", "scripts/guard_node_modules.py", "scripts/bootstrap.py",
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
               skipped: list[str], base_rel: Path) -> None:
    for item in sorted(src_root.rglob("*")):
        if not item.is_file() or "__pycache__" in item.parts:
            continue
        rel = base_rel / item.relative_to(src_root)
        _copy_file(item, dst_root / rel, project_name=project_name,
                   bead_prefix=bead_prefix, force=force,
                   rel_posix=rel.as_posix(), copied=copied, skipped=skipped)


def _write_marker(target: Path, project_name: str, bead_prefix: str) -> None:
    payload = {
        "harness": "agent-harness-starter",
        "version": HARNESS_VERSION,
        "project_name": project_name,
        "bead_prefix": bead_prefix,
    }
    (target / HARNESS_MARKER).write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8"
    )


def install_git_hooks(target: Path) -> bool:
    """Activate the checked-in hooks for this repository; return whether installed."""
    hooks_dir = target / "githooks"
    if not (hooks_dir / "post-merge").is_file():
        return False
    result = subprocess.run(
        ["git", "-C", str(target), "rev-parse", "--show-toplevel"],
        capture_output=True, text=True, check=False,
    )
    if result.returncode != 0:
        return False
    subprocess.run(
        ["git", "-C", str(target), "config", "--local", "core.hooksPath", "githooks"],
        check=True,
    )
    return True


def bootstrap_project(*, target: Path, project_name: str | None = None,
                      bead_prefix: str | None = None, force: bool = False,
                      if_needed: bool = False,
                      starter_root: Path = STARTER_ROOT) -> tuple[list[str], list[str]]:
    target_root = target.resolve()
    starter = starter_root.resolve()
    resolved_name = (project_name or target_root.name).strip()
    if not resolved_name:
        raise ValueError("Project name cannot be empty.")
    resolved_prefix = slugify(bead_prefix or resolved_name)
    target_root.mkdir(parents=True, exist_ok=True)
    marker = target_root / HARNESS_MARKER
    if if_needed and marker.is_file():
        if target_root == starter:
            missing = [rel for rel in REQUIRED_FILES if not (starter / rel).is_file()]
            if missing:
                raise FileNotFoundError(
                    "The harness marker exists, but required project assets are missing: "
                    + ", ".join(missing)
                )
        install_git_hooks(target_root)
        return [], []

    copied: list[str] = []
    skipped: list[str] = []
    if target_root == starter:
        missing = [rel for rel in REQUIRED_FILES if not (starter / rel).is_file()]
        if missing:
            raise FileNotFoundError(
                "This project is missing checked-in harness assets and cannot "
                "self-repair from a template clone: " + ", ".join(missing)
            )
    else:
        for rel_str in CORE_PATHS:
            src = starter / rel_str
            if not src.exists():
                raise FileNotFoundError(f"Starter harness asset is missing: {src}")
            if src.is_dir():
                _copy_tree(src, target_root, project_name=resolved_name,
                           bead_prefix=resolved_prefix, force=force,
                           copied=copied, skipped=skipped, base_rel=Path(rel_str))
            else:
                _copy_file(src, target_root / rel_str, project_name=resolved_name,
                           bead_prefix=resolved_prefix, force=force,
                           rel_posix=rel_str, copied=copied, skipped=skipped)

    _write_marker(target_root, resolved_name, resolved_prefix)
    copied.append(HARNESS_MARKER)
    install_git_hooks(target_root)
    return copied, skipped


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", type=Path, default=Path("."),
                        help="Target project directory (defaults to the current repository).")
    parser.add_argument("--project-name", default=None,
                        help="Project name (defaults to the target directory name).")
    parser.add_argument("--bead-prefix", default=None,
                        help="Beads issue prefix (defaults to the project name).")
    parser.add_argument("--if-needed", action="store_true",
                        help="Do nothing when .agent-harness.json already exists.")
    parser.add_argument("--force", action="store_true",
                        help="Overwrite existing files in target directory.")
    args = parser.parse_args()
    copied, skipped = bootstrap_project(
        target=args.target, project_name=args.project_name,
        bead_prefix=args.bead_prefix, force=args.force, if_needed=args.if_needed,
    )
    if args.if_needed and not copied and not skipped:
        print("Agent harness already initialized; no changes made.")
        return 0
    print(f"Agent harness ready for '{args.project_name or args.target.resolve().name}'")
    print(f"  Written: {len(copied)} file(s)")
    if (args.target.resolve() / "githooks" / "post-merge").is_file():
        print("  Git hooks active (core.hooksPath=githooks)")
    if skipped:
        print(f"  Preserved existing: {len(skipped)} file(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
