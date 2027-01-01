#!/usr/bin/env python3
"""Parameterized Antigravity PreToolUse guardrail hook.

Reads optional project policy overrides from sibling `policy.json` and enforces:
1. Secret / private data protection on read, write, and shell commands
   (explicitly allowing `.env.example`).
2. Blocking manual edits to `.beads/**`, `.dolt/**`, `.beads.gate.lock`,
   and any configured `extra_blocked_write_segments`.
3. Blocking `git push` targeting protected branches (default: `main`, including
   bare `git push` while checked out on a protected branch).
4. Blocking commands that start, stop, or restart a live running instance
   (`docker compose up/down/stop/restart`, `make dev/stop`, `uvicorn`, `vite`
   dev/preview) while allowing `docker compose build`, `config`, `ps`, and tests.
5. Explicitly permitting normal edits inside `.worktrees/**`.
"""
from __future__ import annotations

import json
import posixpath
import re
import shlex
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

READ_TOOLS = frozenset(
    {"read_file", "view_file", "view_file_outline", "view_code_item"}
)
WRITE_TOOLS = frozenset(
    {
        "write_file",
        "write_to_file",
        "edit_file",
        "replace_file_content",
        "multi_replace_file_content",
    }
)
SHELL_TOOLS = frozenset({"run_command"})

PATH_ARG_KEYS = ("path", "targetfile", "absolutepath", "file_path", "filepath")
COMMAND_ARG_KEYS = ("commandline", "command", "cmd")

DEFAULT_SECRET_EXACT_NAMES = frozenset(
    {
        "cookies.txt",
        ".beads-credential-key",
        "id_rsa",
        "id_ed25519",
        "id_ecdsa",
        "id_dsa",
        ".netrc",
        "credentials.json",
        "secrets.json",
        "secrets.yaml",
        "secrets.yml",
    }
)
SECRET_EXTENSIONS = (".pem", ".key", ".p12", ".pfx")
DEFAULT_BEADS_DOLT_SEGMENTS = frozenset({".beads", ".dolt"})
BEADS_LOCK_NAMES = frozenset({".beads.gate.lock"})

COMPOSE_LIFECYCLE_SUBCOMMANDS = frozenset(
    {"up", "down", "stop", "start", "restart", "kill", "rm", "pause", "unpause"}
)
DOCKER_LIFECYCLE_SUBCOMMANDS = frozenset(
    {
        "up",
        "down",
        "stop",
        "start",
        "restart",
        "kill",
        "rm",
        "pause",
        "unpause",
        "run",
    }
)
LIVE_SERVICE_BINARIES = frozenset(
    {
        "uvicorn",
        "gunicorn",
        "launchctl",
        "systemctl",
        "supervisorctl",
        "pkill",
        "killall",
    }
)
SHELL_MUTATING_BINARIES = frozenset(
    {
        "rm",
        "mv",
        "cp",
        "touch",
        "mkdir",
        "rmdir",
        "tee",
        "truncate",
        "chmod",
        "chown",
        "ln",
        "dd",
        "install",
    }
)

COMPOSE_FLAGS_WITH_VALUE = frozenset(
    {
        "-f",
        "--file",
        "-p",
        "--project-name",
        "--profile",
        "--env-file",
        "--project-directory",
        "--ansi",
        "--progress",
        "--parallel",
    }
)
DOCKER_FLAGS_WITH_VALUE = frozenset(
    {
        "-H",
        "--host",
        "-l",
        "--log-level",
        "-c",
        "--context",
        "--config",
        "--tlscacert",
        "--tlscert",
        "--tlskey",
    }
)
GIT_FLAGS_WITH_VALUE = frozenset(
    {
        "-C",
        "-c",
        "--git-dir",
        "--work-tree",
        "--namespace",
        "--super-prefix",
        "--config-env",
    }
)
GIT_PUSH_FLAGS_WITH_VALUE = frozenset(
    {
        "-o",
        "--push-option",
        "--repo",
        "--receive-pack",
        "--exec",
        "--force-with-lease",
        "--signed",
    }
)
MAKE_FLAGS_WITH_VALUE = frozenset({"-C", "-f", "--file", "--makefile", "-I", "-j", "-o"})

