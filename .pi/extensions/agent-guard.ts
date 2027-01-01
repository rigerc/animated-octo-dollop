import { spawnSync } from "node:child_process"
import { resolve } from "node:path"
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent"

type GuardResult = { allowed: boolean; reason?: string }

export default function agentGuard(pi: ExtensionAPI) {
  let repositoryRoot = ""
  let startupContext = ""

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
    const beads = spawnSync(process.env.PYTHON ?? "python3", [
      resolve(repositoryRoot, "scripts/beads_startup.py"),
      "--root", repositoryRoot,
    ], { cwd: repositoryRoot, encoding: "utf8" })
    const beadsContext = beads.error || beads.status !== 0
      ? "Beads startup detection failed. Tell the user the Beads state could not be determined; do not run bd init until the existing workspace has been diagnosed. " + (beads.stderr || beads.error?.message || "")
      : beads.stdout.trim() || beads.stderr.trim()
    const impeccable = spawnSync(process.env.PYTHON ?? "python3", [
      resolve(repositoryRoot, "scripts/impeccable_tooling.py"), "--status",
    ], { cwd: repositoryRoot, encoding: "utf8" })
    const designContext = impeccable.error || impeccable.status !== 0
      ? "Impeccable status check failed; do not assume it is installed. " + (impeccable.stderr || impeccable.error?.message || "")
      : impeccable.stdout.trim() || impeccable.stderr.trim()
    startupContext = [beadsContext, designContext].filter(Boolean).join("\n\n")
    if (startupContext && ctx.hasUI) ctx.ui.notify(startupContext, "warning")
  })

  pi.on("before_agent_start", (event) => {
    if (startupContext) {
      event.systemPromptOptions.appendSystemPrompt +=
        "\n\nShared startup status and required agent behavior:\n" + startupContext +
        "\nFollow AGENTS.md for Beads and Impeccable. Recommend Beads initialization when instructed and offer to run it only after explicit approval. For UI work, recommend Impeccable when missing; offer install only after approval. Never run setup or enable hooks automatically."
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
