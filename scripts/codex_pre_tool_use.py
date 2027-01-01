#!/usr/bin/env python3
"""Codex PreToolUse adapter for the shared agent policy engine."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "scripts" / "agent_guard.py"


def main() -> int:
    try:
        event = json.load(sys.stdin)
        result = subprocess.run(
            [sys.executable, str(ENGINE), "--adapter", "codex"],
            input=json.dumps(event),
            text=True,
            capture_output=True,
            cwd=event.get("cwd") or ROOT,
            check=False,
        )
    except Exception as exc:
        print(json.dumps({
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": f"Security policy adapter failed closed: {exc}",
            }
        }))
        return 0
    if result.returncode != 0:
        print(json.dumps({
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": result.stderr.strip() or "Security policy adapter failed closed.",
            }
        }))
        return 0
    if result.stdout.strip():
        print(result.stdout.strip())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
