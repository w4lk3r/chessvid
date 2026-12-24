"""Frame rendering: board, highlights, arrows, lesson layout, teacher avatar.
Pure PIL drawing — no AI image/video model ever touches the board."""
from __future__ import annotations

import math
import os
import re
from dataclasses import dataclass

from PIL import Image, ImageDraw, ImageFont

from .board import sq_xy

def _find_font(env_var: str, candidates: list[str]) -> str:
    """First existing font path; env var overrides. Falls back to the first
    candidate so PIL raises a clear error naming what to install."""
    override = os.environ.get(env_var)
    if override:
        return override
    for path in candidates:
        if os.path.exists(path):
            return path
    return candidates[0]


CJK = _find_font("CHESSVID_FONT_CJK", [
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/System/Library/Fonts/PingFang.ttc",
    "C:/Windows/Fonts/msyh.ttc",
])
CJK_B = _find_font("CHESSVID_FONT_CJK_BOLD", [
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
    "/System/Library/Fonts/PingFang.ttc",
    "C:/Windows/Fonts/msyhbd.ttc",
])
DEJA = _find_font("CHESSVID_FONT_PIECES", [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/TTF/DejaVuSans.ttf",
    "/Library/Fonts/DejaVuSans.ttf",
    "C:/Windows/Fonts/DejaVuSans.ttf",
])
GLYPH = {"k": "♚", "q": "♛", "r": "♜", "b": "♝", "n": "♞", "p": "♟"}


@dataclass
class Theme:
    light: tuple = (238, 220, 185)
    dark: tuple = (118, 150, 96)
    bg: tuple = (247, 243, 234)
    ink: tuple = (28, 43, 38)
    accent: tuple = (232, 84, 60)
    panel: tuple = (38, 74, 64)
    highlight: tuple = (245, 197, 66, 110)


DEFAULT_THEME = Theme()
_font_cache: dict = {}


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    key = (path, size)
    if key not in _font_cache:
        try:
            _font_cache[key] = ImageFont.truetype(path, size)
        except OSError:
            raise RuntimeError(
                f"font not found: {path}. Install Noto Sans CJK + DejaVu Sans, "
                f"or set CHESSVID_FONT_CJK / CHESSVID_FONT_CJK_BOLD / "
                f"CHESSVID_FONT_PIECES to font file paths.") from None
    return _font_cache[key]


