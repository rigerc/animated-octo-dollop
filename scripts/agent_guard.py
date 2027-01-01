#!/usr/bin/env python3
"""Shared pre-tool policy engine used by Claude Code, Codex, OpenCode, and Pi."""
from __future__ import annotations

import argparse
import json
import re
import shlex
import sys
from pathlib import Path, PurePosixPath
from typing import Any


def deny(message: str) -> dict[str, Any]:
    return {"allowed": False, "reason": message}


def protected_path(value: str, writing: bool) -> str | None:
    normalized = value.replace("\\", "/").strip().strip("'\"")
    parts = [part.lower() for part in PurePosixPath(normalized).parts]
    name = parts[-1] if parts else ""
    if name == ".env" or (name.startswith(".env.") and name != ".env.example"):
        return "Access to environment secret files is blocked; use .env.example."
    if (
        name in {"cookies.txt", ".netrc", "credentials.json", "secrets.json", "id_rsa", "id_ed25519"}
        or name.endswith((".pem", ".key", ".p12", ".pfx"))
        or "oauth_tokens" in parts
    ):
        return "Access to credential, private-key, or token files is blocked."
    if writing and (any(part in {".beads", ".dolt"} for part in parts) or name == ".beads.gate.lock"):
        return "Manual edits to Beads/Dolt state are blocked; use the bd CLI."
    return None


def _paths_from_patch(patch: str) -> list[str]:
    paths: list[str] = []
    for line in patch.splitlines():
        match = re.match(r"\*\*\* (?:Update|Add|Delete) File: (.+)$", line)
        if match:
            paths.append(match.group(1).strip())
    return paths


def _file_paths(tool: str, args: dict[str, Any]) -> list[str]:
    keys = ("file_path", "filePath", "path", "target_file", "targetFile")
    paths = [str(args[key]) for key in keys if isinstance(args.get(key), str)]
    edits = args.get("edits")
    if isinstance(edits, list):
        for edit in edits:
            if isinstance(edit, dict):
                paths.extend(str(edit[key]) for key in keys if isinstance(edit.get(key), str))
    if tool == "apply_patch":
        patch = args.get("command") or args.get("patch") or args.get("input")
        if isinstance(patch, str):
            paths.extend(_paths_from_patch(patch))
    return list(dict.fromkeys(paths))


def _is_linked_worktree(cwd: Path) -> bool:
    for candidate in (cwd, *cwd.parents):
        if (candidate / ".git").is_file():
            return True
    return False


# Narrow command heuristics: block catastrophic targets and obvious credential
# disclosure, while allowing ordinary cleanup and non-secret environment use.
_DANGEROUS_COMMANDS = (
    re.compile(
        r"\brm\s+(?:-[a-z]+\s+)*-[a-z]*(?:r[a-z]*f|f[a-z]*r)[a-z]*\s+"
        r"(?:--\s+)?[\"']?(?:/|~|\$HOME|\.{1,2}|\*)/?\*?[\"']?(?=\s|;|&|\||$)",
        re.IGNORECASE,
    ),
    re.compile(r"\bDROP\s+(?:TABLE|DATABASE)\b", re.IGNORECASE),
)
_SECRET_OUTPUT_COMMANDS = (
    re.compile(r"\bprintenv\s+[A-Z0-9_]*(?:KEY|SECRET|TOKEN|PASSWORD)\b"),
    re.compile(r"\becho\s+[^|;&]*\$\{?[A-Z0-9_]*(?:KEY|SECRET|TOKEN|PASSWORD)\b"),
)


def _command_denial(command: str, cwd: Path) -> str | None:
    linked_worktree = _is_linked_worktree(cwd)
    if re.search(r"\bgit\s+worktree\s+add\b", command) and linked_worktree:
        return "This checkout is already a linked worktree; T3 Code manages its worktree. Do not create a nested worktree."
    if linked_worktree and re.search(r"\bgit\s+(?:switch\s+\S|checkout\s+(?:-b|-B|--branch|--orphan|--detach|[A-Za-z0-9_/]))", command):
        return "Do not switch branches inside a T3-managed linked worktree; create or select a different T3 thread."
    if re.search(r"\bgit\s+push\s*$", command):
        return "Bare git push is blocked; explicitly target a feature branch."
    for pattern in _DANGEROUS_COMMANDS:
        if pattern.search(command):
            return "Potentially destructive command blocked; use a narrowly scoped target and request explicit approval for destructive operations."
    for pattern in _SECRET_OUTPUT_COMMANDS:
        if pattern.search(command):
            return "Command may disclose a credential through environment output; read secrets through the application's approved configuration path."
    if re.search(r"\b(?:docker\s+compose\s+(?:up|down|stop|restart)|make\s+(?:dev|stop|api|app))\b", command):
        return "Starting, stopping, or restarting a live instance requires explicit approval."

    # Shell commands can bypass file-tool restrictions. Secret reads are blocked;
    # Beads/Dolt paths are protected against mutations (not ordinary inspection).
    try:
        tokens = shlex.split(command)
    except ValueError:
        tokens = command.split()
    writes_files = bool(re.search(r"(?:\s>\s|>>|\btee\b|\brm\b|\bmv\b|\bcp\b|\bsed\s+-i\b|\bperl\s+-i\b)", command))
    for token in tokens:
        candidate = token.strip(";,(){}[]")
        reason = protected_path(candidate, writing=writes_files)
        if reason:
            return reason
    return None


def evaluate(tool: str, args: dict[str, Any], cwd: str | Path | None = None) -> dict[str, Any]:
    root = Path(cwd or Path.cwd()).resolve()
    normalized = tool.lower()
    if normalized in {"read", "write", "edit", "multiedit", "apply_patch"}:
        writing = normalized != "read"
        for path in _file_paths(normalized, args):
            reason = protected_path(path, writing=writing)
            if reason:
                return deny(reason)
    if normalized in {"bash", "shell", "exec", "terminal"}:
        command = str(args.get("command") or args.get("cmd") or args.get("script") or "")
        reason = _command_denial(command, root)
        if reason:
            return deny(reason)
    return {"allowed": True, "reason": ""}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adapter", choices=("json", "codex"), default="json")
    args = parser.parse_args()
    try:
        event = json.load(sys.stdin)
        tool = str(event.get("tool_name") or event.get("tool") or "")
        tool_input = event.get("tool_input") or event.get("input") or {}
        cwd = event.get("cwd") or Path.cwd()
        result = evaluate(tool, tool_input if isinstance(tool_input, dict) else {}, cwd)
    except Exception as exc:  # Fail closed in host adapters if the policy cannot be evaluated.
        result = deny(f"Security policy evaluation failed closed: {exc}")
    if args.adapter == "codex":
        if not result["allowed"]:
            print(json.dumps({
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": result["reason"],
                }
            }))
        return 0
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
