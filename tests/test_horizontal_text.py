"""Regression checks for horizontal, still-image lesson frames."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import chess
from PIL import Image, ImageDraw

from chessvid.board import dict_from_board
from chessvid import render


class HorizontalText(unittest.TestCase):
    def rows(self, text, width):
        d = ImageDraw.Draw(Image.new("RGB", (1, 1)))
        f = render.font(render.CJK, 30)
        rows, clipped = render._panel_lines(d, text, f, [width] * 500)
        self.assertFalse(clipped)
        self.assertTrue(all(d.textlength(s, font=f) <= width for s in rows))
        return rows

    def frame(self, **fields):
        seg = SimpleNamespace(**({"notation": "", "caption": "Caption", "title": "Title",
                                  "highlights": (), "arrows": ()} | fields))
        data = []
        pills = []
        put = ImageDraw.ImageDraw.text
        pill = ImageDraw.ImageDraw.rounded_rectangle
        def trace(draw, xy, text, *a, **kw):
            data.append((text, xy, draw.textbbox(xy, text, font=kw["font"], anchor=kw.get("anchor")), kw.get("fill")))
            return put(draw, xy, text, *a, **kw)
        def chip(draw, xy, *a, **kw):
            pills.append(xy)
            return pill(draw, xy, *a, **kw)
        with patch.object(ImageDraw.ImageDraw, "text", trace), patch.object(ImageDraw.ImageDraw, "rounded_rectangle", chip):
            img = render.render_lesson_base(seg, dict_from_board(chess.Board()), 12, 14)
        self.assertEqual(img.size, (1280, 720))
        return pills, data

    def test_words_and_mixed_punctuation(self):
        text = "GM Shawn Rodrigue-Lemieux plays 12.Nd5!! positional sacrifice"
        rows = self.rows(text, 516)
        self.assertEqual(" ".join(rows), text)
        for word in ("Rodrigue-Lemieux", "12.Nd5!!"):
            self.assertTrue(any(word in r for r in rows))
        rows = self.rows("白方走12.Nd5!!，接着检查「变化」……\n12...O-O 40...Qxf1+ 1-0", 230)
        self.assertEqual("".join(rows).replace(" ", ""), "白方走12.Nd5!!，接着检查「变化」……12...O-O40...Qxf1+1-0")
        self.assertTrue(any(r.startswith("12...O-O") for r in rows))
        self.assertTrue(all(not r.startswith(tuple("，」』》】”’…）)!.?,")) for r in rows))

    def test_hard_breaks_and_overwide(self):
        self.assertEqual(self.rows("first\r\n\nsecond", 516), ["first", "", "second"])
        self.assertEqual("".join(self.rows("Unbreakable" * 12, 90)), "Unbreakable" * 12)

    def test_real_chip(self):
        note = "35.Bh6 Rd8 36.Bd5 Ba4 37.b3 Bxb3 38.Bxb3 Rxb3 39.Bg5 Rc3 40.Rd5 f6 41.Bxf6 1-0"
        pills, drawn = self.frame(notation=note)
        self.assertEqual(len(pills), 1)
        x, y, r, b = pills[0]
        self.assertLessEqual(r, 1244)
        inside = [s for s, _, bb, _ in drawn if x < bb[0] and y < bb[1] and bb[2] <= r and bb[3] <= b]
        self.assertGreater(len(inside), 1)
        self.assertEqual(" ".join(inside), note)
        self.assertTrue(inside[-1].endswith("1-0"))

    def test_blank_chip_reclaims_space(self):
        empty, rows = self.frame(notation=" \t\n ")
        single, regular = self.frame(notation="1.e4 e5")
        self.assertFalse(empty)
        self.assertEqual(len(single), 1)
        self.assertEqual(next(xy[1] for s, xy, _, _ in regular if s == "Caption") -
                         next(xy[1] for s, xy, _, _ in rows if s == "Caption"), 66)

    def test_caption_avoids_teacher_and_footer(self):
        caption = " ".join(["Inspect the next move before you make a decision."] * 4)
        _, data = self.frame(title="Opening\nSequence", notation="12.Nd5!!", caption=caption)
        rows = [(s, box) for s, _, box, fill in data if fill == (52, 62, 58)]
        self.assertEqual(" ".join(s for s, _ in rows), caption)
        self.assertTrue(any(b[3] >= 476 for _, b in rows))
        for _, (l, t, r, b) in rows:
            self.assertLessEqual(b, 664)
            self.assertTrue(b <= 476 or r < 1022)

    def test_spare_height_is_used_before_omission(self):
        san = "1.e4 e5\n2.Nf3 Nc6\n3.Bb5 a6\n4.Ba4 Nf6\n5.O-O Be7"
        title = "A\nB\nC\nD"
        _, data = self.frame(title=title, notation=san)
        self.assertEqual([s for s, _, _, fill in data if fill == render.DEFAULT_THEME.ink], title.splitlines())
        self.assertEqual([s for s, xy, _, fill in data if xy[0] > 728 and fill == (250, 248, 240)], san.splitlines())

    def test_punctuation_and_combining_sequences(self):
        self.assertEqual(self.rows("先看白方走这步 。下回合", 130)[-1][-3:], "下回合")
        rows = self.rows("先看白方走这步 。下回合", 130)
        self.assertTrue(all(not r.startswith("。") for r in rows))
        rows = self.rows("e\u0301" * 60, 100)
        self.assertTrue(all(not r.startswith("\u0301") for r in rows))

    def test_extreme_panel_has_visible_continuation_marker(self):
        _, rows = self.frame(title="Title\n" * 20, notation="12.Nd5!! " * 120,
                             caption="Continue " * 400)
        for color in (render.DEFAULT_THEME.ink, (250, 248, 240), (52, 62, 58)):
            self.assertTrue(any(s.endswith("…") for s, _, _, fill in rows if fill == color))
        self.assertTrue(all(b <= 664 for _, _, (_, _, _, b), fill in rows if fill == (52, 62, 58)))
