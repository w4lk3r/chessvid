"""Board state and move resolution.

Layer 0 (foundation): everything above renders from a chess.Board, so the
position on screen is always exactly the position in the score.
Moves may be given as UCI ("c3d5", "e7e8q") or SAN ("Nd5", "O-O", "exd5+").
"""
from __future__ import annotations

import io
import re
from dataclasses import dataclass, field

import chess
import chess.pgn

UCI_RE = re.compile(r"^[a-h][1-8][a-h][1-8][qrbn]?$")


def sq_xy(sq: str) -> tuple[int, int]:
    return (ord(sq[0]) - 97, int(sq[1]) - 1)


def xy_sq(f: int, r: int) -> str:
    return f"{chr(97 + f)}{r + 1}"


@dataclass
class AnimMove:
    """One animated ply. Castling carries the rook move so both pieces slide."""
    uci: str
    san: str
    frm: str
    to: str
    promotion: str | None = None
    rook_move: tuple[str, str] | None = None


def dict_from_board(board: chess.Board) -> dict[tuple[int, int], str]:
    """{(file, rank): piece_char} with rank 0 = rank 1. White pieces uppercase."""
    out = {}
    for square, piece in board.piece_map().items():
        out[(chess.square_file(square), chess.square_rank(square))] = piece.symbol()
    return out


def resolve_moves(board: chess.Board, move_strs: list[str]) -> tuple[list[AnimMove], chess.Board]:
    """Resolve UCI/SAN strings against `board`; return animation moves + final board.
    Raises ValueError on an illegal or unparseable move (fail loud, never guess)."""
    work = board.copy()
    anim: list[AnimMove] = []
    for raw in move_strs:
        s = raw.strip()
        if not s:
            continue
        try:
            move = chess.Move.from_uci(s) if UCI_RE.match(s) else work.parse_san(s)
        except Exception as e:
            raise ValueError(f"cannot parse move {raw!r} in position {work.fen()}: {e}") from e
        if move not in work.legal_moves:
            raise ValueError(f"illegal move {raw!r} in position {work.fen()}")
        san = work.san(move)
        rook_move = None
        if work.is_castling(move):
            rank = "1" if work.turn == chess.WHITE else "8"
            rook_move = (f"h{rank}", f"f{rank}") if chess.square_file(move.to_square) == 6 \
                else (f"a{rank}", f"d{rank}")
        anim.append(AnimMove(
            uci=move.uci(), san=san,
            frm=chess.square_name(move.from_square),
            to=chess.square_name(move.to_square),
            promotion=chess.piece_symbol(move.promotion) if move.promotion else None,
            rook_move=rook_move,
        ))
        work.push(move)
    return anim, work


def _read_pgn(pgn_text: str) -> chess.pgn.Game:
    """Reject parser-reported errors rather than using a truncated game."""
    game = chess.pgn.read_game(io.StringIO(pgn_text))
    if game is None:
        raise ValueError("could not parse PGN")
    if game.errors:
        raise ValueError(f"could not parse PGN: {game.errors[0]}") from game.errors[0]
    return game


def board_at_ply(pgn_text: str, ply: int) -> tuple[chess.Board, dict]:
    """Board after `ply` half-moves of a PGN (ply 0 = starting position)."""
    game = _read_pgn(pgn_text)
    board = game.board()
    moves = list(game.mainline_moves())
    if ply < 0 or ply > len(moves):
        raise ValueError(f"ply {ply} out of range 0..{len(moves)}")
    for move in moves[:ply]:
        board.push(move)
    return board, dict(game.headers)


def pgn_sans(pgn_text: str) -> list[str]:
    game = _read_pgn(pgn_text)
    board = game.board()
    sans = []
    for move in game.mainline_moves():
        sans.append(board.san(move))
        board.push(move)
    return sans


def apply_anim_to_dict(board_dict: dict, mv: AnimMove) -> dict:
    """Apply an AnimMove to a render dict (used for frame stepping)."""
    b = dict(board_dict)
    piece = b.pop(sq_xy(mv.frm))
    if mv.promotion:
        piece = mv.promotion.upper() if piece.isupper() else mv.promotion
    b.pop(sq_xy(mv.to), None)
    # en passant: captured pawn sits beside the destination
    if piece.lower() == "p" and mv.frm[0] != mv.to[0] and sq_xy(mv.to) not in board_dict:
        b.pop((sq_xy(mv.to)[0], sq_xy(mv.frm)[1]), None)
    b[sq_xy(mv.to)] = piece
    if mv.rook_move:
        rook = b.pop(sq_xy(mv.rook_move[0]))
        b[sq_xy(mv.rook_move[1])] = rook
    return b
