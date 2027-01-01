---
description: Run the right quality gate based on what changed
---
Current working tree state:

!`git status --short`

!`git diff --name-only`

!`git diff --cached --name-only`

Consult `.agents/skills/quality-gates/SKILL.md` and run every gate matching the changed paths (or `make check`). Report pass/fail per gate with exact file:line references for any failure. Do not apply fixes unless asked.
