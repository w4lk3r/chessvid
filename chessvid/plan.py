"""Layer 3 — whole-video planning: a Plan is meta + an ordered segment list
bound to one game. This layer owns macro structure: segment order, continuity
(each segment starts where the previous ended, unless it declares its own FEN),
duration budgeting, validation, chapters, and final stitching."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field

import chess

from .board import SQUARE_RE, board_at_ply
from .render import LAYOUTS
from .segment import (ResolvedSegment, Segment, estimate_seconds, render_segments,
                      resolve_segment)

START_FEN = chess.STARTING_FEN


@dataclass
class Plan:
    meta: dict
    segments: list
    pgn: str = ""
    fen: str = ""  # starting position if no PGN / PGN fragment

    @classmethod
    def load(cls, path: str) -> "Plan":
        with open(path) as f:
            d = json.load(f)
        return cls(meta=d.get("meta", {}),
                   segments=[Segment.from_dict(s) for s in d.get("segments", [])],
                   pgn=d.get("pgn", ""), fen=d.get("fen", ""))

    def start_board(self) -> chess.Board:
        if self.fen:
            return chess.Board(self.fen)
        if self.pgn:
            board, _headers = board_at_ply(self.pgn, 0)
            return board
        return chess.Board()

    def resolve(self) -> tuple[list[ResolvedSegment], list[str]]:
        """Resolve every segment sequentially. Returns (resolved, warnings).
        A segment with its own `fen` restarts from there (branch / reset);
        if that differs from the running position it is flagged, not hidden."""
        warnings: list[str] = []
        board = self.start_board()
        resolved = []
        for i, seg in enumerate(self.segments):
            if seg.fen:
                declared = chess.Board(seg.fen)
                if declared.board_fen() != board.board_fen() or declared.turn != board.turn:
                    warnings.append(
                        f"segment {i+1} '{seg.title}' declares its own FEN, "
                        f"different from previous segment's end (branch/reset)")
                board = declared
            rs = resolve_segment(seg, board)  # raises on illegal move
            resolved.append(rs)
            board = rs.end_board
        return resolved, warnings

    def validate(self) -> dict:
        """Macro checks before spending render/TTS time."""
        errors, warnings = [], []
        language = self.meta.get("language", "zh")
        layout = self.meta.get("layout", "horizontal")
        if layout not in LAYOUTS:
            errors.append(f"unknown meta.layout {layout!r} (expected one of: {', '.join(sorted(LAYOUTS))})")
        try:
            resolved, cont_warnings = self.resolve()
            warnings += cont_warnings
        except ValueError as e:
            return {"ok": False, "errors": errors + [str(e)], "warnings": warnings,
                    "segments": len(self.segments), "est_seconds": 0}
        est = 0.0
        for i, rs in enumerate(resolved):
            seg = rs.seg
            secs = estimate_seconds(seg.spoken, language)
            est += secs + 0.9
            if not seg.title:
                errors.append(f"segment {i+1}: missing title")
            for h in seg.highlights:
                if not SQUARE_RE.match(str(h)):
                    errors.append(f"segment {i+1} '{seg.title}': invalid "
                                  f"highlight square {h!r}")
            for a in seg.arrows:
                if len(a) != 2 or not all(SQUARE_RE.match(str(x)) for x in a):
                    errors.append(f"segment {i+1} '{seg.title}': invalid "
                                  f"arrow {a!r} (expected [from, to] squares)")
            if seg.spoken and secs > 30:
                warnings.append(f"segment {i+1} '{seg.title}': narration ~{secs:.0f}s, "
                                f"consider splitting (one idea per segment)")
            if seg.spoken and secs < 6:
                warnings.append(f"segment {i+1} '{seg.title}': narration only ~{secs:.0f}s")
            if len(seg.caption) > 90:
                warnings.append(f"segment {i+1} '{seg.title}': caption {len(seg.caption)} "
                                f"chars, may overflow the panel")
            if len(rs.anim) > 12:
                warnings.append(f"segment {i+1} '{seg.title}': {len(rs.anim)} animated "
                                f"moves in one segment, board may move too fast")
        target = self.meta.get("target_seconds")
        if target and abs(est - target) > target * 0.25:
            warnings.append(f"estimated {est:.0f}s vs target {target}s (>25% off)")
        return {"ok": not errors, "errors": errors, "warnings": warnings,
                "segments": len(self.segments), "est_seconds": round(est, 1)}

    def render(self, out_mp4: str, workdir: str, **kwargs) -> list[dict]:
        resolved, _warnings = self.resolve()
        timeline = render_segments(
            resolved, out_mp4, workdir,
            kicker=self.meta.get("kicker", "国际象棋老师 · 局面讲解"),
            voice=self.meta.get("voice", "avocado_v2:MAI_03_zh_cn_033d776d"),
            language=self.meta.get("language", "zh"),
            teacher=self.meta.get("teacher", True),
            eval_bar=kwargs.pop("eval_bar", self.meta.get("eval_bar", False)),
            eval_depth=kwargs.pop("eval_depth", self.meta.get("eval_depth", 16)),
            layout=kwargs.pop("layout", self.meta.get("layout", "horizontal")),
            **kwargs)
        with open(os.path.join(workdir, "timeline.json"), "w") as f:
            json.dump(timeline, f, ensure_ascii=False, indent=2)
        with open(os.path.join(workdir, "chapters.txt"), "w") as f:
            f.write(chapters_text(timeline))
        return timeline


def chapters_text(timeline: list[dict]) -> str:
    lines = []
    for entry in timeline:
        s = int(entry["start"])
        lines.append(f"{s//60}:{s%60:02d} {entry['title']}")
    return "\n".join(lines) + "\n"
