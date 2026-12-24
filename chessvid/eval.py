"""Engine evaluation (Stockfish via python-chess) + eval-bar math.

Scores are always from White's perspective. All positions in one video are
evaluated at the same depth — comparing numbers from different depths is how
eval bars lie (a lesson from the Dec 14 prototype Q&A).
Results are cached by FEN+depth so re-renders are free.
"""
from __future__ import annotations

import json
import math
import os
import shutil
from dataclasses import dataclass

import chess
import chess.engine

def find_stockfish() -> str | None:
    # Resolved at call time so env changes after import are honoured.
    candidates = [
        os.environ.get("CHESSVID_STOCKFISH", ""),
        shutil.which("stockfish") or "",
        "/usr/games/stockfish",
        "/usr/local/bin/stockfish",
        "/opt/homebrew/bin/stockfish",
    ]
    for path in candidates:
        if path and os.path.isfile(path) and os.access(path, os.X_OK):
            return path
    return None


@dataclass
class EvalScore:
    cp: int | None = None      # centipawns, White perspective
    mate: int | None = None    # mate in N, signed from White perspective
    depth: int = 0
    bestmove: str = ""         # UCI
    checkmate: bool = False    # game already over by mate

    @property
    def win_prob(self) -> float:
        """White win probability 0..1 (Lichess logistic mapping)."""
        if self.checkmate:
            return 1.0 if (self.mate or 0) > 0 else 0.0
        if self.mate is not None:
            return 1.0 if self.mate > 0 else 0.0
        cp = max(-1500, min(1500, self.cp or 0))
        return 0.5 + 0.5 * (2 / (1 + math.exp(-0.00368208 * cp)) - 1)

    @property
    def label(self) -> str:
        if self.checkmate:
            return "1-0" if (self.mate or 0) > 0 else "0-1"
        if self.mate is not None:
            return f"M{self.mate}" if self.mate > 0 else f"-M{abs(self.mate)}"
        v = (self.cp or 0) / 100
        return "0.0" if round(v, 1) == 0 else f"{v:+.1f}"

    def to_dict(self) -> dict:
        return {"cp": self.cp, "mate": self.mate, "depth": self.depth,
                "bestmove": self.bestmove, "checkmate": self.checkmate}

    @classmethod
    def from_dict(cls, d: dict) -> "EvalScore":
        return cls(cp=d.get("cp"), mate=d.get("mate"), depth=d.get("depth", 0),
                   bestmove=d.get("bestmove", ""),
                   checkmate=d.get("checkmate", False))


class Evaluator:
    """One Stockfish process, reused across positions, with a JSON cache."""

    def __init__(self, depth: int = 16, cache_path: str | None = None,
                 stockfish: str | None = None):
        self.depth = depth
        self.cache_path = cache_path
        self.cache: dict = {}
        if cache_path and os.path.exists(cache_path):
            try:
                self.cache = json.load(open(cache_path))
            except Exception:
                self.cache = {}
        self._path = stockfish or find_stockfish()
        self._engine = None

    def _engine_or_raise(self):
        if self._engine is None:
            if not self._path:
                raise RuntimeError(
                    "Stockfish not found. Install it or set CHESSVID_STOCKFISH "
                    "to the binary path.")
            self._engine = chess.engine.SimpleEngine.popen_uci(self._path)
        return self._engine

    def evaluate(self, board: chess.Board) -> EvalScore:
        key = f"{board.fen()}|d{self.depth}"
        if key in self.cache:
            return EvalScore.from_dict(self.cache[key])
        if board.is_checkmate():
            # side to move is checkmated
            score = EvalScore(mate=1 if board.turn == chess.BLACK else -1,
                              depth=self.depth, checkmate=True)
        elif board.is_stalemate() or board.is_insufficient_material():
            score = EvalScore(cp=0, depth=self.depth)
        else:
            engine = self._engine_or_raise()
            info = engine.analyse(board, chess.engine.Limit(depth=self.depth))
            pov = info["score"].white()
            pv = info.get("pv") or []
            score = EvalScore(cp=pov.score(), mate=pov.mate(), depth=self.depth,
                              bestmove=pv[0].uci() if pv else "")
        self.cache[key] = score.to_dict()
        self._save_cache()
        return score

    def evaluate_positions(self, boards: list[chess.Board]) -> list[EvalScore]:
        return [self.evaluate(b) for b in boards]

    def _save_cache(self):
        if self.cache_path:
            os.makedirs(os.path.dirname(os.path.abspath(self.cache_path)), exist_ok=True)
            with open(self.cache_path, "w") as f:
                json.dump(self.cache, f)

    def close(self):
        if self._engine is not None:
            self._engine.quit()
            self._engine = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
