"""chessvid — reusable chess explainer video toolkit (3 layers).

Layer 1 clip:    few moves -> GIF/MP4 board animation       (chessvid.clip)
Layer 2 segment: one explained segment with narration       (chessvid.segment)
Layer 3 plan:    whole-video planning, validation, stitch  (chessvid.plan)
"""
from .board import AnimMove, board_at_ply, resolve_moves
from .clip import render_clip
from .eval import EvalScore, Evaluator
from .plan import Plan
from .segment import Segment, render_segments, resolve_segment

__all__ = ["AnimMove", "board_at_ply", "resolve_moves", "render_clip",
           "Plan", "Segment", "EvalScore", "Evaluator", "render_segments", "resolve_segment"]
__version__ = "0.1.0"
