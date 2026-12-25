"""Find turning points in a PGN without rendering a video."""
from __future__ import annotations

import chess

from .board import parse_pgn
from .eval import EvalScore, Evaluator


_VALUE = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3,
          chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0, None: 0}
BLUNDER_PP = 10


def _offers_material(board: chess.Board, move: chess.Move) -> bool:
    """Flag a piece offered to a cheaper legal capture, even if declined.

    Discount material already won on this move. Ignore pawns (including
    promotions) and castling. A legal king capture cannot be recaptured.
    """
    risk = _VALUE[board.piece_type_at(move.from_square)]
    if risk <= 1:
        return False
    risk -= _VALUE[board.piece_type_at(move.to_square)]
    if risk <= 1:
        return False
    after = board.copy(stack=False)
    after.push(move)
    replies = after.generate_legal_captures(to_mask=chess.BB_SQUARES[move.to_square])
    return any(_VALUE[after.piece_type_at(reply.from_square)] < risk for reply in replies)


def analyze_pgn(pgn_text: str, depth: int = 16, cache_path: str | None = None) -> dict:
    """Analyze the first game's main line. Ply numbers index the PGN from one."""
    if depth < 1:
        raise ValueError("eval depth must be positive")
    game = parse_pgn(pgn_text)
    board = game.board()
    if not game.variations:
        raise ValueError("PGN contains no moves")
    if not board.is_valid():
        raise ValueError("invalid starting position")
    plies = []

    with Evaluator(depth=depth, cache_path=cache_path) as evaluator:
        def score() -> EvalScore:
            result = evaluator.evaluate(board)
            if result.depth != depth:
                raise ValueError("cached evaluation has the wrong depth")
            if not isinstance(result.mate if result.mate is not None else result.cp, int):
                raise ValueError("invalid evaluation score")
            return result

        before = score()
        for ply, move in enumerate(game.mainline_moves(), 1):
            if move not in board.legal_moves:
                raise ValueError(f"illegal move at ply {ply}: {move}")
            white = board.turn == chess.WHITE
            prefix = f"{board.fullmove_number}." if white else f"{board.fullmove_number}..."
            notation = prefix + board.san(move)
            offer = _offers_material(board, move)
            board.push(move)
            after = score()
            # Use the eval bar's bounded scale so mates need no invented cp score.
            change = round(100 * (after.win_prob - before.win_prob), 2)
            plies.append({
                "ply": ply, "move": notation, "uci": move.uci(),
                "before": before.to_dict(), "after": after.to_dict(),
                "white_change_pp": change, "loss_pp": max(0, -change if white else change),
                "sacrifice_candidate": offer,
            })
            before = after

    swings = sorted((p for p in plies if p["white_change_pp"]),
                    key=lambda p: abs(p["white_change_pp"]), reverse=True)
    return {
        "depth": depth, "plies": plies,
        "biggest_swings": [p["ply"] for p in swings[:5]],
        "blunders": [p["ply"] for p in plies if p["loss_pp"] >= BLUNDER_PP],
        "sacrifice_candidates": [p["ply"] for p in plies if p["sacrifice_candidate"]],
    }


def summary(report: dict) -> str:
    plies = report["plies"]
    lines = [f"{len(plies)} plies at depth {report['depth']} (White perspective)"]
    for key, title in [("biggest_swings", "Biggest swings"),
                       ("blunders", f"Blunders (mover lost >= {BLUNDER_PP} pp)"),
                       ("sacrifice_candidates", "Sacrifice candidates")]:
        lines.append(title)
        if not report[key]:
            lines.append("  none")
        for ply in report[key]:
            row = plies[ply - 1]
            start = EvalScore.from_dict(row["before"]).label
            end = EvalScore.from_dict(row["after"]).label
            lines.append(f"  {row['move']}  {start} -> {end}  ({row['white_change_pp']:+.2f} pp)")
    return "\n".join(lines)
