import { spawnSync } from "node:child_process"
import { resolve } from "node:path"
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent"

type GuardResult = { allowed: boolean; reason?: string }

export default function agentGuard(pi: ExtensionAPI) {
  let repositoryRoot = ""
  let beadsContext = ""

  pi.on("session_start", async (_event, ctx) => {
    const root = spawnSync("git", ["rev-parse", "--show-toplevel"], {
      cwd: ctx.cwd,
      encoding: "utf8",
    })
    if (root.status !== 0) {
      throw new Error("Agent harness guard could not locate the Git root; refusing to start without policy enforcement.")
    }
    repositoryRoot = root.stdout.trim()
    const bootstrap = spawnSync(process.env.PYTHON ?? "python3", [
      resolve(repositoryRoot, "scripts/bootstrap.py"),
      "--target", repositoryRoot, "--if-needed",
    ], { cwd: repositoryRoot, encoding: "utf8" })
    if (bootstrap.error || bootstrap.status !== 0) {
      throw new Error("Agent harness bootstrap failed: " + (bootstrap.stderr || bootstrap.error?.message || "unknown error"))
    }
    const prime = spawnSync("bd", ["prime"], { cwd: repositoryRoot, encoding: "utf8" })
    beadsContext = prime.status === 0
      ? prime.stdout.trim()
      : "Beads context could not be loaded. Verify that bd is installed and the shared workspace is initialized."
    if (prime.status !== 0 && ctx.hasUI) {
      ctx.ui.notify("Beads context could not be loaded. Check that bd is installed and the shared workspace is initialized.", "warning")
    }
  })

  pi.on("before_agent_start", (event) => {
    if (beadsContext) {
      event.systemPromptOptions.appendSystemPrompt +=
        "\n\nBeads task context (shared across local Git worktrees):\n" + beadsContext
    }
  })

  pi.on("tool_call", async (event, ctx) => {
    if (!repositoryRoot) {
      const root = spawnSync("git", ["rev-parse", "--show-toplevel"], {
        cwd: ctx.cwd,
        encoding: "utf8",
      })
      if (root.status !== 0) return { block: true, reason: "Agent harness guard cannot locate the Git root; blocked for safety." }
      repositoryRoot = root.stdout.trim()
    }

    const engine = resolve(repositoryRoot, "scripts/agent_guard.py")
    const result = spawnSync(process.env.PYTHON ?? "python3", [engine], {
      cwd: repositoryRoot,
      encoding: "utf8",
      input: JSON.stringify({
        tool_name: event.toolName,
        tool_input: event.input,
        cwd: ctx.cwd,
      }),
    })
    if (result.error || result.status !== 0) {
      return { block: true, reason: "Agent harness guard failed closed: " + (result.stderr || result.error?.message || "unknown error") }
    }
    try {
      const decision = JSON.parse(result.stdout) as GuardResult
      if (!decision.allowed) return { block: true, reason: decision.reason || "Tool call blocked by repository policy." }
    } catch {
      return { block: true, reason: "Agent harness guard returned an invalid decision; blocked for safety." }
    }
  })
}
