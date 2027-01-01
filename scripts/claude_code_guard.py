#!/usr/bin/env python3
"""Claude Code PreToolUse guard for secrets and protected repository state."""
from __future__ import annotations
import json
import re
import shlex
import sys
from pathlib import Path
from pathlib import PurePosixPath

def deny(message: str) -> None:
    print(message, file=sys.stderr)
    raise SystemExit(2)

def protected_path(value: str, writing: bool) -> str | None:
    parts = [p.lower() for p in PurePosixPath(value.replace("\\", "/").strip().strip("'\"")).parts]
    name = parts[-1] if parts else ""
    if name == ".env" or (name.startswith(".env.") and name != ".env.example"):
        return "Access to environment secret files is blocked; use .env.example."
    if name in {"cookies.txt", ".netrc", "credentials.json", "secrets.json", "id_rsa", "id_ed25519"} or name.endswith((".pem", ".key", ".p12", ".pfx")) or "oauth_tokens" in parts:
        return "Access to credential, private-key, or token files is blocked."
    if writing and (any(p in {".beads", ".dolt"} for p in parts) or name == ".beads.gate.lock"):
        return "Manual edits to Beads/Dolt state are blocked; use the bd CLI."
    return None

def main() -> int:
    try:
        event = json.load(sys.stdin)
    except (json.JSONDecodeError, OSError):
        return 0
    tool = str(event.get("tool_name", ""))
    args = event.get("tool_input") or {}
    if tool in {"Read", "Write", "Edit", "MultiEdit"}:
        paths = [str(args.get("file_path") or args.get("path") or "")]
        if tool == "MultiEdit":
            paths += [str(edit.get("file_path") or args.get("file_path") or "") for edit in args.get("edits", [])]
        for path in paths:
            reason = protected_path(path, tool != "Read")
            if reason:
                deny(reason)
    if tool == "Bash":
        command = str(args.get("command", ""))
        if re.search(r"\bgit\s+worktree\s+add\b", command) and Path(".git").is_file():
            deny("This checkout is already a linked worktree; T3 Code manages its worktree. Do not create a nested worktree.")
        if re.search(r"\bgit\s+push\b", command) and re.search(r"(?:\bmain\b|refs/heads/main)", command):
            deny("Pushing to protected branch main is blocked; push a feature branch.")
        if re.search(r"\bgit\s+push\s*$", command):
            deny("Bare git push is blocked; explicitly target a feature branch.")
        if re.search(r"\b(?:docker\s+compose\s+(?:up|down|stop|restart)|make\s+(?:dev|stop))\b", command):
            deny("Starting, stopping, or restarting a live instance requires explicit approval.")
        if any(op in command for op in (" > ", "tee ", "rm ", "mv ", "cp ")):
            for token in shlex.split(command):
                reason = protected_path(token, True)
                if reason:
                    deny(reason)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
