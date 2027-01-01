#!/usr/bin/env python3
"""Claude Code PreToolUse adapter for the shared multi-agent policy engine."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from agent_guard import evaluate  # noqa: E402


def main() -> int:
    try:
        event = json.load(sys.stdin)
        tool = str(event.get("tool_name", ""))
        args = event.get("tool_input") or {}
        result = evaluate(tool, args if isinstance(args, dict) else {}, Path.cwd())
    except Exception as exc:
        print(f"Security policy evaluation failed closed: {exc}", file=sys.stderr)
        return 2
    if not result["allowed"]:
        print(result["reason"], file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