ENV_FILE_RE = re.compile(
    r"(?<![A-Za-z0-9._-])(?:[^\s'\"`;|&()=<>]*/)?\.env(?:\.[A-Za-z0-9._-]+)?(?![A-Za-z0-9._-])"
)
BEADS_DOLT_TOKEN_RE = re.compile(
    r"(?:^|/)(?:\.beads|\.dolt)(?:/|$)|(?:^|/)\.beads\.gate\.lock$"
)


@dataclass(frozen=True)
class GuardPolicy:
    protected_branches: frozenset[str] = frozenset({"main"})
    blocked_make_targets: frozenset[str] = frozenset(
        {"dev", "stop", "api", "app", "open"}
    )
    secret_exact_names: frozenset[str] = DEFAULT_SECRET_EXACT_NAMES
    secret_path_segments: frozenset[str] = frozenset({"oauth_tokens"})
    blocked_write_segments: frozenset[str] = DEFAULT_BEADS_DOLT_SEGMENTS


def _string_set(raw: Any) -> set[str]:
    if not isinstance(raw, list):
        return set()
    return {str(item).strip().lower() for item in raw if isinstance(item, str) and item.strip()}


def load_policy(policy_path: Path | None = None) -> GuardPolicy:
    target = policy_path or (Path(__file__).resolve().parent / "policy.json")
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return GuardPolicy()
    if not isinstance(data, dict):
        return GuardPolicy()

    branches = _string_set(data.get("protected_branches")) or {"main"}
    make_targets = _string_set(data.get("blocked_make_targets"))
    if "blocked_make_targets" not in data:
        make_targets = set(GuardPolicy().blocked_make_targets)
    extra_secrets = _string_set(data.get("extra_secret_names"))
    extra_segments = _string_set(data.get("extra_secret_segments"))
    extra_blocked_write = _string_set(data.get("extra_blocked_write_segments"))

    return GuardPolicy(
        protected_branches=frozenset(branches),
        blocked_make_targets=frozenset(make_targets),
        secret_exact_names=DEFAULT_SECRET_EXACT_NAMES | frozenset(extra_secrets),
        secret_path_segments=frozenset({"oauth_tokens"}) | frozenset(extra_segments),
        blocked_write_segments=DEFAULT_BEADS_DOLT_SEGMENTS | frozenset(extra_blocked_write),
    )


def _allow() -> dict[str, str]:
    return {"decision": "allow"}


def _deny(reason: str) -> dict[str, str]:
    return {"decision": "deny", "reason": reason}


def _normalize_path_parts(raw_path: str) -> tuple[str, tuple[str, ...]]:
    cleaned = raw_path.strip().strip("'\"")
    cleaned = cleaned.replace("\\", "/")
    normalized = posixpath.normpath(cleaned)
    parts = tuple(p for p in normalized.split("/") if p and p != ".")
    return normalized, parts


def check_secret_path(raw_path: str, policy: GuardPolicy) -> str | None:
    if not raw_path or not raw_path.strip():
        return None
    _, parts = _normalize_path_parts(raw_path)
    if not parts:
        return None

    lower_parts = [p.lower() for p in parts]
    basename = lower_parts[-1]

    if basename == ".env" or basename.startswith(".env."):
        if basename == ".env.example" or basename.endswith(".env.example"):
            return None
        return (
            f"Blocked access to secret environment file '{raw_path}'. "
            "Only '.env.example' may be read or edited by agents."
        )

    if basename in policy.secret_exact_names:
        return f"Blocked access to secret/private file '{raw_path}'."

    if any(basename.endswith(ext) for ext in SECRET_EXTENSIONS):
        return f"Blocked access to key/certificate file '{raw_path}'."

    for seg in lower_parts:
        if seg in policy.secret_path_segments:
            return f"Blocked access to private token path '{raw_path}'."

    return None


def check_protected_write_path(raw_path: str, policy: GuardPolicy) -> str | None:
    if not raw_path or not raw_path.strip():
        return None
    _, parts = _normalize_path_parts(raw_path)
    if not parts:
        return None

    lower_parts = [p.lower() for p in parts]
    if any(seg in policy.blocked_write_segments for seg in lower_parts) or (
        lower_parts[-1] in BEADS_LOCK_NAMES
    ):
        return (
            f"Blocked manual edit of protected state '{raw_path}'. "
            "Use the official CLI (`bd` for Beads) instead."
        )
    return None


