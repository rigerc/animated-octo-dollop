SHELL := /bin/bash

PYTHON ?= $(shell [ -x ".venv/bin/python3" ] && echo ".venv/bin/python3" || echo python3)

.DEFAULT_GOAL := help
.PHONY: help check test-claude-guard test-scripts hygiene hooks beads-check worktree-manual

help:
	@echo "Agent Harness Starter"
	@echo ""
	@echo "  make check         Run all harness tests and public-safety hygiene checks"
	@echo "  make test-claude-guard    Run Claude Code guard unit tests"
	@echo "  make test-scripts  Run starter script unit tests (bootstrap, post-merge, guards)"
	@echo "  make hygiene       Validate JSON, YAML frontmatter, rule includes, and privacy rules"
	@echo "  make hooks         Activate repo git hooks (post-merge Beads reminder)"
	@echo "  make beads-check   Print the post-merge Beads checklist for HEAD..origin/main"
	@echo "  make worktree-manual SLUG=my-feature  Manual Git fallback (prefer T3 Code New worktree)"

test-claude-guard:
	$(PYTHON) -m unittest discover -s tests -p 'test_claude_code_guard.py' -v

test-scripts:
	$(PYTHON) -m unittest discover -s tests -p 'test_*.py' -v

hygiene:
	$(PYTHON) scripts/check_public_hygiene.py

check: test-claude-guard test-scripts hygiene

hooks:
	@git config core.hooksPath githooks
	@echo "Git hooks active (core.hooksPath=githooks): post-merge prints the Beads checklist"

beads-check:
	@git fetch origin main
	$(PYTHON) scripts/post_merge_beads.py --range HEAD..origin/main

worktree-manual:
	@test -n "$(SLUG)" || { echo "Usage: make worktree-manual SLUG=my-feature"; exit 1; }
	git worktree add -b codex/$(SLUG) ../$(notdir $(CURDIR))-$(SLUG) origin/main
