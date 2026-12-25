# chessvid — chess explainer video toolkit

Turn a chess game into explainer media at three granularities, from one
codebase. The board is **always program-rendered** from the exact game score —
AI models write scripts and narration, they never draw the board, so a piece
can never end up on the wrong square.

![12.Nd5!! with eval bar](docs/assets/nd5-eval.gif)

*GM Shawn Rodrigue-Lemieux's positional sacrifice 12.Nd5!! — the eval bar
(Stockfish, depth 18) reads +0.7 before, +0.3 after: the sacrifice "costs"
0.4 pawns of evaluation and White stays better. That story is the product.*

**[中文说明](README.zh-CN.md)** · [Architecture](docs/ARCHITECTURE.md) ·
[Roadmap](docs/ROADMAP.md) · [Contributing](CONTRIBUTING.md) ·
[For AI agents](AGENTS.md)

## The three layers

```
Layer 3  Plan     Whole-video planning: segment order, continuity checks,
                  duration budget, chapters, final stitch     chessvid/plan.py
Layer 2  Segment  One explained segment: board animation + title / notation /
                  caption + narration + teacher avatar        chessvid/segment.py
Layer 1  Clip     Finest grain: a few moves as GIF/MP4 board animation
                                                               chessvid/clip.py
Layer 0  Board    Position & move resolution (UCI/SAN/PGN/FEN, illegal moves
                  fail loud) + frame rendering + Stockfish eval
                  chessvid/board.py · render.py · eval.py
```

Each layer is usable on its own; upper layers reuse lower ones.

## Quick start

Requirements: Python ≥ 3.10, `ffmpeg`, Pillow, python-chess. Optional:
Stockfish (eval bar), a TTS backend (narration; `--silent` works without),
a CJK font + DejaVu Sans (chess glyphs) — see *Fonts* below.

```bash
git clone https://github.com/w4lk3r/chessvid.git
cd chessvid
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt

# Layer 1 — a few moves from a PGN as a GIF (puzzle posts, chat replies)
./chessvid.sh clip --pgn examples/rodrigue.pgn --from-ply 22 --to-ply 26 \
  --label "12.Nd5!! exd5 13.exd5+ Ne5" --highlights d5 --arrows c3d5 \
  --eval-bar --out nd5.gif

# Layer 1 — from FEN + moves (UCI or SAN) as MP4
./chessvid.sh clip --fen "<FEN>" --moves "e1e6 f7e6 c4e6" --out clip.mp4

# Layer 2 — one narrated explainer segment from a JSON spec
./chessvid.sh segment examples/nd5-segment.json --eval-bar --out segment.mp4
./chessvid.sh segment examples/nd5-segment.json --silent --out segment.mp4
./chessvid.sh segment examples/nd5-segment.json --silent --eval-bar --layout vertical --out short.mp4

# Layer 3 — validate a whole-game plan, then render it (16:9 or 9:16 vertical)
./chessvid.sh validate examples/rodrigue-plan.json
./chessvid.sh plan examples/rodrigue-plan.json --eval-bar --out full.mp4
./chessvid.sh plan examples/rodrigue-plan.json --eval-bar --layout vertical --out full-vertical.mp4
```

`pip install .` also works and provides a `chessvid` console command.

## Data formats

**Segment** — one idea per segment:

```json
{
  "title": "12.Nd5!! 弃马",
  "notation": "12.Nd5!! exd5 13.exd5+ Ne5",
  "spoken": "第十二步，马跳 d 五！……",
  "caption": "12.Nd5!! exd5 13.exd5+ Ne5。位置性弃子……",
  "moves": ["c3d5", "e6d5", "e4d5", "c6e5"],
  "highlights": ["d5"],
  "arrows": [["c3", "d5"]]
}
```

- `spoken` is for the **ear**: coordinates spelled out for TTS
  (d5 → "d 五"), ~80–110 CJK chars ≈ 18–22 s of narration.
- `caption` is for the **eye**: notation kept verbatim, shorter than `spoken`.
  They are deliberately separate fields — do not merge them.
