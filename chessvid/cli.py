"""chessvid CLI — three layers, one entry point.

  Layer 1 (clip):    chessvid clip --fen <FEN> --moves "c3d5 e6d5" --out nd5.gif
                     chessvid clip --pgn game.pgn --from-ply 22 --to-ply 25 --out nd5.mp4
  Layer 2 (segment): chessvid segment seg.json --out seg.mp4 [--silent]
  Layer 3 (plan):    chessvid validate plan.json
                     chessvid plan plan.json --out full.mp4 [--silent] [--audio-dir DIR]
"""
from __future__ import annotations

import argparse
import json
import re
import os
import sys

import chess
import chess.engine

from .analyze import analyze_pgn, summary
from .board import board_at_ply, pgn_sans
from .clip import render_clip
from .plan import Plan
from .segment import Segment, render_segments, resolve_segment


def _split(s: str) -> list[str]:
    return [x for x in (s or "").replace(",", " ").split() if x]


def cmd_analyze(args) -> int:
    cache_path = os.path.join(args.workdir, "eval-cache.json")
    try:
        if os.path.exists(cache_path) and os.path.samefile(args.pgn, cache_path):
            raise ValueError("PGN and evaluation cache must be different files")
        with open(args.pgn, encoding="utf-8-sig") as f:
            text = f.read()
        report = analyze_pgn(text, depth=args.eval_depth, cache_path=cache_path)
    except (ValueError, OSError, RuntimeError, chess.engine.EngineError) as exc:
        print(f"analyze: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2) if args.json else summary(report))
    return 0


def cmd_clip(args) -> int:
    if args.pgn:
        if args.to_ply is None:
            raise SystemExit("clip --pgn requires --to-ply "
                             "(refusing to guess the move range)")
        pgn_text = open(args.pgn).read()
        sans = pgn_sans(pgn_text)
        if not (0 <= args.from_ply < args.to_ply <= len(sans)):
            raise SystemExit(
                f"ply range {args.from_ply}..{args.to_ply} out of range "
                f"for a {len(sans)}-ply game (need 0 <= from < to <= {len(sans)})")
        board, _ = board_at_ply(pgn_text, args.from_ply)
        moves = sans[args.from_ply:args.to_ply]
    else:
        board = chess.Board(args.fen) if args.fen else chess.Board()
        moves = _split(args.moves)
    arrows = []
    for a in _split(args.arrows):
        if not re.fullmatch(r"[a-h][1-8][a-h][1-8]", a):
            raise SystemExit(f"malformed arrow {a!r}: expected e.g. 'c3d5'")
        arrows.append((a[:2], a[2:]))
    highlights = _split(args.highlights)
    for h in highlights:
        if not re.fullmatch(r"[a-h][1-8]", h):
            raise SystemExit(f"malformed highlight square {h!r}: expected e.g. 'd5'")
    result = render_clip(board, moves, args.out, fps=args.fps, size=args.size,
                         label=args.label, highlights=highlights,
                         arrows=arrows, move_seconds=args.move_seconds,
                         eval_bar=args.eval_bar, eval_depth=args.eval_depth)
    print(json.dumps(result, ensure_ascii=False))
    return 0


def cmd_segment(args) -> int:
    spec = json.load(open(args.spec))
    seg = Segment.from_dict(spec)
    board = chess.Board(seg.fen or spec.get("fen") or chess.STARTING_FEN)
    rs = resolve_segment(seg, board)
    workdir = args.workdir or (os.path.splitext(args.out)[0] + "_work")
    timeline = render_segments([rs], args.out, workdir, use_tts=not args.silent,
                               teacher=not args.no_teacher,
                               eval_bar=args.eval_bar, eval_depth=args.eval_depth,
                               layout=args.layout)
    print(json.dumps({"path": args.out, "layout": args.layout,
                      "timeline": timeline}, ensure_ascii=False))
    return 0


def cmd_validate(args) -> int:
    report = Plan.load(args.plan).validate()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


def cmd_plan(args) -> int:
    plan = Plan.load(args.plan)
    report = plan.validate()
    for w in report["warnings"]:
        print(f"warning: {w}", file=sys.stderr)
    if not report["ok"]:
        print(json.dumps(report, ensure_ascii=False), file=sys.stderr)
        return 1
    workdir = args.workdir or (os.path.splitext(args.out)[0] + "_work")
    layout = args.layout or plan.meta.get("layout", "horizontal")
    render_kwargs = {}
    if args.eval_depth is not None:  # else plan.meta.eval_depth applies
        render_kwargs["eval_depth"] = args.eval_depth
    timeline = plan.render(args.out, workdir, use_tts=not args.silent,
                           audio_dir=args.audio_dir,
                           eval_bar=True if args.eval_bar else plan.meta.get("eval_bar", False),
                           layout=layout, **render_kwargs)
    print(json.dumps({"path": args.out, "layout": layout, "segments": len(timeline),
                      "seconds": timeline[-1]["end"] if timeline else 0,
                      "chapters": os.path.join(workdir, "chapters.txt")},
                     ensure_ascii=False))
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="chessvid", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("analyze", help="find eval swings and sacrifice candidates in a PGN")
    a.add_argument("pgn")
    a.add_argument("--eval-depth", type=int, default=16)
    a.add_argument("--workdir", default=".", help="directory for eval-cache.json")
    a.add_argument("--json", action="store_true", help="include every ply as JSON")
    a.set_defaults(fn=cmd_analyze)

    c = sub.add_parser("clip", help="Layer 1: few moves as GIF/MP4 board animation")
    c.add_argument("--fen", default="")
    c.add_argument("--pgn", default="")
    c.add_argument("--from-ply", type=int, default=0)
    c.add_argument("--to-ply", type=int, default=None)
    c.add_argument("--moves", default="", help="UCI or SAN, space separated")
    c.add_argument("--out", required=True)
    c.add_argument("--label", default="")
    c.add_argument("--highlights", default="")
    c.add_argument("--arrows", default="", help="e.g. 'c3d5 e1e6'")
    c.add_argument("--size", type=int, default=720)
    c.add_argument("--fps", type=int, default=None)
    c.add_argument("--move-seconds", type=float, default=0.7)
    c.add_argument("--eval-bar", action="store_true", help="Stockfish eval bar")
    c.add_argument("--eval-depth", type=int, default=16)
    c.set_defaults(fn=cmd_clip)

    s = sub.add_parser("segment", help="Layer 2: one explained segment MP4")
    s.add_argument("spec")
    s.add_argument("--out", required=True)
    s.add_argument("--silent", action="store_true", help="no TTS, estimated duration")
    s.add_argument("--no-teacher", action="store_true")
    s.add_argument("--workdir", default="")
    s.add_argument("--eval-bar", action="store_true")
    s.add_argument("--eval-depth", type=int, default=16)
    s.add_argument("--layout", choices=("horizontal", "vertical"), default="horizontal",
                   help="16:9 horizontal (1280x720) or 9:16 vertical (1080x1920)")
    s.set_defaults(fn=cmd_segment)

    v = sub.add_parser("validate", help="Layer 3: validate a plan without rendering")
    v.add_argument("plan")
    v.set_defaults(fn=cmd_validate)

    pl = sub.add_parser("plan", help="Layer 3: render a whole planned video")
    pl.add_argument("plan")
    pl.add_argument("--out", required=True)
    pl.add_argument("--silent", action="store_true")
    pl.add_argument("--audio-dir", default=None,
                    help="reuse seg{i}.mp3 narration from a previous render")
    pl.add_argument("--workdir", default="")
    pl.add_argument("--eval-bar", action="store_true")
    pl.add_argument("--eval-depth", type=int, default=None,
                    help="default: plan meta eval_depth, else 16")
    pl.add_argument("--layout", choices=("horizontal", "vertical"), default=None,
                    help="16:9 horizontal (1280x720) or 9:16 vertical (1080x1920)")
    pl.set_defaults(fn=cmd_plan)

    args = p.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    raise SystemExit(main())
