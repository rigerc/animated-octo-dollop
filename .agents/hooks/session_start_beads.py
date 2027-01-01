#!/usr/bin/env python3
"""Antigravity SessionStart hook wrapping `bd prime --max-memories 15`.

Returns strict Antigravity protojson (`injectSteps` -> `systemMessage`), and
always fails open with `{}` on missing `bd`, non-zero exit, timeout, or empty
output.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable

BD_COMMAND = ["bd", "prime", "--max-memories", "15"]
BD_TIMEOUT_SECONDS = 8


def _resolve_target_cwd(payload: dict[str, Any]) -> Path:
    cwd = payload.get("cwd")
    if isinstance(cwd, str) and cwd.strip():
        candidate = Path(cwd)
        if candidate.is_dir():
            return candidate

    workspace_paths = payload.get("workspacePaths")
    if isinstance(workspace_paths, list):
        for item in workspace_paths:
            if isinstance(item, str) and item.strip():
                candidate = Path(item)
                if candidate.is_dir():
                    return candidate

    return Path(__file__).resolve().parents[2]


def _default_runner(
    cmd: list[str], cwd: Path, timeout: int
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def build_session_start_response(
    payload: dict[str, Any],
    runner: Callable[[list[str], Path, int], subprocess.CompletedProcess[str]]
    | None = None,
) -> dict[str, Any]:
    run_fn = runner or _default_runner
    target_cwd = _resolve_target_cwd(payload)

    try:
        proc = run_fn(BD_COMMAND, target_cwd, BD_TIMEOUT_SECONDS)
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return {}

    if proc.returncode != 0:
        return {}

    output = (proc.stdout or "").strip()
    if not output:
        return {}

    return {
        "injectSteps": [
            {
                "systemMessage": {
                    "systemMessage": output,
                }
            }
        ]
    }


def _read_stdin_json() -> dict[str, Any]:
    try:
        raw = sys.stdin.read()
    except OSError:
        return {}
    if not raw.strip():
        return {}
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def main() -> int:
    payload = _read_stdin_json()
    response = build_session_start_response(payload)
    sys.stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
