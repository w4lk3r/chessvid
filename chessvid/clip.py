"""Layer 1 — finest granularity: a few moves as a GIF / MP4 board animation.
No narration, no captions required. Use for puzzles, social posts, chat replies."""
from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass

import chess
from PIL import Image, ImageDraw

from .board import AnimMove, apply_anim_to_dict, dict_from_board, resolve_moves, sq_xy
from .render import (DEFAULT_THEME, DEJA, cell_center, draw_piece, font,
                     render_board_only)


@dataclass
class FrameState:
    board_dict: dict
    moving: list  # [(piece, frm, to, progress)]
    step: int = 0          # moves completed (eval index when not animating)
    anim_step: int = -1    # move index being animated, -1 = holding
    anim_prog: float = 0.0


def ease(t: float) -> float:
    return t * t * (3 - 2 * t)


def draw_moving(img, origin, sq, moving, theme=DEFAULT_THEME, highlights=()):
    """Repaint origin/destination squares, then draw sliding pieces.
    Highlights, coordinate labels, and the board border on repainted squares
    are redrawn so they don't blink out during the slide."""
    d = ImageDraw.Draw(img)
    hl = set(highlights)
    for piece, frm, to, prog in moving:
        for s in (frm, to):
            f, r = sq_xy(s)
            x, y = origin[0] + f * sq, origin[1] + (7 - r) * sq
            d.rectangle([x, y, x + sq - 1, y + sq - 1],
                        fill=theme.light if (f + r) % 2 else theme.dark)
            if s in hl:
                if img.mode == "RGBA":
                    ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
                    ImageDraw.Draw(ov).rectangle(
                        [x, y, x + sq - 1, y + sq - 1], fill=theme.highlight)
                    img.alpha_composite(ov)
                    d = ImageDraw.Draw(img)
                d.rectangle([x + 2, y + 2, x + sq - 3, y + sq - 3],
                            outline=theme.accent, width=4)
            cf = font(DEJA, max(13, sq // 5))
            if r == 0:
                d.text((x + sq - sq // 5, y + sq - sq // 4),
                       "abcdefgh"[f], font=cf, fill=(90, 90, 90))
            if f == 0:
                d.text((x + 5, y + 4), str(r + 1), font=cf, fill=(90, 90, 90))
            bx0, by0 = origin
            bx1, by1 = origin[0] + sq * 8 - 1, origin[1] + sq * 8 - 1
            if x == bx0:
                d.line([bx0, y, bx0, y + sq - 1], fill=(90, 110, 80), width=3)
            if x + sq - 1 == bx1:
                d.line([bx1, y, bx1, y + sq - 1], fill=(90, 110, 80), width=3)
            if y == by0:
                d.line([x, by0, x + sq - 1, by0], fill=(90, 110, 80), width=3)
            if y + sq - 1 == by1:
                d.line([x, by1, x + sq - 1, by1], fill=(90, 110, 80), width=3)
    for piece, frm, to, prog in moving:
        x1, y1 = cell_center(origin, sq, *sq_xy(frm))
        x2, y2 = cell_center(origin, sq, *sq_xy(to))
        e = ease(prog)
        draw_piece(d, piece, x1 + (x2 - x1) * e, y1 + (y2 - y1) * e, sq)


def moving_pieces(board_dict: dict, mv: AnimMove, prog: float) -> list:
    piece = board_dict[sq_xy(mv.frm)]
    if mv.promotion and prog > 0.85:
        piece = mv.promotion.upper() if piece.isupper() else mv.promotion
    out = [(piece, mv.frm, mv.to, prog)]
    if mv.rook_move:
        out.append((board_dict[sq_xy(mv.rook_move[0])], mv.rook_move[0], mv.rook_move[1], prog))
    return out


def iter_clip_frames(start: chess.Board, anim: list[AnimMove], fps: int = 12,
                     move_seconds: float = 0.7, hold_start: float = 0.8,
                     hold_between: float = 0.35, hold_end: float = 1.2):
    board_dict = dict_from_board(start)
    for _ in range(max(1, int(hold_start * fps))):
        yield FrameState(board_dict, [])
    for k, mv in enumerate(anim):
        n = max(2, int(move_seconds * fps))
        for i in range(n):
            prog = (i + 1) / n
            yield FrameState(board_dict, moving_pieces(board_dict, mv, prog),
                             step=k, anim_step=k, anim_prog=prog)
        board_dict = apply_anim_to_dict(board_dict, mv)
        for _ in range(max(1, int(hold_between * fps))):
            yield FrameState(board_dict, [], step=k + 1)
    for _ in range(max(1, int(hold_end * fps))):
        yield FrameState(board_dict, [], step=len(anim))


def render_clip(start: chess.Board, move_strs: list[str], out_path: str,
                fps: int | None = None, size: int = 720, label: str = "",
                highlights=(), arrows=(), move_seconds: float = 0.7,
                hold_start: float = 0.8, hold_end: float = 1.2,
                eval_bar: bool = False, eval_depth: int = 16,
                eval_cache: str | None = None) -> dict:
    """Render a board-only animation. Format by extension: .gif / .mp4 / .webp / .png
    (.png = final position still). Returns {path, frames, seconds, sans}."""
    anim, _final = resolve_moves(start, move_strs)
    scores = None
    if eval_bar:
        from .eval import Evaluator
        boards, work = [start.copy()], start.copy()
        for mv in anim:
            work.push_uci(mv.uci)
            boards.append(work.copy())
        with Evaluator(depth=eval_depth, cache_path=eval_cache) as ev:
            scores = ev.evaluate_positions(boards)
    is_gif = out_path.lower().endswith((".gif", ".webp"))
    fps = fps or (12 if is_gif else 24)
    sq = size // 8
    frames = []
    states = list(iter_clip_frames(start, anim, fps, move_seconds, hold_start,
                                   hold_end=hold_end))
    bar_w = 44 if eval_bar else 0
    for idx, st in enumerate(states):
        last = idx == len(states) - 1
        eval_arg = None
        if scores is not None:
            if st.anim_step >= 0:
                a, b = scores[st.anim_step], scores[st.anim_step + 1]
                frac = a.win_prob + (b.win_prob - a.win_prob) * ease(st.anim_prog)
                eval_arg = (frac, b.label if st.anim_prog > 0.5 else a.label)
            else:
                eval_arg = scores[min(st.step, len(scores) - 1)]
        img = render_board_only(st.board_dict, size=size, highlights=highlights,
                                arrows=arrows if last or not st.moving else (),
                                label=label, eval_score=eval_arg)
        if st.moving:
            draw_moving(img, (bar_w, 0), sq, st.moving, highlights=highlights)
        frames.append(img.convert("RGB"))
    if out_path.lower().endswith(".png"):
        frames[-1].save(out_path)
    elif is_gif:
        frames[0].save(out_path, save_all=True, append_images=frames[1:],
                       duration=int(1000 / fps), loop=0, optimize=True)
    else:
        if not shutil.which("ffmpeg"):
            raise RuntimeError(
                "ffmpeg not found on PATH. Install ffmpeg "
                "(e.g. `apt install ffmpeg` / `brew install ffmpeg`) and retry.")
        h = frames[0].height
        proc = subprocess.Popen(
            ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
             "-s", f"{frames[0].width}x{h}", "-r", str(fps), "-i", "-",
             "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", out_path],
            stdin=subprocess.PIPE)
        for fr in frames:
            proc.stdin.write(fr.tobytes())
        proc.stdin.close()
        proc.wait()
        if proc.returncode != 0:
            raise RuntimeError(f"ffmpeg failed rendering {out_path}")
    result = {"path": out_path, "frames": len(frames),
              "seconds": round(len(frames) / fps, 2), "sans": [m.san for m in anim]}
    if scores is not None:
        result["evals"] = [s.label for s in scores]
        result["eval_depth"] = eval_depth
    return result
