"""Run: PYTHONPATH=. <venv>/python -m pytest tests/ -q   (or plain python, see bottom)"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import chess

from chessvid.board import board_at_ply, resolve_moves
from chessvid.plan import Plan
from chessvid.segment import Segment, estimate_seconds

PGN = open(os.path.join(os.path.dirname(__file__), "..", "examples", "rodrigue.pgn")).read()


def test_san_and_uci_resolution():
    board, _ = board_at_ply(PGN, 22)
    anim, end = resolve_moves(board, ["Nd5", "e6d5", "exd5+"])
    assert [a.san for a in anim] == ["Nd5", "exd5", "exd5+"]
    assert end.piece_at(chess.D5).symbol() == "P"


def test_castling_carries_rook():
    board, _ = board_at_ply(PGN, 6)
    anim, _ = resolve_moves(board, ["O-O"])
    assert anim[0].rook_move == ("h1", "f1")


def test_illegal_move_fails_loud():
    board, _ = board_at_ply(PGN, 57)  # after 29.d7, rook f6 cannot jump f7 pawn
    try:
        resolve_moves(board, ["f6f8"])
        raise AssertionError("expected ValueError")
    except ValueError:
        pass


def test_example_plan_validates_and_is_continuous():
    plan = Plan.load(os.path.join(os.path.dirname(__file__), "..",
                                  "examples", "rodrigue-plan.json"))
    report = plan.validate()
    assert report["ok"], report
    assert report["segments"] == 14
    resolved, warnings = plan.resolve()
    assert warnings == []  # no branch/reset in this plan
    assert resolved[-1].end_board.piece_at(chess.F6).symbol() == "B"


def test_branch_segment_warns():
    plan = Plan(meta={}, fen=chess.STARTING_FEN, segments=[
        Segment(title="a", moves=["e2e4"]),
        Segment(title="b", fen=chess.STARTING_FEN, moves=["d2d4"]),
    ])
    _resolved, warnings = plan.resolve()
    assert len(warnings) == 1 and "branch/reset" in warnings[0]


def test_duration_estimate():
    assert 18 < estimate_seconds("字" * 100, "zh") < 22




def test_eval_score_math():
    from chessvid.eval import EvalScore
    assert EvalScore(cp=0).win_prob == 0.5
    assert EvalScore(cp=300).win_prob > 0.7
    assert EvalScore(cp=-300).win_prob < 0.3
    assert EvalScore(cp=123).label == "+1.2"
    assert EvalScore(cp=-45).label == "-0.4" or EvalScore(cp=-45).label == "-0.5"
    assert EvalScore(mate=3).label == "M3" and EvalScore(mate=3).win_prob == 1.0
    assert EvalScore(mate=-2).label == "-M2"
    assert EvalScore(mate=1, checkmate=True).label == "1-0"


def test_evaluator_cache_and_stockfish():
    from chessvid.eval import Evaluator, find_stockfish
    if not find_stockfish():
        print("skip: no stockfish")
        return
    import tempfile
    cache = os.path.join(tempfile.mkdtemp(), "eval-cache.json")
    board, _ = board_at_ply(PGN, 22)  # before 12.Nd5
    with Evaluator(depth=14, cache_path=cache) as ev:
        s1 = ev.evaluate(board)
        s2 = ev.evaluate(board)  # cache hit
    assert s1.label == s2.label and -100 < (s1.cp or 0) < 200, s1
    assert os.path.exists(cache)

if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("all tests passed")
