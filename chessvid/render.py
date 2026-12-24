"""Frame rendering: board, highlights, arrows, lesson layout, teacher avatar.
Pure PIL drawing — no AI image/video model ever touches the board."""
from __future__ import annotations

import math
import os
from unicodedata import category, east_asian_width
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
        _font_cache[key] = ImageFont.truetype(path, size)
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


def _panel_units(text):
    # Keep combining accents, emoji modifiers and joined glyphs on their base.
    unit = ""
    for ch in text:
        if unit and not (category(ch).startswith("M") or ch == "\u200d" or
                         unit.endswith("\u200d") or "\U0001f3fb" <= ch <= "\U0001f3ff"):
            yield unit
            unit = ""
        unit += ch
    if unit:
        yield unit


def _panel_words(paragraph):
    """Wrap at whitespace or between East Asian glyphs; keep SAN and closers together."""
    word, gap = "", False
    for unit in _panel_units(paragraph):
        ch = unit[0]
        if ch.isspace():
            gap = bool(word)
            continue
        if not word:
            word = unit
        elif ch in "，。：；、！？）》】」』”’…)!?.,;:]":
            word += (" " if gap else "") + unit
        elif gap or east_asian_width(ch) in "WF" or east_asian_width(word[-1]) in "WF":
            yield word
            if gap:
                yield " "
            word = unit
        else:
            word += unit
        gap = False
    if word:
        yield word


def _panel_width(d, text, fnt):
    left, _, right, _ = d.textbbox((0, 0), text, font=fnt)
    return max(right, d.textlength(text, font=fnt)) - min(0, left)


def _panel_lines(d, text, fnt, widths):
    """Fit text into successive row widths; indicate when a bounded panel ran out."""
    lines = []
    cur = ""
    space = ""
    def fits(s):
        return _panel_width(d, s, fnt) <= widths[len(lines)]

    for i, paragraph in enumerate(text.splitlines()):
        if i:
            lines.append(cur)
            cur = space = ""
        for word in _panel_words(paragraph):
            if word == " ":
                space = " " if cur else ""
                continue
            if len(lines) == len(widths):
                return lines, True
            if fits(cur + space + word):
                cur += space + word
            else:
                if cur:
                    lines.append(cur)
                    if len(lines) == len(widths):
                        return lines, True
                cur = ""
                # Only split a word that cannot fit even on its own row.
                if fits(word):
                    cur = word
                else:
                    for ch in _panel_units(word):
                        if cur and not fits(cur + ch):
                            lines.append(cur)
                            if len(lines) == len(widths):
                                return lines, True
                            cur = ""
                        cur += ch
            space = ""
        if len(lines) == len(widths):
            return lines, True
    if cur or text:
        lines.append(cur)
    return lines, False


def _panel_display(lines, clipped, d, fnt, width):
    if clipped and lines:
        # Drop whole trailing words rather than fabricate a partial SAN move.
        parts = list(_panel_words(lines[-1]))
        while parts and _panel_width(d, "".join(parts).rstrip() + "…", fnt) > width:
            parts.pop()
        lines[-1] = "".join(parts).rstrip() + "…"
    return lines


def wrap_text(d, text: str, fnt, max_w: int) -> list[str]:
    lines, cur = [], ""
    for ch in text:
        if d.textlength(cur + ch, font=fnt) > max_w and cur and ch not in "，。：；、！？）":
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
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


def render_lesson_base(seg, board_dict, seg_idx: int, total: int,
                       kicker: str = "国际象棋老师 · 局面讲解",
                       show_arrows: bool = True, theme: Theme = DEFAULT_THEME) -> Image.Image:
    """1280x720 lesson frame: board left, title/notation/caption right.
    Teacher + progress bar are drawn per frame by the segment renderer."""
    img = Image.new("RGBA", (LESSON_W, LESSON_H), theme.bg + (255,))
    draw_board(img, board_dict, LESSON_ORIGIN, LESSON_SQ,
               highlights=seg.highlights,
               arrows=seg.arrows if show_arrows else (), theme=theme)
    d = ImageDraw.Draw(img)
    px = LESSON_ORIGIN[0] + LESSON_SQ * 8 + 44
    d.text((px, 52), kicker, font=font(CJK_B, 21), fill=theme.accent)
    y = 92
    panel_w = LESSON_W - px - 36
    inner_w = panel_w - 28
    note = seg.notation.strip()
    ceiling = 468  # full-width text must stop before the teacher at y=476
    for title_size in (40, 34, 28, 22):
        title_font = font(CJK_B, title_size)
        title_step = title_size + 12
        title_cap = (ceiling - y - 6 - (44 if note else 0)) // title_step
        titles, title_cut = _panel_lines(d, seg.title, title_font, [panel_w] * title_cap)
        chip_y = y + title_step * len(titles) + 6
        note_cut = False
        if note:
            for size in (25, 23, 21, 19, 17):
                nota_font = font(CJK, size)
                step = size + 9
                cap = 1 + (ceiling - chip_y - 44) // step
                notes, note_cut = _panel_lines(d, note, nota_font, [inner_w] * cap)
                if not note_cut and len(notes) == len(note.splitlines()):
                    break
        if not title_cut and not note_cut:
            break
    for line in _panel_display(titles, title_cut, d, title_font, panel_w):
        d.text((px, y), line, font=title_font, fill=theme.ink)
        y += title_step
    y = chip_y
    if note:
        notes = _panel_display(notes, note_cut, d, nota_font, inner_w)
        chip_w = max(d.textlength(line, font=nota_font) for line in notes) + 28
        chip_h = 44 + (len(notes) - 1) * step
        d.rounded_rectangle([px, y, px + chip_w, y + chip_h], 10, fill=theme.panel)
        for row, line in enumerate(notes):
            d.text((px + 14, y + 7 + step * row), line, font=nota_font, fill=(250, 248, 240))
        y += chip_h + 22
    # Leave the teacher, its pointer and the footer clear. Reflow at smaller
    # sizes before showing an ellipsis on content too large for a still frame.
    for size in (30, 26, 22, 18, 16):
        caption_font = font(CJK, size)
        step = size + 14
        positions = range(y, LESSON_H - 56 - step + 1, step)
        widths = [panel_w if top + step <= 476 else 1012 - px for top in positions]
        lines, clipped = _panel_lines(d, seg.caption, caption_font, widths)
        if not clipped:
            break
    for top, line in zip(positions, _panel_display(lines, clipped, d, caption_font, widths[-1])):
        d.text((px, top), line, font=caption_font, fill=(52, 62, 58))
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
