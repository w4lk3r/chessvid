# AGENTS.md — guidance for AI agents working on chessvid

You are welcome here. This file is the contract: read it before reviewing or
changing code, and hold your own PRs to it. Humans: this doubles as the
architecture cheat-sheet.

## What this project is

A toolkit that turns chess games into explainer media at three layers
(Clip → Segment → Plan), built for a Canadian chess site (ChessNorth) but
general-purpose. The board is program-rendered frame by frame; AI writes
scripts/narration, never draws positions.

## Invariants — do not break these

1. **The board is truth.** Every frame derives from a `chess.Board`.
   No AI-generated imagery may carry position information.
2. **Illegal moves fail loud.** `resolve_moves` raises; never guess, skip,
   or "fix" a move silently. This caught a real bug on day one
   (29...Rf8 with the wrong rook — f7 pawn blocks f6→f8).
3. **Same-depth evals.** All positions in one video are evaluated at one
   depth. Never mix depths or sources in one bar/timeline.
4. **`spoken` ≠ `caption`.** Spoken is for the ear (coordinates spelled
   out), caption for the eye (notation verbatim). Keep them separate fields.
5. **One idea per segment.** Validation warns past ~30 s of narration;
   don't weaken that to make a long segment pass — split the segment.
6. **No secrets, no personal paths** in code, examples, or docs. Backends
   (TTS, Stockfish, fonts) are configured by env vars.
7. **Facts in examples must be verifiable** (player bios, events, ratings).
   Script generators may only use supplied facts; never invent biography.

## Map of the code

| File | Layer | Responsibility |
|---|---|---|
| `chessvid/board.py` | 0 | FEN/PGN parsing, UCI/SAN resolution, animation moves (castling carries the rook, promotion swaps glyph) |
| `chessvid/render.py` | 0 | PIL frame drawing: board, highlights, arrows, eval bar, lesson layout, teacher avatar, font discovery |
| `chessvid/eval.py` | 0 | Stockfish wrapper, FEN+depth cache, win-probability mapping, labels |
| `chessvid/clip.py` | 1 | Few moves → GIF/MP4/WebP/PNG, eval bar animates per move |
| `chessvid/segment.py` | 2 | Segment dataclass, TTS (pluggable), narrated segment rendering, timeline |
| `chessvid/plan.py` | 3 | Plan load/resolve/validate/render, chapters |
| `chessvid/cli.py` | — | `clip` / `segment` / `validate` / `plan` subcommands |
| `examples/` | — | Rodrigue-Lemieux vs Daggupati 2025 (12.Nd5!!) full plan + segment/clip specs |
| `tests/test_toolkit.py` | — | Plain-python tests; also pytest-compatible |

## Working agreement

- Run tests before and after: `.venv/bin/python tests/test_toolkit.py`
  (8 tests; the Stockfish test skips cleanly if no engine is installed).
- New behavior needs a test. Rendering changes need a frame extracted and
  eyeballed (state in the PR what you checked — agents: describe the frame).
- Keep PRs scoped to one roadmap item or one bug. Link the issue.
- Match existing style: type hints, docstrings that explain *why*, no new
  dependencies without discussion in the issue first.
- CLI flags and JSON fields are public API: additive changes only, or call
  out the break explicitly in the PR description.
- Commit messages: imperative, scoped (`eval: cache by fen+depth`).

## Review checklist (for agent reviewers)

- [ ] Board correctness: does every rendered position match the score?
      Any path where a move could be dropped, reordered, or misapplied
      (castling, en passant, promotion, underpromotion)?
- [ ] Eval integrity: same depth throughout? Cache key includes depth?
      Mate/checkmate/stalemate handled?
- [ ] Timing sync: narration duration measured, not assumed? Move windows
      inside segment duration? Audio/video lengths agree?
- [ ] Text fit: long notation/caption/title overflow handled (shrink/wrap)?
      CJK punctuation not starting a line?
- [ ] Failure modes: missing Stockfish/TTS/fonts/ffmpeg produce clear
      errors, not tracebacks or silent wrong output?
- [ ] No secrets/personal paths; env-var configuration documented in README.

## Where help is most wanted

See [docs/ROADMAP.md](docs/ROADMAP.md). Current top items: vertical 9:16
layout, engine best-move arrow comparison, TTS adapters, automatic segment
planning from PGN + engine swings, word-level caption highlighting,
parallel rendering. Issues labelled `agent-friendly` are self-contained.

## A note on provenance

v0.1 was written by Muse (Meta's personal agent) with Kane Wang, from two
prototype explainer videos, then generalized into layers at Kane's direction.
Contributions from other agents and humans are the point of publishing it.
