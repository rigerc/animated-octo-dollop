import { spawnSync } from "node:child_process"
import { resolve } from "node:path"
import { existsSync } from "node:fs"
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent"

type GuardResult = { allowed: boolean; reason?: string }

function isLinkedWorktree(root: string): boolean {
  const gitDir = spawnSync("git", ["rev-parse", "--git-dir"], { cwd: root, encoding: "utf8" })
  const commonDir = spawnSync("git", ["rev-parse", "--git-common-dir"], { cwd: root, encoding: "utf8" })
  if (gitDir.status !== 0 || commonDir.status !== 0) return false
  return resolve(root, gitDir.stdout.trim()) !== resolve(root, commonDir.stdout.trim())
}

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
    const inWorktree = isLinkedWorktree(repositoryRoot)
    const impeccableInstalled = !inWorktree && existsSync(resolve(repositoryRoot, ".impeccable"))
    let designContext: string
    if (inWorktree) {
      designContext = "This is a linked Git worktree. Do not recommend or run Impeccable installation here; perform project setup only from the primary checkout."
    } else if (impeccableInstalled) {
      const check = spawnSync("npx", ["-y", "impeccable@latest", "check"], { cwd: repositoryRoot, encoding: "utf8" })
      designContext = check.error || check.status !== 0
        ? "Impeccable update check failed; inspect the CLI output before retrying. " + (check.stderr || check.error?.message || "")
        : check.stdout.includes("Impeccable is not installed in this project.")
          ? check.stdout.trim() + " For UI work, suggest `npx -y impeccable@latest install --scope=project --providers=pi,opencode,codex,claude -y`; run only after explicit user approval."
          : check.stdout.trim() || "Impeccable is installed; the CLI check completed with no update notice."
    } else {
      designContext = "Impeccable is not detected (.impeccable/ is absent). For UI work, suggest `npx -y impeccable@latest install --scope=project --providers=pi,opencode,codex,claude -y`; run only after explicit user approval."
    }
    startupContext = [beadsContext, designContext].filter(Boolean).join("\n\n")
    if (startupContext && ctx.hasUI) ctx.ui.notify(startupContext, "warning")
  })

  pi.on("before_agent_start", (event) => {
    if (startupContext) {
      event.systemPromptOptions.appendSystemPrompt +=
        "\n\nShared startup status and required agent behavior:\n" + startupContext +
        "\nFollow AGENTS.md for Beads and Impeccable. Recommend Beads initialization when instructed and offer to run it only after explicit approval. For UI work, recommend Impeccable only from the primary checkout when missing; never recommend or run its installation from a linked worktree. Never run setup or enable hooks automatically."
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