def cell_center(origin: tuple[int, int], sq: int, f: int, r: int) -> tuple[int, int]:
    return (origin[0] + f * sq + sq // 2, origin[1] + (7 - r) * sq + sq // 2)


def draw_piece(d: ImageDraw.ImageDraw, piece: str, cx: float, cy: float, sq: int):
    f = font(DEJA, int(sq * 0.79))
    glyph = GLYPH[piece.lower()]
    if piece.isupper():
        d.text((cx, cy), glyph, font=f, anchor="mm", fill=(250, 248, 240),
               stroke_width=max(2, sq // 27), stroke_fill=(35, 35, 35))
    else:
        d.text((cx, cy), glyph, font=f, anchor="mm", fill=(25, 25, 25),
               stroke_width=max(1, sq // 40), stroke_fill=(245, 245, 245))


def draw_arrow(img: Image.Image, origin, sq, frm: str, to: str, theme=DEFAULT_THEME):
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    x1, y1 = cell_center(origin, sq, *sq_xy(frm))
    x2, y2 = cell_center(origin, sq, *sq_xy(to))
    ang = math.atan2(y2 - y1, x2 - x1)
    width = max(6, sq // 6)
    x2s, y2s = x2 - sq * 0.32 * math.cos(ang), y2 - sq * 0.32 * math.sin(ang)
    color = theme.accent + (215,)
    d.line([x1, y1, x2s, y2s], fill=color, width=width)
    for da in (2.65, -2.65):
        d.line([x2, y2, x2 + sq * 0.42 * math.cos(ang + da),
                y2 + sq * 0.42 * math.sin(ang + da)], fill=color, width=width)
    img.alpha_composite(ov)


def draw_board(img: Image.Image, board_dict: dict, origin=(36, 36), sq: int = 81,
               highlights=(), arrows=(), coordinates: bool = True,
               theme: Theme = DEFAULT_THEME, skip_squares=()):
    """Draw squares, highlights, pieces, coordinates, arrows onto img (RGBA)."""
    d = ImageDraw.Draw(img)
    for f in range(8):
        for r in range(8):
            x, y = origin[0] + f * sq, origin[1] + (7 - r) * sq
            d.rectangle([x, y, x + sq - 1, y + sq - 1],
                        fill=theme.light if (f + r) % 2 else theme.dark)
    d.rectangle([origin[0], origin[1], origin[0] + sq * 8 - 1, origin[1] + sq * 8 - 1],
                outline=(90, 110, 80), width=3)
    for s in highlights:
        f, r = sq_xy(s)
        x, y = origin[0] + f * sq, origin[1] + (7 - r) * sq
        ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(ov).rectangle([x, y, x + sq - 1, y + sq - 1], fill=theme.highlight)
        img.alpha_composite(ov)
        d = ImageDraw.Draw(img)
        d.rectangle([x + 2, y + 2, x + sq - 3, y + sq - 3], outline=theme.accent, width=4)
    skip = set(skip_squares)
    for (f, r), piece in board_dict.items():
        if (f, r) in skip:
            continue
        draw_piece(d, piece, *cell_center(origin, sq, f, r), sq)
    if coordinates:
        cf = font(DEJA, max(13, sq // 5))
        for i in range(8):
            d.text((origin[0] + i * sq + sq - sq // 5, origin[1] + sq * 8 - sq // 4),
                   "abcdefgh"[i], font=cf, fill=(90, 90, 90))
            d.text((origin[0] + 5, origin[1] + i * sq + 4), str(8 - i),
                   font=cf, fill=(90, 90, 90))
    for frm, to in arrows:
        draw_arrow(img, origin, sq, frm, to, theme)
    return img


_NO_LINE_START = "，。：；、！？）」』】》…’”·,.!?;:%)"
_UNIT_RE = re.compile(r"\s+|[A-Za-z0-9][A-Za-z0-9_\-+#=./'’]*[!?]*|.", re.S)


def wrap_text(d, text: str, fnt, max_w: int) -> list[str]:
    """Wrap mixed CJK/Latin text without splitting Latin words or SAN tokens
    (12.Nd5!! stays whole), respecting explicit newlines and line-start
    punctuation prohibition (issue #10)."""
    lines: list[str] = []
    for para in text.split("\n"):
        cur = ""
        for unit in _UNIT_RE.findall(para):
            if unit.isspace():
                if cur and not cur.endswith(" "):
                    cur += " "
                continue
            if cur.strip() and d.textlength(cur + unit, font=fnt) > max_w \
                    and unit[0] not in _NO_LINE_START:
                lines.append(cur.rstrip())
                cur = ""
            if d.textlength(unit, font=fnt) > max_w:
                # Single token wider than the panel: char-split as last resort.
                for ch in unit:
                    if cur and d.textlength(cur + ch, font=fnt) > max_w \
                            and ch not in _NO_LINE_START:
                        lines.append(cur.rstrip())
                        cur = ch
                    else:
                        cur += ch
            else:
                cur += unit
        if cur.strip():
            lines.append(cur.rstrip())
        elif not para:
            lines.append("")
    return lines


def draw_teacher(d, cx: int, cy: int, mouth_open: float, theme=DEFAULT_THEME):
    """2D virtual-teacher avatar; mouth height follows narration volume (0..1)."""
    d.polygon([(cx - 52, cy + 118), (cx - 34, cy + 52), (cx + 34, cy + 52),
               (cx + 52, cy + 118)], fill=theme.panel)
    d.polygon([(cx - 16, cy + 54), (cx + 16, cy + 54), (cx, cy + 96)], fill=(250, 248, 240))
    d.polygon([(cx, cy + 62), (cx - 22, cy + 50), (cx - 22, cy + 74)], fill=theme.accent)
    d.polygon([(cx, cy + 62), (cx + 22, cy + 50), (cx + 22, cy + 74)], fill=theme.accent)
    d.ellipse([cx - 7, cy + 55, cx + 7, cy + 69], fill=(200, 62, 42))
    d.ellipse([cx - 46, cy - 58, cx + 46, cy + 50], fill=(246, 205, 168))
    d.pieslice([cx - 48, cy - 66, cx + 48, cy + 6], 180, 360, fill=(70, 52, 40))
    for ex in (cx - 21, cx + 21):
        d.ellipse([ex - 16, cy - 22, ex + 16, cy + 10], outline=(40, 40, 40), width=3)
        d.ellipse([ex - 4, cy - 10, ex + 4, cy - 2], fill=(30, 30, 30))
    d.line([cx - 5, cy - 12, cx + 5, cy - 12], fill=(40, 40, 40), width=3)
    mh = 3 + mouth_open * 11
    d.ellipse([cx - 13, cy + 22 - mh / 2, cx + 13, cy + 22 + mh / 2], fill=(146, 64, 52))
    d.line([cx - 40, cy + 78, cx - 86, cy + 34], fill=theme.panel, width=17)
    d.line([cx - 86, cy + 34, cx - 128, cy + 2], fill=(150, 104, 62), width=5)
    d.ellipse([cx - 95, cy + 25, cx - 77, cy + 43], fill=(246, 205, 168))


LESSON_W, LESSON_H = 1280, 720
LESSON_ORIGIN, LESSON_SQ = (36, 36), 81
VERT_W, VERT_H = 1080, 1920
VERT_ORIGIN, VERT_SQ = (76, 84), 116


@dataclass(frozen=True)
class LessonLayout:
    """Geometry for a lesson video frame (16:9 horizontal or 9:16 vertical)."""
    name: str
    width: int
    height: int
    board_origin: tuple[int, int]
    sq: int
    eval_x: int
    eval_y: int
    eval_w: int
    eval_h: int
    teacher_cx: int
    teacher_cy: int
    teacher_label_y: int
    teacher_label_size: int
    progress_h: int


LAYOUTS: dict[str, LessonLayout] = {
    "horizontal": LessonLayout(
        name="horizontal",
        width=LESSON_W,
        height=LESSON_H,
        board_origin=LESSON_ORIGIN,
        sq=LESSON_SQ,
        eval_x=4,
        eval_y=LESSON_ORIGIN[1],
        eval_w=27,
        eval_h=LESSON_SQ * 8,
        teacher_cx=LESSON_W - 128,
        teacher_cy=LESSON_H - 178,
        teacher_label_y=LESSON_H - 38,
        teacher_label_size=20,
        progress_h=8,
    ),
    "vertical": LessonLayout(
        name="vertical",
        width=VERT_W,
        height=VERT_H,
        board_origin=VERT_ORIGIN,
        sq=VERT_SQ,
        eval_x=22,
        eval_y=VERT_ORIGIN[1],
        eval_w=40,
        eval_h=VERT_SQ * 8,
        teacher_cx=VERT_W - 148,
        teacher_cy=VERT_H - 216,
        teacher_label_y=VERT_H - 68,
        teacher_label_size=22,
        progress_h=10,
    ),
}


def get_layout(layout: str = "horizontal") -> LessonLayout:
    if layout not in LAYOUTS:
        valid = ", ".join(sorted(LAYOUTS))
        raise ValueError(f"unknown layout {layout!r}; expected one of: {valid}")
    return LAYOUTS[layout]


def _wrap_tokens(d, text: str, fnt, max_w: int) -> list[str]:
    """Wrap whitespace-delimited notation tokens before falling back to char wrap."""
    words = text.split()
    if not words:
        return []
    lines: list[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip()
        if cur and d.textlength(cand, font=fnt) > max_w:
            lines.append(cur)
            cur = w
        else:
            cur = cand
        if d.textlength(cur, font=fnt) > max_w:
            wrapped = wrap_text(d, cur, fnt, max_w)
            lines.extend(wrapped[:-1])
            cur = wrapped[-1]
    if cur:
        lines.append(cur)
    return lines


def render_lesson_base(seg, board_dict, seg_idx: int, total: int,
                       kicker: str = "国际象棋老师 · 局面讲解",
                       show_arrows: bool = True, theme: Theme = DEFAULT_THEME,
                       layout: str = "horizontal") -> Image.Image:
    """Lesson frame: 1280x720 (board left, text right) or 1080x1920 (board top,
    text/teacher below). Teacher + progress bar are drawn per frame by segment.py."""
    lay = get_layout(layout)
    img = Image.new("RGBA", (lay.width, lay.height), theme.bg + (255,))
    draw_board(img, board_dict, lay.board_origin, lay.sq,
               highlights=seg.highlights,
               arrows=seg.arrows if show_arrows else (), theme=theme)
    d = ImageDraw.Draw(img)

    if lay.name == "vertical":
        px = lay.board_origin[0]
        max_w = lay.sq * 8
        y = lay.board_origin[1] + lay.sq * 8 + 40
        d.text((px, y), kicker, font=font(CJK_B, 26), fill=theme.accent)
        y += 46
        title_font = font(CJK_B, 48)
        title_lines = wrap_text(d, seg.title, title_font, max_w)
        if len(title_lines) > 2:
            title_font = font(CJK_B, 40)
            title_lines = wrap_text(d, seg.title, title_font, max_w)
        title_step = int(title_font.size * 1.3)
        for line in title_lines:
            d.text((px, y), line, font=title_font, fill=theme.ink)
            y += title_step
        if seg.notation and seg.notation.strip():
            y += 10
            nota_max_w = max_w - 36
            nota_font = font(CJK, 17)
            for size in (30, 27, 24, 21, 19, 17):
                nota_font = font(CJK, size)
                if d.textlength(seg.notation, font=nota_font) <= nota_max_w:
                    break
            nota_lines = ([seg.notation]
                          if d.textlength(seg.notation, font=nota_font) <= nota_max_w
                          else _wrap_tokens(d, seg.notation, nota_font, nota_max_w))
            line_step = nota_font.size + 12
            pill_w = min(max_w, max(d.textlength(ln, font=nota_font) for ln in nota_lines) + 36)
            pill_h = 16 + len(nota_lines) * line_step
            d.rounded_rectangle([px, y, px + pill_w, y + pill_h], 12, fill=theme.panel)
            ty = y + 8 + line_step / 2
            for ln in nota_lines:
                d.text((px + 18, ty), ln, font=nota_font, anchor="lm", fill=(250, 248, 240))
                ty += line_step
            y += pill_h + 26
        else:
            y += 16
        caption_ceiling = lay.teacher_cy - 76
        cap_font = font(CJK, 36)
        cap_lines = wrap_text(d, seg.caption, cap_font, max_w)
        cap_step = 52
        for size in (36, 33, 30, 27, 24):
            cap_font = font(CJK, size)
            cap_step = int(size * 1.45)
            cap_lines = wrap_text(d, seg.caption, cap_font, max_w)
            if y + len(cap_lines) * cap_step <= caption_ceiling:
                break
        for line in cap_lines:
            d.text((px, y), line, font=cap_font, fill=(52, 62, 58))
            y += cap_step
        d.text((px, lay.height - 72), f"{seg_idx + 1} / {total}",
               font=font(CJK, 24), fill=(140, 140, 135))
        return img

    px = LESSON_ORIGIN[0] + LESSON_SQ * 8 + 44
    d.text((px, 52), kicker, font=font(CJK_B, 21), fill=theme.accent)
    y = 92
    for line in wrap_text(d, seg.title, font(CJK_B, 40), LESSON_W - px - 36):
        d.text((px, y), line, font=font(CJK_B, 40), fill=theme.ink)
        y += 52
    y += 6
    if seg.notation and seg.notation.strip():
        nota_max_w = LESSON_W - px - 64
        nota_font = font(CJK, 17)
        for size in (25, 23, 21, 19, 17):
            nota_font = font(CJK, size)
            if d.textlength(seg.notation, font=nota_font) <= nota_max_w:
                break
        nota_lines = ([seg.notation]
                      if d.textlength(seg.notation, font=nota_font) <= nota_max_w
                      else _wrap_tokens(d, seg.notation, nota_font, nota_max_w))
        line_step = nota_font.size + 12
        pill_w = min(LESSON_W - px - 36,
                     max(d.textlength(ln, font=nota_font) for ln in nota_lines) + 28)
        pill_h = 14 + len(nota_lines) * line_step
        d.rounded_rectangle([px, y, px + pill_w, y + pill_h], 10, fill=theme.panel)
        ty = y + 7 + line_step / 2
        for ln in nota_lines:
            d.text((px + 14, ty), ln, font=nota_font, anchor="lm",
                   fill=(250, 248, 240))
            ty += line_step
        y += pill_h + 22
    # Shrink caption so it clears the teacher avatar (top ~y=476) when possible.
    cap_font, cap_step, cap_lines = font(CJK, 30), 44, []
    for size in (30, 28, 26, 24, 22):
        cap_font = font(CJK, size)
        cap_step = int(size * 1.47)
        cap_lines = wrap_text(d, seg.caption, cap_font, LESSON_W - px - 36)
        if y + len(cap_lines) * cap_step <= 472:
            break
    for line in cap_lines:
        d.text((px, y), line, font=cap_font, fill=(52, 62, 58))
        y += cap_step
    d.text((px, LESSON_H - 44), f"{seg_idx + 1} / {total}",
           font=font(CJK, 20), fill=(140, 140, 135))
    return img


def render_board_only(board_dict, size: int = 720, highlights=(), arrows=(),
                      label: str = "", theme: Theme = DEFAULT_THEME,
                      eval_score=None) -> Image.Image:
    """Square board-only frame (Layer 1), optional label band at the bottom
    and optional eval bar strip on the left. eval_score: EvalScore or
    (white_fraction, label) tuple for animated transitions."""
    band = 72 if label else 0
    bar_w = 44 if eval_score is not None else 0
    img = Image.new("RGBA", (size + bar_w, size + band), theme.bg + (255,))
    sq = size // 8
    draw_board(img, board_dict, (bar_w, 0), sq, highlights=highlights,
               arrows=arrows, theme=theme)
    if eval_score is not None:
        frac, lab = eval_score if isinstance(eval_score, tuple) else \
            (eval_score.win_prob, eval_score.label)
        draw_eval_bar(img, 4, 0, bar_w - 8, size, frac, lab)
    if label:
        d = ImageDraw.Draw(img)
        fnt = font(CJK_B, 34)
        while d.textlength(label, font=fnt) > size - 48 and fnt.size > 18:
            fnt = font(CJK_B, fnt.size - 2)
        d.text(((size + bar_w) // 2, size + band // 2), label, font=fnt, anchor="mm", fill=theme.ink)
    return img


def draw_eval_bar(img: Image.Image, x: int, y: int, w: int, h: int,
                  white_fraction: float, label: str = ""):
    """Vertical eval bar: white fills from the bottom (White's side),
    black from the top. Label sits inside the larger side."""
    d = ImageDraw.Draw(img)
    frac = max(0.0, min(1.0, white_fraction))
    white_h = int(h * frac)
    d.rectangle([x, y, x + w - 1, y + h - 1], fill=(30, 30, 30))
    if white_h:
        d.rectangle([x, y + h - white_h, x + w - 1, y + h - 1], fill=(250, 248, 240))
    d.rectangle([x, y, x + w - 1, y + h - 1], outline=(90, 110, 80), width=2)
    mid = y + h // 2
    d.line([x, mid, x + w - 1, mid], fill=(200, 80, 60), width=2)
    if label:
        size = 17 if w >= 34 else 13
        fnt = font(DEJA, size)
        while d.textlength(label, font=fnt) > w - 4 and size > 9:
            size -= 1
            fnt = font(DEJA, size)
        if frac >= 0.5:
            d.text((x + w // 2, y + h - 16), label, font=fnt, anchor="mm", fill=(30, 30, 30))
        else:
            d.text((x + w // 2, y + 16), label, font=fnt, anchor="mm", fill=(250, 248, 240))
