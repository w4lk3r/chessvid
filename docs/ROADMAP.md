# Roadmap

Sized for contributors — `S` ≈ an evening, `M` ≈ a weekend, `L` ≈ a project.
Issues labelled `agent-friendly` mirror this list and are self-contained.

## Next

- [x] **Vertical 9:16 layout** (M) — board top, caption/teacher below;
      Facebook/YouTube Shorts/Reels. Reuse segment data unchanged.
- [ ] **Engine best-move arrow** (S) — optional second arrow (different
      color) showing Stockfish's best move vs the played move, with eval
      delta in the notation chip. `EvalScore.bestmove` already captured.
- [ ] **TTS adapters** (S each) — edge-tts, Piper, OpenAI, ElevenLabs as
      documented `CHESSVID_TTS_CMD` recipes or small wrapper scripts.
- [ ] **Eval-swing report** (S) — `chessvid analyze game.pgn` → per-ply
      evals + biggest swings; the raw material for automatic planning.
- [ ] **Automatic segment planning** (L) — PGN + engine swings + sacrifice
      detection → draft Plan JSON with question/reveal structure; human/AI
      then writes narration. Never invents biographical facts.

## Later

- [ ] Word/sentence-level caption highlighting synced to narration (M)
- [ ] Parallel segment rendering + render cache keyed by segment hash (M)
- [ ] Themes & piece sets (SVG pieces, board colors, dark mode) (M)
- [ ] Web studio: paste PGN, edit segments, preview frames in browser (L)
- [ ] Interactive companion page from timeline.json (click caption → seek,
      board sync, ask-about-this-move context) (L)
- [ ] Multi-language narration packs (EN first) with per-language
      spoken-text conventions (M)
- [ ] Opening/endgame title cards, player cards, chapter thumbnails (S)

## Non-goals

- AI-generated board imagery (violates invariant #1)
- A general video editor; chessvid stays chess-specific and data-driven
- Hosting/accounts; it is a local toolkit
