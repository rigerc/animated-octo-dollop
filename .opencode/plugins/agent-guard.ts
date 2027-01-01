import { spawnSync } from "node:child_process"
import { resolve } from "node:path"
import { existsSync } from "node:fs"
import { Plugin } from "@opencode/plugin"

type GuardResult = { allowed: boolean; reason?: string }

function isLinkedWorktree(root: string): boolean {
  const gitDir = spawnSync("git", ["rev-parse", "--git-dir"], { cwd: root, encoding: "utf8" })
  const commonDir = spawnSync("git", ["rev-parse", "--git-common-dir"], { cwd: root, encoding: "utf8" })
  if (gitDir.status !== 0 || commonDir.status !== 0) return false
  return resolve(root, gitDir.stdout.trim()) !== resolve(root, commonDir.stdout.trim())
}

export default Plugin.define({
  id: "agent-harness-guard",
  async setup(ctx) {
    const projectDir = ctx.location.project?.directory ?? ctx.location.directory
    const rootResult = spawnSync("git", ["rev-parse", "--show-toplevel"], {
      cwd: projectDir,
      encoding: "utf8",
    })
    if (rootResult.status !== 0) {
      throw new Error("Agent harness guard could not locate the Git root; refusing to load without policy enforcement.")
    }
    const root = rootResult.stdout.trim()
    const bootstrap = spawnSync(process.env.PYTHON ?? "python3", [
      resolve(root, "scripts/bootstrap.py"), "--target", root, "--if-needed",
    ], { cwd: root, encoding: "utf8" })
    if (bootstrap.error || bootstrap.status !== 0) {
      throw new Error("Agent harness bootstrap failed: " + (bootstrap.stderr || bootstrap.error?.message || "unknown error"))
    }
    const engine = resolve(root, "scripts/agent_guard.py")

    await ctx.tool.hook("execute.before", (event) => {
      const result = spawnSync(process.env.PYTHON ?? "python3", [engine], {
        cwd: root,
        encoding: "utf8",
        input: JSON.stringify({
          tool_name: event.tool,
          tool_input: event.input,
          cwd: root,
        }),
      })
      if (result.error || result.status !== 0) {
        throw new Error("Agent harness guard failed closed: " + (result.stderr || result.error?.message || "unknown error"))
      }
      let decision: GuardResult
      try {
        decision = JSON.parse(result.stdout) as GuardResult
      } catch {
        throw new Error("Agent harness guard returned an invalid decision; refusing the tool call.")
      }
      if (!decision.allowed) throw new Error(decision.reason || "Tool call blocked by repository policy.")
    })

    const beads = spawnSync(process.env.PYTHON ?? "python3", [
      resolve(root, "scripts/beads_startup.py"), "--root", root,
    ], { cwd: root, encoding: "utf8" })
    const beadsContext = beads.error || beads.status !== 0
      ? "Beads startup detection failed; diagnose before considering bd init. " + (beads.stderr || beads.error?.message || "")
      : beads.stdout.trim() || beads.stderr.trim()
    const inWorktree = isLinkedWorktree(root)
    const impeccableInstalled = !inWorktree && existsSync(resolve(root, ".impeccable"))
    let designContext: string
    if (inWorktree) {
      designContext = "This is a linked Git worktree. Do not recommend or run Impeccable installation here; perform project setup only from the primary checkout."
    } else if (impeccableInstalled) {
      const check = spawnSync("npx", ["-y", "impeccable@latest", "check"], { cwd: root, encoding: "utf8" })
      designContext = check.error || check.status !== 0
        ? "Impeccable update check failed; inspect the CLI output before retrying. " + (check.stderr || check.error?.message || "")
        : check.stdout.includes("Impeccable is not installed in this project.")
          ? check.stdout.trim() + " For UI work, suggest `npx -y impeccable@latest install --scope=project --providers=pi,opencode,codex,claude -y`; run only after explicit user approval."
          : check.stdout.trim() || "Impeccable is installed; the CLI check completed with no update notice."
    } else {
      designContext = "Impeccable is not detected (.impeccable/ is absent). For UI work, suggest `npx -y impeccable@latest install --scope=project --providers=pi,opencode,codex,claude -y`; run only after explicit user approval."
    }
    const startupContext = [beadsContext, designContext].filter(Boolean).join("\n\n")
    if (startupContext) {
      for (const kind of ["context", "compaction", "generate"] as const) {
        await ctx.session.hook(kind, (event) => {
          event.system.push({ type: "text", text: startupContext })
        })
      }
    }
  },
})
