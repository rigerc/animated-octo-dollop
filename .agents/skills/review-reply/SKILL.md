---
name: review-reply
description: >-
  Step-by-step workflow for triaging unresolved PR review threads, fixing
  accepted findings with regression tests and quality gates, replying in-thread
  with commit hash and verification evidence, and resolving only after push.
---

# Review Reply Workflow

Use this skill whenever there are unresolved review comments on an open pull request or reviewer findings to address.

## Steps

1. **Read and triage every unresolved comment first**
   - Read the exact code in the active branch/worktree — never judge from memory.
   - Classify each item:
     - **Accepted bug / invariant violation / missing test:** fix in this branch.
     - **Already handled / factually incorrect:** collect file:line evidence.
     - **Ambiguous product, security, or scope decision:** do **not** guess and do **not** resolve automatically — escalate to a `decision` Bead (`bd create --type=decision`) linked to affected work (`bd dep add`) and report to the owner.

2. **Fix accepted items cleanly**
   - Make minimal, scoped fixes without unrelated refactoring.
   - Add regression tests (unit, hook, or Playwright E2E) for behavioral fixes.
   - Regenerate `api/openapi.json` if HTTP contracts changed.
   - Run all applicable quality gates (`.agents/skills/quality-gates/SKILL.md`).

3. **Commit and push (only when authorized)**
   - Commit with a clear message referencing the PR or Bead and push to the feature branch.
   - If commit/push authority is absent, leave review threads open and report the exact pending actions.

4. **Reply in the same review thread**
   - Include three concise items:
     1. What changed (or why it is already handled / declined),
     2. The commit hash,
     3. The exact verification command(s) run and their pass/fail outcome.

5. **Resolve only after posting the reply and pushing**
   - Never resolve a thread before pushing the fix and posting the reply.
   - Never auto-merge the PR.
