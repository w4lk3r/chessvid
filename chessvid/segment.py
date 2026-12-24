"""Layer 2 — one explained segment: board animation + title/notation/caption
+ optional narration + teacher avatar. Layer 3 stitches many of these.

A segment is plain data (JSON-able):
  {title, notation, spoken, caption, moves[], highlights[], arrows[[from,to]]}
`spoken` is for the ear (coordinates spelled out), `caption` for the eye
(notation kept verbatim). They are deliberately separate fields.
"""
from __future__ import annotations

import math
import os
import struct
import subprocess
import wave
from dataclasses import dataclass, field

import chess
from PIL import ImageDraw

from .board import AnimMove, apply_anim_to_dict, dict_from_board, resolve_moves
from .clip import draw_moving, ease, moving_pieces
from .render import (CJK, DEFAULT_THEME, draw_eval_bar, draw_teacher, font,
                     get_layout, render_lesson_base)

DEFAULT_VOICE_ZH = "avocado_v2:MAI_03_zh_cn_033d776d"  # warm friendly masculine Chinese
PAD_HEAD, PAD_TAIL = 0.35, 0.55


@dataclass
class Segment:
    title: str
    notation: str = ""
    spoken: str = ""
    caption: str = ""
    moves: list = field(default_factory=list)        # UCI or SAN strings
    highlights: list = field(default_factory=list)   # squares, e.g. ["d5"]
    arrows: list = field(default_factory=list)       # [[from, to], ...]
    fen: str | None = None                           # explicit start (else sequential)
    id: str = ""

    @classmethod
    def from_dict(cls, d: dict) -> "Segment":
        return cls(title=d.get("title", ""), notation=d.get("notation", ""),
                   spoken=d.get("spoken", ""), caption=d.get("caption", ""),
                   moves=list(d.get("moves", [])), highlights=list(d.get("highlights", [])),
                   arrows=[tuple(a) for a in d.get("arrows", [])],
                   fen=d.get("fen"), id=d.get("id", ""))

    def to_dict(self) -> dict:
        return {"id": self.id, "title": self.title, "notation": self.notation,
                "spoken": self.spoken, "caption": self.caption, "moves": self.moves,
                "highlights": self.highlights,
                "arrows": [list(a) for a in self.arrows], "fen": self.fen}


@dataclass
class ResolvedSegment:
    seg: Segment
    start_board: chess.Board
    anim: list  # list[AnimMove]
    end_board: chess.Board


def resolve_segment(seg: Segment, start_board: chess.Board) -> ResolvedSegment:
    anim, end = resolve_moves(start_board, seg.moves)
    return ResolvedSegment(seg, start_board.copy(), anim, end)


def estimate_seconds(spoken: str, language: str = "zh") -> float:
    """Rough narration duration for planning/validation (zh ~5 chars/s)."""
    if not spoken:
        return 3.0
    rate = 5.0 if language.startswith("zh") else 14.0  # chars per second
    return max(2.0, len(spoken) / rate)


def synth_tts(text: str, out_mp3: str, voice: str = DEFAULT_VOICE_ZH,
              language: str = "zh", speed: int = 95) -> str:
    """Synthesize one segment's narration.

    TTS backend resolution:
    1. $CHESSVID_TTS_CMD — a command template; placeholders {voice},
       {language}, {speed}, {output} are substituted and the narration text
       is passed on stdin. Example:
         CHESSVID_TTS_CMD="my-tts --voice {voice} --out {output}"
    2. The Muse `tts` CLI, if present (the environment this was built in).
    Otherwise raise with guidance; use --silent to render without narration.
    """
    if os.path.exists(out_mp3):
        return out_mp3
    template = os.environ.get("CHESSVID_TTS_CMD")
    if template:
        import shlex
        cmd = shlex.split(template.format(voice=voice, language=language,
                                          speed=speed, output=out_mp3))
    elif os.path.exists("/opt/hatch/bin/tts"):
        cmd = ["/opt/hatch/bin/tts", "speak", "--voice", voice,
               "--language", language, "--speed", str(speed),
               "--output", out_mp3, "--text-stdin"]
    else:
        raise RuntimeError(
            "No TTS backend found. Set CHESSVID_TTS_CMD (see README) "
            "or render with --silent.")
    r = subprocess.run(cmd, input=text, capture_output=True, text=True)
    if r.returncode != 0 or not os.path.exists(out_mp3):
        raise RuntimeError(f"TTS failed: {r.stdout[-300:]} {r.stderr[-300:]}")
    return out_mp3


