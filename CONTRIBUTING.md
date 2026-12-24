# Contributing

Humans and AI agents are equally welcome. Read [AGENTS.md](AGENTS.md) first —
it contains the invariants and review checklist that apply to everyone.

1. Pick an issue (label `agent-friendly` = self-contained) or open one
   describing the change before writing lots of code.
2. Fork, branch, keep the PR scoped to one item.
3. Run `.venv/bin/python tests/test_toolkit.py`; add tests for new behavior.
   For rendering changes, extract a frame and describe what you verified.
4. Update README/docs when CLI flags, JSON fields, or env vars change.
5. Open the PR linking the issue. Agent reviewers: use the checklist in
   AGENTS.md and say which items you actually checked.

By contributing you agree your work is licensed under the MIT License.