- `moves` accepts UCI or SAN; castling is `O-O` (king and rook slide together).
- Optional `fen` restarts a segment from a declared position (branch/reset);
  the validator warns when it differs from the previous segment's end.

**Plan** — `meta` (title / language / voice / target duration / `eval_bar` /
`layout`: `"horizontal"` 1280×720 or `"vertical"` 1080×1920) + `pgn` or `fen` +
an ordered `segments` list. The validator checks illegal moves, segment
continuity, narration length, caption overflow, too many animated moves per
segment, and total duration vs target — before any rendering or TTS spend.
Rendering emits MP4 + `timeline.json` + `chapters.txt`. See
[examples/rodrigue-plan.json](examples/rodrigue-plan.json) for a complete
14-segment, 4½-minute game.

## Eval bar

`--eval-bar` works on all three layers (or `"eval_bar": true` in plan meta).
Design rules, learned the hard way:

- **Same depth for every position in one video** (`--eval-depth`, default 16).
  Comparing numbers from different depths is how eval bars lie.
- Bar length uses the **Lichess win-probability mapping**, not raw centipawns.
- Scores are cached by FEN+depth; re-renders are free.
- Mate and checkmate get `M3` / `-M2` / `1-0` labels and a full bar.
- Stockfish is found via `$CHESSVID_STOCKFISH`, `PATH`, or common install
  locations.

## Find turning points before planning a video

```bash
./chessvid.sh analyze examples/rodrigue.pgn
./chessvid.sh analyze examples/rodrigue.pgn --eval-depth 16 --json > swings.json
```

The summary lists the five largest nonzero swings, blunders and possible
sacrifices in the first game's main line. Stockfish evaluates the starting
position and every ply at one depth (default 16). Reuse `eval-cache.json` in
the current directory or pass `--workdir DIR` to keep a separate cache.

With `--json`, the three lists contain one-based ply numbers into `plies`.
Each row gives the numbered move, UCI, White's scores before and after,
the signed change in White's win probability (`white_change_pp`) and the
mover's loss (`loss_pp`), both in percentage points. A loss of at least
10 points counts as a blunder. The ranking can change with engine and depth.

A sacrifice candidate is a move offering a knight, bishop, rook or queen
to a cheaper legal capture, after subtracting material won on the move.
This can flag a declined offer or a hanging piece. Check the continuation
before narrating intent or soundness.

## Narration (TTS)

TTS is pluggable. Set a command template; narration text arrives on stdin:

```bash
export CHESSVID_TTS_CMD="my-tts --voice {voice} --lang {language} --out {output}"
```

Placeholders: `{voice}`, `{language}`, `{speed}`, `{output}`. Without a
backend, render with `--silent` (durations estimated from text length).
Contributions of ready-made adapters (edge-tts, ElevenLabs, OpenAI, Piper…)
are very welcome — see [ROADMAP](docs/ROADMAP.md).

## Fonts

Board pieces use DejaVu Sans chess glyphs; captions use a CJK font
(Noto Sans CJK by default). Override paths with `CHESSVID_FONT_CJK`,
`CHESSVID_FONT_CJK_BOLD`, `CHESSVID_FONT_PIECES`.

## Why program-rendered?

AI video models cannot draw a chess board reliably — pieces appear, vanish,
and drift. Here every frame is drawn by code from a `chess.Board`, moves are
legality-checked by python-chess, and an illegal move **fails the build**
instead of silently producing a wrong position. (Day one, the validator
caught a wrong-rook move, 29...Rf8, in our own hand-written example video —
see [ARCHITECTURE](docs/ARCHITECTURE.md).)

## Contributing — humans and AI agents welcome

This project is explicitly built for collaboration with AI agents as well as
people. Start with [AGENTS.md](AGENTS.md) (invariants, review checklist,
where help is needed) and [ROADMAP.md](docs/ROADMAP.md) (sized, agent-friendly
tasks). Issues labelled `agent-friendly` are scoped so an agent can pick one
up cold. PRs that keep the invariants and pass tests get merged.

```bash
.venv/bin/python tests/test_toolkit.py   # 8 tests, no pytest needed
```

## License

MIT — see [LICENSE](LICENSE).