def _wav_samples(mp3: str, workdir: str) -> tuple[list, float]:
    wav = os.path.join(workdir, os.path.basename(mp3) + ".wav")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", mp3,
                    "-ar", "22050", "-ac", "1", wav], check=True)
    with wave.open(wav) as w:
        frames = w.readframes(w.getnframes())
        dur = w.getnframes() / w.getframerate()
    return list(struct.unpack(f"<{len(frames)//2}h", frames)), dur


def render_segments(resolved: list[ResolvedSegment], out_mp4: str, workdir: str,
                    kicker: str = "国际象棋老师 · 局面讲解", fps: int = 24,
                    voice: str = DEFAULT_VOICE_ZH, language: str = "zh",
                    use_tts: bool = True, audio_dir: str | None = None,
                    teacher: bool = True, eval_bar: bool = False,
                    eval_depth: int = 16, layout: str = "horizontal") -> list[dict]:
    """Render 1..N resolved segments into one MP4. Returns timeline entries
    [{title, notation, caption, start, end, duration}].
    audio_dir: reuse seg{i}.mp3 files from a previous render instead of TTS."""
    lay = get_layout(layout)
    os.makedirs(workdir, exist_ok=True)
    os.makedirs(os.path.dirname(os.path.abspath(out_mp4)), exist_ok=True)
    sr = 22050
    seg_samples, durations = [], []
    for i, rs in enumerate(resolved):
        if audio_dir and os.path.exists(os.path.join(audio_dir, f"seg{i}.mp3")):
            samples, dur = _wav_samples(os.path.join(audio_dir, f"seg{i}.mp3"), workdir)
        elif use_tts and rs.seg.spoken:
            mp3 = synth_tts(rs.seg.spoken, os.path.join(workdir, f"seg{i}.mp3"),
                            voice, language)
            samples, dur = _wav_samples(mp3, workdir)
        else:
            dur = estimate_seconds(rs.seg.spoken, language)
            samples = [0] * int(dur * sr)
        seg_samples.append(samples)
        durations.append(PAD_HEAD + dur + PAD_TAIL)
    total = sum(durations)

    flat: list[int] = []
    for samples in seg_samples:
        flat += [0] * int(PAD_HEAD * sr) + samples + [0] * int(PAD_TAIL * sr)
    narration = os.path.join(workdir, "narration.wav")
    with wave.open(narration, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(struct.pack(f"<{len(flat)}h", *flat))

    def loudness(t: float) -> float:
        chunk = flat[int(t * sr):int((t + 1 / fps) * sr)]
        if not chunk:
            return 0.0
        rms = math.sqrt(sum(s * s for s in chunk) / len(chunk))
        return min(1.0, rms / 5200)

    # Engine scores per segment position (start + after each move), same depth.
    seg_scores = None
    if eval_bar:
        from .eval import Evaluator
        cache = os.path.join(workdir, "eval-cache.json")
        seg_scores = []
        with Evaluator(depth=eval_depth, cache_path=cache) as ev:
            for rs in resolved:
                boards, work = [rs.start_board.copy()], rs.start_board.copy()
                for mv in rs.anim:
                    work.push_uci(mv.uci)
                    boards.append(work.copy())
                seg_scores.append(ev.evaluate_positions(boards))

    # Pre-render one base per move-step + final state; arrows only on final state.
    seg_bases, seg_final_bases = [], []
    for si, rs in enumerate(resolved):
        board_dict = dict_from_board(rs.start_board)
        bases = []
        for mv in (rs.anim or [None]):
            bases.append((render_lesson_base(
                rs.seg, board_dict, si, len(resolved), kicker=kicker,
                show_arrows=not rs.anim, layout=lay.name), board_dict, mv))
            if mv:
                board_dict = apply_anim_to_dict(board_dict, mv)
        seg_bases.append(bases)
        seg_final_bases.append(render_lesson_base(
            rs.seg, board_dict, si, len(resolved), kicker=kicker,
            show_arrows=True, layout=lay.name))

    silent = os.path.join(workdir, "silent.mp4")
    proc = subprocess.Popen(
        ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{lay.width}x{lay.height}", "-r", str(fps), "-i", "-",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", silent],
        stdin=subprocess.PIPE)
    timeline, t_global = [], 0.0
    for si, rs in enumerate(resolved):
        dur = durations[si]
        entry = {"title": rs.seg.title, "notation": rs.seg.notation,
                 "caption": rs.seg.caption, "start": round(t_global, 2),
                 "end": round(t_global + dur, 2), "duration": round(dur, 2)}
        if seg_scores is not None:
            entry["evals"] = [s.label for s in seg_scores[si]]
        timeline.append(entry)
        windows = []
        if rs.anim:
            span = max(0.1, dur - 1.1)
            for k in range(len(rs.anim)):
                start = 0.5 + span * k / len(rs.anim)
                windows.append((start, start + 0.75))
        for fi in range(int(dur * fps)):
            t = fi / fps
            step, anim_prog = 0, None
            for k, (a, b) in enumerate(windows):
                if t >= b:
                    step = k + 1
                elif a <= t < b:
                    step, anim_prog = k, (t - a) / (b - a)
            if step >= len(seg_bases[si]):
                frame = seg_final_bases[si].copy()
            else:
                base, board_dict, mv = seg_bases[si][step]
                frame = base.copy()
                if anim_prog is not None and mv:
                    draw_moving(frame, lay.board_origin, lay.sq,
                                moving_pieces(board_dict, mv, anim_prog))
            if seg_scores is not None:
                scores = seg_scores[si]
                if anim_prog is not None and step < len(scores) - 1:
                    a, b = scores[step], scores[step + 1]
                    frac = a.win_prob + (b.win_prob - a.win_prob) * ease(anim_prog)
                    lab = b.label if anim_prog > 0.5 else a.label
                else:
                    cur = scores[min(step, len(scores) - 1)]
                    frac, lab = cur.win_prob, cur.label
                draw_eval_bar(frame, lay.eval_x, lay.eval_y, lay.eval_w,
                              lay.eval_h, frac, lab)
            d = ImageDraw.Draw(frame)
            if teacher:
                draw_teacher(d, lay.teacher_cx, lay.teacher_cy, loudness(t_global + t))
                d.text((lay.teacher_cx, lay.teacher_label_y), "Muse 老师",
                       font=font(CJK, lay.teacher_label_size), anchor="mm",
                       fill=(110, 110, 105))
            prog = (t_global + t) / total if total else 0
            d.rectangle([0, lay.height - lay.progress_h, lay.width, lay.height],
                        fill=(225, 218, 200))
            d.rectangle([0, lay.height - lay.progress_h, lay.width * prog, lay.height],
                        fill=DEFAULT_THEME.accent)
            proc.stdin.write(frame.convert("RGB").tobytes())
        t_global += dur
    proc.stdin.close()
    proc.wait()
    if proc.returncode != 0:
        raise RuntimeError("ffmpeg frame encoding failed")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", silent, "-i", narration,
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-shortest", out_mp4],
                   check=True)
    return timeline
