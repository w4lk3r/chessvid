# Architecture

## Pipeline

```
PGN / FEN ──► board.py ──► AnimMove list ──► clip.py ──► GIF/MP4      (Layer 1)
                              │
Segment JSON ─────────────────┴──► segment.py ──► narrated MP4        (Layer 2)
                              │        ▲ TTS (pluggable) · eval.py (Stockfish)
Plan JSON (meta+PGN+segments) ──► plan.py: validate ──► stitch ──► MP4
                                  + timeline.json + chapters.txt      (Layer 3)
```

Rendering is offline frame synthesis, not screen recording and not AI video:
each frame is a PIL image drawn from a `chess.Board` dict, piped as rawvideo
into ffmpeg (libx264). Narration is synthesized per segment, measured, and
the segment duration is `0.35s + audio + 0.55s`; move animations are spread
across that window so board, captions, and voice stay in sync. The teacher
avatar's mouth follows narration loudness per frame.

## Key decisions

- **Program-rendered board.** AI video models misplace pieces. Deterministic
  rendering makes position correctness a compile-time property.
- **Legality as a build error.** Hand-written coordinate moves are
  error-prone: our first full-game video moved the f6 rook to f8 on
  29...Rf8, through its own f7 pawn. The final position was right, ~19 s of
  intermediate position was wrong, and nobody noticed until the Plan
  validator (python-chess) rejected it. Hence invariant #2 in AGENTS.md.
- **Segment as data.** A segment is 7 JSON fields (title, notation, spoken,
  caption, moves, highlights, arrows). The same data drives video, and can
  drive an interactive board/transcript/Q&A context later.
- **Spoken vs caption split.** Ears can't parse "12.Nd5!!"; eyes want it.
  Two fields, written separately.
- **Same-depth evals + win-probability bar.** See README "Eval bar".
- **Pluggable backends.** TTS via `$CHESSVID_TTS_CMD`, Stockfish via
  `$CHESSVID_STOCKFISH`, fonts via `$CHESSVID_FONT_*`. No vendor lock-in,
  no credentials in the repo.

## Timing model

- Clip: hold_start → (move 0.7 s + hold 0.35 s) × n → hold_end. GIF at
  12 fps (identical hold frames merge), MP4 at 24 fps.
- Segment/Plan: 24 fps; move k animates in a 0.75 s window spread evenly
  over the narration; arrows appear only on the segment's final position
  (they describe the resulting position, and would float from empty squares
  earlier); eval bar interpolates win-probability during each move.

## Known limitations

See ROADMAP.md. Headlines: 16:9 + square layouts only; avatar mouth is
volume-driven, not lip-sync; captions are whole-segment; single-process
rendering (~1 min render per ~2 min of video); plan authoring is manual/AI.
