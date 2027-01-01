"""Unit tests for Antigravity lifecycle hooks in `.agents/hooks/`."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HOOKS_DIR = Path(__file__).resolve().parents[1]
if str(HOOKS_DIR) not in sys.path:
    sys.path.insert(0, str(HOOKS_DIR))

import pre_tool_guard  # noqa: E402
import session_start_beads  # noqa: E402


class TestSessionStartBeadsHook(unittest.TestCase):
    def test_returns_strict_protojson_inject_steps_on_success(self) -> None:
        captured: dict[str, object] = {}

        def fake_runner(
            cmd: list[str], cwd: Path, timeout: int
        ) -> subprocess.CompletedProcess[str]:
            captured["cmd"] = cmd
            captured["cwd"] = cwd
            captured["timeout"] = timeout
            return subprocess.CompletedProcess(
                args=cmd,
                returncode=0,
                stdout="# Beads Workflow Context\nMemory 1\n",
                stderr="",
            )

        with tempfile.TemporaryDirectory() as tmpdir:
            res = session_start_beads.build_session_start_response(
                {"cwd": tmpdir, "workspacePaths": [tmpdir]},
                runner=fake_runner,
            )

        self.assertEqual(captured["cmd"], ["bd", "prime", "--max-memories", "15"])
        self.assertEqual(captured["cwd"], Path(tmpdir))
        self.assertEqual(set(res.keys()), {"injectSteps"})
        step = res["injectSteps"][0]
        self.assertEqual(set(step.keys()), {"systemMessage"})
        self.assertEqual(set(step["systemMessage"].keys()), {"systemMessage"})
        self.assertEqual(
            step["systemMessage"]["systemMessage"],
            "# Beads Workflow Context\nMemory 1",
        )

    def test_fail_open_on_empty_or_error(self) -> None:
        def empty_runner(cmd, cwd, timeout):
            return subprocess.CompletedProcess(cmd, 0, stdout="  \n", stderr="")

        def fail_runner(cmd, cwd, timeout):
            return subprocess.CompletedProcess(cmd, 1, stdout="err", stderr="boom")

        def missing_runner(cmd, cwd, timeout):
            raise FileNotFoundError("bd missing")

        def timeout_runner(cmd, cwd, timeout):
            raise subprocess.TimeoutExpired(cmd=cmd, timeout=timeout)

        for runner in (empty_runner, fail_runner, missing_runner, timeout_runner):
            self.assertEqual(
                session_start_beads.build_session_start_response({}, runner=runner), {}
            )

    def test_cli_entrypoint_handles_invalid_stdin(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(HOOKS_DIR / "session_start_beads.py")],
            input="not-json",
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0)
        parsed = json.loads(proc.stdout)
        self.assertIsInstance(parsed, dict)
        self.assertTrue(set(parsed.keys()).issubset({"injectSteps"}))


class TestPreToolGuard(unittest.TestCase):
    def _eval(
        self,
        tool: str,
        args: dict[str, object],
        cwd: str | None = None,
        policy: pre_tool_guard.GuardPolicy | None = None,
    ) -> dict[str, str]:
        payload: dict[str, object] = {"toolCall": {"name": tool, "args": args}}
        if cwd is not None:
            payload["cwd"] = cwd
        return pre_tool_guard.evaluate_pre_tool_use(payload, policy=policy)

    def test_blocks_secrets_except_env_example(self) -> None:
        for tool in ("read_file", "view_file", "write_file", "edit_file"):
            for secret in (
                ".env",
                "infra/.env",
                ".worktrees/feat/infra/.env.prod",
                "cookies.txt",
                ".beads/.beads-credential-key",
                "certs/server.pem",
                "keys/private.key",
                "data/oauth_tokens/token.json",
            ):
                self.assertEqual(
                    self._eval(tool, {"Path": secret})["decision"],
                    "deny",
                    f"Expected deny for {tool} on {secret}",
                )

            for allowed in (
                ".env.example",
                "infra/.env.example",
                ".worktrees/feat/infra/.env.example",
            ):
                self.assertEqual(
                    self._eval(tool, {"Path": allowed})["decision"],
                    "allow",
                    f"Expected allow for {tool} on {allowed}",
                )

    def test_blocks_beads_dolt_edits_but_allows_worktree_code(self) -> None:
        for tool in ("write_file", "edit_file", "replace_file_content"):
            for blocked in (
                ".beads/issues.jsonl",
                ".worktrees/feat/.beads/config.yaml",
                ".dolt/noms/manifest",
                ".beads.gate.lock",
            ):
                self.assertEqual(self._eval(tool, {"Path": blocked})["decision"], "deny")

            for allowed in (
                ".worktrees/feat/api/main.py",
                ".worktrees/feat/AGENTS.md",
                "web/src/App.tsx",
            ):
                self.assertEqual(self._eval(tool, {"Path": allowed})["decision"], "allow")

        self.assertEqual(
            self._eval("read_file", {"Path": ".beads/config.yaml"})["decision"],
            "allow",
        )

    def test_blocks_git_push_to_main_and_bare_push_on_main(self) -> None:
        for cmd in (
            "git push origin main",
            "git push -f origin main",
            "git push origin HEAD:main",
            "git push --all",
            "git push --mirror",
        ):
            self.assertEqual(
                self._eval("run_command", {"CommandLine": cmd})["decision"], "deny"
            )

        self.assertEqual(
            self._eval(
                "run_command", {"CommandLine": "git push -u origin codex/feat"}
            )["decision"],
            "allow",
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            git_dir = Path(tmpdir) / ".git"
            git_dir.mkdir()
            (git_dir / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
            self.assertEqual(
                self._eval("run_command", {"CommandLine": "git push"}, cwd=tmpdir)[
                    "decision"
                ],
                "deny",
            )
            (git_dir / "HEAD").write_text(
                "ref: refs/heads/codex/feat\n", encoding="utf-8"
            )
            self.assertEqual(
                self._eval("run_command", {"CommandLine": "git push"}, cwd=tmpdir)[
                    "decision"
                ],
                "allow",
            )

    def test_blocks_live_instance_commands_including_make_targets(self) -> None:
        for cmd in (
            "docker compose up -d --build",
            "docker compose -f docker-compose.prod.yml down",
            "docker compose restart api",
            "make dev",
            "make stop",
            "make api",
            "uvicorn api.main:app --reload",
            "npm run dev",
            "vite --host 0.0.0.0",
        ):
            self.assertEqual(
                self._eval("run_command", {"CommandLine": cmd})["decision"],
                "deny",
                f"Expected deny for `{cmd}`",
            )

        for cmd in (
            "docker compose build api web",
            "docker compose config -q",
            "make check",
            "make test-hooks",
            "npm run typecheck",
            "npm run build",
            "npm run test:e2e",
            "bd ready",
        ):
            self.assertEqual(
                self._eval("run_command", {"CommandLine": cmd})["decision"],
                "allow",
                f"Expected allow for `{cmd}`",
            )

    def test_custom_policy_json_overrides(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            policy_file = Path(tmpdir) / "policy.json"
            policy_file.write_text(
                json.dumps(
                    {
                        "protected_branches": ["main", "production"],
                        "blocked_make_targets": ["serve"],
                        "extra_secret_names": ["vault.token"],
                        "extra_blocked_write_segments": [".private-state"],
                    }
                ),
                encoding="utf-8",
            )
            policy = pre_tool_guard.load_policy(policy_file)

        self.assertEqual(
            self._eval("read_file", {"Path": "vault.token"}, policy=policy)["decision"],
            "deny",
        )
        self.assertEqual(
            self._eval(
                "write_file", {"Path": ".private-state/db.json"}, policy=policy
            )["decision"],
            "deny",
        )
        self.assertEqual(
            self._eval(
                "run_command", {"CommandLine": "git push origin production"}, policy=policy
            )["decision"],
            "deny",
        )
        self.assertEqual(
            self._eval(
                "run_command", {"CommandLine": "make serve"}, policy=policy
            )["decision"],
            "deny",
        )


if __name__ == "__main__":
    unittest.main()
