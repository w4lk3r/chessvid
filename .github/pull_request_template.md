## What & why
<!-- Link the issue. One roadmap item or one bug per PR. -->

## Invariants checked (AGENTS.md)
- [ ] Board positions derive from chess.Board; illegal moves still fail loud
- [ ] Evals same-depth; cache key includes depth
- [ ] spoken/caption kept separate
- [ ] No secrets or personal paths; new config via env vars + README

## Verification
- [ ] `python tests/test_toolkit.py` passes (new tests added if behavior changed)
- [ ] Rendering change: frame extracted and inspected — describe it here
