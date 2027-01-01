#!/usr/bin/env python3
"""Validate starter repository hygiene, schemas, rule includes, and public safety.

Runs with the Python standard library only so CI and fresh machines require no
extra packages.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

SKIP_DIRS = frozenset({".git", ".venv", "__pycache__", "node_modules", ".worktrees"})

FORBIDDEN_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("macOS user home path", re.compile(r"/Users/[A-Za-z0-9._-]+")),
    ("Linux user home path", re.compile(r"/home/[A-Za-z0-9._-]+")),
    ("OpenAI-style API key", re.compile(r"\bsk-[A-Za-z0-9]{20,}\b")),
    ("GitHub personal token", re.compile(r"\bghp_[A-Za-z0-9]{20,}\b")),
    ("Private key block", re.compile(r"BEGIN [A-Z ]*PRIVATE KEY")),
)

DOCKER_LATEST_RE = re.compile(r"^\s*(?:FROM|image:)\s+\S+:latest\b", re.IGNORECASE)
RULE_INCLUDE_RE = re.compile(r"@\[[^\]]+\]\(([^)]+)\)")


def _iter_repo_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.relative_to(root).parts):
            continue
        files.append(path)
    return files


def _check_frontmatter(path: Path, text: str) -> list[str]:
    errors: list[str] = []
    if not text.startswith("---\n"):
        return [f"{path}: missing YAML frontmatter opening `---`"]
    parts = text.split("---\n", 2)
    if len(parts) < 3 or not parts[1].strip():
        return [f"{path}: malformed or empty YAML frontmatter"]
    fm_lines = parts[1].splitlines()
    if not any(":" in line for line in fm_lines):
        errors.append(f"{path}: YAML frontmatter has no key: value pairs")
    return errors


def check_repository(
    root: Path = REPO_ROOT,
    extra_deny_patterns: list[str] | None = None,
) -> list[str]:
    errors: list[str] = []
    self_path = Path(__file__).resolve()
    patterns: list[tuple[str, re.Pattern[str]]] = list(FORBIDDEN_PATTERNS)
    for raw_pat in extra_deny_patterns or []:
        patterns.append((f"custom deny pattern `{raw_pat}`", re.compile(raw_pat, re.I)))

    for path in _iter_repo_files(root):
        rel = path.relative_to(root).as_posix()

        # Never commit real secret files.
        name_lower = path.name.lower()
        if (name_lower == ".env" or name_lower.startswith(".env.")) and (
            name_lower != ".env.example" and not name_lower.endswith(".env.example")
        ):
            errors.append(f"{rel}: forbidden environment secret file in repository")
            continue

        raw = path.read_bytes()
        if b"\r\n" in raw:
            errors.append(f"{rel}: contains CRLF line endings")
        if raw and (not raw.endswith(b"\n") or raw.endswith(b"\n\n")):
            errors.append(f"{rel}: must end with a single LF newline")

        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            errors.append(f"{rel}: non-UTF-8 file found in text-only starter")
            continue

        for line_no, line in enumerate(text.splitlines(), start=1):
            if line != line.rstrip(" \t"):
                errors.append(f"{rel}:{line_no}: trailing whitespace")
                break

        if path.suffix == ".json":
            try:
                json.loads(text)
            except json.JSONDecodeError as exc:
                errors.append(f"{rel}: invalid JSON ({exc})")

        # Frontmatter checks for skills, agents, commands, and rules.
        rel_parts = path.relative_to(root).parts
        needs_frontmatter = (
            (len(rel_parts) >= 3 and rel_parts[-3:-1] == (".agents", "rules") and path.suffix == ".md")
            or (len(rel_parts) >= 3 and rel_parts[-3:-1] == (".agents", "agents") and path.suffix == ".md")
            or (len(rel_parts) >= 4 and rel_parts[-4:-2] in {(".agents", "skills"), (".claude", "skills")} and path.name == "SKILL.md")
            or (len(rel_parts) >= 3 and rel_parts[-3:-1] == (".opencode", "agents") and path.suffix == ".md")
            or (len(rel_parts) >= 3 and rel_parts[-3:-1] == (".opencode", "commands") and path.suffix == ".md")
        )
        if needs_frontmatter:
            errors.extend(_check_frontmatter(path.relative_to(root), text))

        # Rule include resolution check.
        if len(rel_parts) >= 3 and rel_parts[-3:-1] == (".agents", "rules") and path.suffix == ".md":
            if "trigger: glob" not in text:
                errors.append(f"{rel}: rule must declare `trigger: glob`")
            match = RULE_INCLUDE_RE.search(text)
            if not match:
                errors.append(f"{rel}: rule must include a directory AGENTS.md via `@[Label](path)`")
            else:
                target = (path.parent / match.group(1)).resolve()
                if not target.is_file():
                    errors.append(f"{rel}: broken rule include target `{match.group(1)}`")

        # Docker :latest tag check.
        if path.name == "Dockerfile" or "docker-compose" in path.name:
            for line_no, line in enumerate(text.splitlines(), start=1):
                if DOCKER_LATEST_RE.search(line):
                    errors.append(f"{rel}:{line_no}: mutable `:latest` Docker tag is forbidden")

        # Privacy / public-safety leak check (skip this scanner file itself for built-in regexes).
        active_patterns = (
            patterns[len(FORBIDDEN_PATTERNS) :]
            if path.resolve() == self_path
            else patterns
        )
        for label, pattern in active_patterns:
            if pattern.search(text):
                errors.append(f"{rel}: forbidden public-safety match ({label})")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--deny-pattern",
        action="append",
        default=[],
        help="Additional case-insensitive regex pattern forbidden anywhere in the repo.",
    )
    args = parser.parse_args()
    errors = check_repository(REPO_ROOT, extra_deny_patterns=args.deny_pattern)
    if errors:
        print("Public hygiene check FAILED:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1
    print("Public hygiene check PASSED: all files clean, valid, and public-safe.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
