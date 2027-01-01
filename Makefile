SHELL := /bin/bash

PYTHON ?= $(shell [ -x ".venv/bin/python3" ] && echo ".venv/bin/python3" || echo python3)

.DEFAULT_GOAL := help
.PHONY: help check test-claude-guard test-agent-guard test-agent-guards test-scripts hygiene hooks beads-check worktree-manual impeccable-status impeccable-install impeccable-update impeccable-check impeccable-detect

help:
	@echo "Agent Harness Starter"
	@echo ""
	@echo "  make check         Run all harness tests and public-safety hygiene checks"
	@echo "  make test-claude-guard    Run Claude Code adapter tests"
	@echo "  make test-agent-guard     Run shared multi-agent policy and adapter tests"
	@echo "  make test-agent-guards    Run all native agent guard tests"
	@echo "  make test-scripts  Run starter script unit tests (bootstrap, post-merge, guards)"
	@echo "  make hygiene       Validate JSON, YAML frontmatter, rule includes, and privacy rules"
	@echo "  make hooks         Activate repo git hooks (post-merge Beads reminder)"
	@echo "  make beads-check   Print the post-merge Beads checklist for HEAD..origin/main"
	@echo "  make impeccable-status  Check local Impeccable setup (read-only)"
	@echo "  make impeccable-install Install Impeccable after user approval"
	@echo "  make impeccable-update  Update Impeccable after user approval"
	@echo "  make impeccable-check   Check for Impeccable updates"
	@echo "  make impeccable-detect TARGET=src/ Run deterministic UI checks"
	@echo "  make worktree-manual SLUG=my-feature  Manual Git fallback (prefer T3 Code New worktree)"

test-claude-guard:
	$(PYTHON) -m unittest discover -s tests -p 'test_claude_code_guard.py' -v

test-agent-guard:
	$(PYTHON) -m unittest discover -s tests -p 'test_agent_guard.py' -v

test-agent-guards: test-claude-guard test-agent-guard

test-scripts:
	$(PYTHON) -m unittest discover -s tests -p 'test_*.py' -v

hygiene:
	$(PYTHON) scripts/check_public_hygiene.py

check: test-agent-guards test-scripts hygiene

hooks:
	@git config core.hooksPath githooks
	@echo "Git hooks active (core.hooksPath=githooks): post-merge prints the Beads checklist"

beads-check:
	@git fetch origin main
	$(PYTHON) scripts/post_merge_beads.py --range HEAD..origin/main

worktree-manual:
	@test -n "$(SLUG)" || { echo "Usage: make worktree-manual SLUG=my-feature"; exit 1; }
	git worktree add -b codex/$(SLUG) ../$(notdir $(CURDIR))-$(SLUG) origin/main

impeccable-status:
	$(PYTHON) scripts/impeccable_tooling.py --status

impeccable-install:
	$(PYTHON) scripts/impeccable_tooling.py --install

impeccable-update:
	$(PYTHON) scripts/impeccable_tooling.py --update

impeccable-check:
	$(PYTHON) scripts/impeccable_tooling.py --check

impeccable-detect:
	@test -n "$(TARGET)" || { echo "Usage: make impeccable-detect TARGET=src/"; exit 1; }
	$(PYTHON) scripts/impeccable_tooling.py --detect "$(TARGET)"