def _split_shell_segments(command: str) -> list[str]:
    segments: list[str] = []
    current: list[str] = []
    in_single = False
    in_double = False
    escaped = False
    i = 0
    length = len(command)

    while i < length:
        ch = command[i]
        if escaped:
            current.append(ch)
            escaped = False
            i += 1
            continue
        if ch == "\\" and not in_single:
            current.append(ch)
            escaped = True
            i += 1
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
            current.append(ch)
            i += 1
            continue
        if ch == '"' and not in_single:
            in_double = not in_double
            current.append(ch)
            i += 1
            continue

        if not in_single and not in_double:
            two = command[i : i + 2]
            if two in ("&&", "||"):
                seg = "".join(current).strip()
                if seg:
                    segments.append(seg)
                current = []
                i += 2
                continue
            if ch in (";", "|", "\n"):
                seg = "".join(current).strip()
                if seg:
                    segments.append(seg)
                current = []
                i += 1
                continue

        current.append(ch)
        i += 1

    tail = "".join(current).strip()
    if tail:
        segments.append(tail)
    return segments


def _tokenize(segment: str) -> list[str]:
    try:
        return shlex.split(segment, posix=True)
    except ValueError:
        return segment.split()


def _strip_command_wrappers(tokens: list[str]) -> list[str]:
    idx = 0
    while idx < len(tokens):
        tok = tokens[idx]
        if re.match(r"^[A-Za-z_][A-Za-z0-9_]*=.*", tok):
            idx += 1
            continue
        if tok in ("env", "command", "time", "nohup"):
            idx += 1
            continue
        break
    return tokens[idx:]


def _detect_current_branch(start_dir: str | None) -> str | None:
    if not start_dir:
        return None
    cur = Path(start_dir).resolve()
    for directory in (cur, *cur.parents):
        dot_git = directory / ".git"
        if dot_git.is_dir():
            head_file = dot_git / "HEAD"
        elif dot_git.is_file():
            try:
                content = dot_git.read_text(encoding="utf-8").strip()
            except OSError:
                return None
            if not content.startswith("gitdir:"):
                return None
            git_dir = Path(content.split(":", 1)[1].strip())
            if not git_dir.is_absolute():
                git_dir = (directory / git_dir).resolve()
            head_file = git_dir / "HEAD"
        else:
            continue

        try:
            head_text = head_file.read_text(encoding="utf-8").strip()
        except OSError:
            return None
        prefix = "ref: refs/heads/"
        if head_text.startswith(prefix):
            return head_text[len(prefix) :]
        return None
    return None


def _check_git_push(
    tokens: list[str], cwd: str | None, policy: GuardPolicy
) -> str | None:
    git_cwd = cwd
    idx = 1
    while idx < len(tokens):
        tok = tokens[idx]
        if tok == "-C" and idx + 1 < len(tokens):
            git_cwd = tokens[idx + 1]
            idx += 2
            continue
        if tok in GIT_FLAGS_WITH_VALUE:
            idx += 2
            continue
        if tok.startswith("-"):
            idx += 1
            continue
        break

    if idx >= len(tokens) or tokens[idx] != "push":
        return None

    push_args = tokens[idx + 1 :]
    positionals: list[str] = []
    i = 0
    while i < len(push_args):
        arg = push_args[i]
        if arg in ("--all", "--mirror"):
            return "Blocked `git push --all/--mirror` because it can push protected branches."
        if arg in GIT_PUSH_FLAGS_WITH_VALUE:
            i += 2
            continue
        if arg.startswith("-"):
            i += 1
            continue
        positionals.append(arg)
        i += 1

    protected_refs = policy.protected_branches | {
        f"refs/heads/{b}" for b in policy.protected_branches
    }

    refspecs = positionals[1:] if len(positionals) >= 2 else []
    for refspec in refspecs:
        target = refspec.split(":", 1)[1] if ":" in refspec else refspec
        target = target.lstrip("+").strip().lower()
        if target in protected_refs:
            return (
                f"Blocked `git push` targeting protected branch '{target}'. "
                "Push to a feature branch instead."
            )

    if not refspecs:
        branch = _detect_current_branch(git_cwd)
        if branch and branch.lower() in policy.protected_branches:
            return (
                f"Blocked bare `git push` while on protected branch '{branch}'. "
                "Switch to a feature branch or worktree first."
            )

    return None


def _find_subcommand(args: list[str], flags_with_value: frozenset[str]) -> str | None:
    i = 0
    while i < len(args):
        arg = args[i]
        if arg in flags_with_value:
            i += 2
            continue
        if arg.startswith("-"):
            i += 1
            continue
        return arg.lower()
    return None


