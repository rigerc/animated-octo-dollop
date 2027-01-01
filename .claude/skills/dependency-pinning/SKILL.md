---
name: dependency-pinning
description: Keep Python, JavaScript, and container dependencies reproducible and audited.
---

# Dependency pinning

- Pin Python dependencies exactly with == and a constraints file.
- Use --save-exact, lockfiles, and npm ci for Node projects.
- Do not use floating Docker tags such as :latest.
- Avoid opportunistic upgrades and justify every new dependency.
- Run pip-audit, npm audit, and relevant static security checks when dependency or security-sensitive files change.