def _check_live_instance(tokens: list[str], policy: GuardPolicy) -> str | None:
    if not tokens:
        return None
    binary = posixpath.basename(tokens[0]).lower()

    if binary in LIVE_SERVICE_BINARIES:
        return (
            f"Blocked live-instance control command `{binary}`. "
            "Do not start, stop, or restart running services without approval."
        )

    if binary == "make":
        targets: list[str] = []
        i = 1
        while i < len(tokens):
            tok = tokens[i]
            if tok in MAKE_FLAGS_WITH_VALUE:
                i += 2
                continue
            if tok.startswith("-") or "=" in tok:
                i += 1
                continue
            targets.append(tok.lower())
            i += 1
        for target in targets:
            if target in policy.blocked_make_targets:
                return (
                    f"Blocked live-instance target `make {target}`. "
                    "Test and build targets (`make check`, `make build`) remain allowed."
                )
        return None

    if binary == "docker-compose":
        sub = _find_subcommand(tokens[1:], COMPOSE_FLAGS_WITH_VALUE)
        if sub in COMPOSE_LIFECYCLE_SUBCOMMANDS:
            return (
                f"Blocked `docker-compose {sub}` on live stack. "
                "Build/config inspection is allowed; do not start/stop containers."
            )
        return None

    if binary == "docker":
        sub = _find_subcommand(tokens[1:], DOCKER_FLAGS_WITH_VALUE)
        if sub == "compose":
            compose_idx = tokens.index("compose") + 1
            compose_sub = _find_subcommand(
                tokens[compose_idx:], COMPOSE_FLAGS_WITH_VALUE
            )
            if compose_sub in COMPOSE_LIFECYCLE_SUBCOMMANDS:
                return (
                    f"Blocked `docker compose {compose_sub}` on live stack. "
                    "`docker compose build` and `config` remain allowed."
                )
            return None
        if sub in DOCKER_LIFECYCLE_SUBCOMMANDS:
            return (
                f"Blocked `docker {sub}` on live containers. "
                "Do not start, stop, or remove running containers."
            )
        return None

    if binary == "caddy":
        sub = _find_subcommand(tokens[1:], frozenset())
        if sub in ("run", "start", "stop", "reload"):
            return f"Blocked live reverse-proxy control command `caddy {sub}`."
        return None

    if binary in ("python", "python3"):
        for idx, tok in enumerate(tokens[1:], start=1):
            if tok == "-m" and idx + 1 < len(tokens):
                mod = tokens[idx + 1].lower()
                if mod in ("uvicorn", "gunicorn", "http.server"):
                    return f"Blocked live server startup via `{binary} -m {mod}`."
        return None

    if binary == "vite" or (
        binary == "npx" and len(tokens) > 1 and tokens[1] == "vite"
    ):
        rest = tokens[2:] if binary == "npx" else tokens[1:]
        sub = _find_subcommand(rest, frozenset())
        if sub != "build":
            return "Blocked Vite dev/preview server startup."
        return None

    if binary in ("npm", "pnpm", "yarn"):
        rest = [t for t in tokens[1:] if not t.startswith("-")]
        if rest:
            if rest[0] == "start":
                return f"Blocked live server command `{binary} start`."
            if rest[0] == "run" and len(rest) > 1 and rest[1] in ("dev", "preview"):
                return (
                    f"Blocked live dev/preview server command `{binary} run {rest[1]}`."
                )
        return None

    return None


def _check_shell_beads_mutation(segment: str, tokens: list[str]) -> str | None:
    if not tokens:
        return None
    binary = posixpath.basename(tokens[0]).lower()
    if binary == "bd":
        return None

    has_beads_target = any(
        BEADS_DOLT_TOKEN_RE.search(tok.replace("\\", "/").lstrip("<>"))
        for tok in tokens[1:]
    ) or bool(
        re.search(
            r"[<>]+\s*['\"]?[^\s'\"`;|&]*(?:\.beads|\.dolt|\.beads\.gate\.lock)",
            segment,
        )
    )

    if not has_beads_target:
        return None

    has_redirection = bool(
        re.search(
            r"(?:^|[^<])>>?\s*['\"]?[^\s'\"`;|&]*(?:\.beads|\.dolt|\.beads\.gate\.lock)",
            segment,
        )
    )
    if has_redirection:
        return "Blocked shell redirection mutating `.beads/` or `.dolt/` state. Use `bd` CLI."

    if binary in SHELL_MUTATING_BINARIES:
        return (
            f"Blocked `{binary}` modifying `.beads/` or `.dolt/` state. "
            "Use the `bd` CLI instead."
        )

    if binary in ("sed", "perl") and any(
        t == "-i" or t.startswith("-i") for t in tokens[1:]
    ):
        return (
            f"Blocked in-place `{binary}` edit of `.beads/` or `.dolt/` state. "
            "Use the `bd` CLI instead."
        )

    if binary == "git":
        sub = _find_subcommand(tokens[1:], GIT_FLAGS_WITH_VALUE)
        if sub in ("checkout", "restore", "reset", "rm", "clean"):
            return (
                f"Blocked `git {sub}` mutating `.beads/` or `.dolt/` state. "
                "Use the `bd` CLI instead."
            )

    if binary in ("python", "python3", "node", "ruby"):
        return (
            f"Blocked `{binary}` script touching `.beads/` or `.dolt/` state. "
            "Use the `bd` CLI instead."
        )

    return None


def _check_shell_secrets(
    segment: str, tokens: list[str], policy: GuardPolicy
) -> str | None:
    for tok in tokens:
        candidates = [tok]
        if "=" in tok:
            candidates.append(tok.split("=", 1)[1])
        for cand in candidates:
            stripped = cand.lstrip("<>012&").strip("'\"")
            reason = check_secret_path(stripped, policy)
            if reason:
                return reason

    for match in ENV_FILE_RE.finditer(segment):
        reason = check_secret_path(match.group(0), policy)
        if reason:
            return reason

    for secret_name in ("cookies.txt", ".beads-credential-key"):
        if re.search(
            rf"(?<![A-Za-z0-9._-]){re.escape(secret_name)}(?![A-Za-z0-9._-])",
            segment,
            re.IGNORECASE,
        ):
            return f"Blocked shell command referencing secret/private data '{secret_name}'."

    return None


def check_shell_command(
    command: str, cwd: str | None = None, policy: GuardPolicy | None = None
) -> str | None:
    if not command or not command.strip():
        return None
    active_policy = policy or load_policy()

    for segment in _split_shell_segments(command):
        tokens = _strip_command_wrappers(_tokenize(segment))
        if not tokens:
            continue

        reason = _check_shell_secrets(segment, tokens, active_policy)
        if reason:
            return reason

        reason = _check_shell_beads_mutation(segment, tokens)
        if reason:
            return reason

        if posixpath.basename(tokens[0]).lower() == "git":
            reason = _check_git_push(tokens, cwd, active_policy)
            if reason:
                return reason

        reason = _check_live_instance(tokens, active_policy)
        if reason:
            return reason

    return None


def _extract_arg(args: dict[str, Any], keys: tuple[str, ...]) -> str | None:
    lowered = {k.lower(): v for k, v in args.items() if isinstance(k, str)}
    for key in keys:
        val = lowered.get(key)
        if isinstance(val, str) and val.strip():
            return val
    return None


def evaluate_pre_tool_use(
    payload: dict[str, Any], policy: GuardPolicy | None = None
) -> dict[str, str]:
    tool_call = payload.get("toolCall")
    if not isinstance(tool_call, dict):
        return _allow()

    tool_name = str(tool_call.get("name") or "").strip().lower()
    args = tool_call.get("args")
    if not isinstance(args, dict):
        return _allow()

    active_policy = policy or load_policy()

    if tool_name in READ_TOOLS:
        path = _extract_arg(args, PATH_ARG_KEYS)
        if path:
            reason = check_secret_path(path, active_policy)
            if reason:
                return _deny(reason)
        return _allow()

    if tool_name in WRITE_TOOLS:
        path = _extract_arg(args, PATH_ARG_KEYS)
        if path:
            reason = check_secret_path(path, active_policy)
            if reason:
                return _deny(reason)
            reason = check_protected_write_path(path, active_policy)
            if reason:
                return _deny(reason)
        return _allow()

    if tool_name in SHELL_TOOLS:
        command = _extract_arg(args, COMMAND_ARG_KEYS)
        cwd = payload.get("cwd") if isinstance(payload.get("cwd"), str) else None
        if command:
            reason = check_shell_command(command, cwd=cwd, policy=active_policy)
            if reason:
                return _deny(reason)
        return _allow()

    return _allow()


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
    result = evaluate_pre_tool_use(payload)
    sys.stdout.write(json.dumps(result, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
