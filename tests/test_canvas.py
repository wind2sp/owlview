import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import QPoint, QPointF, QSize, Qt
from PySide6.QtGui import QColor, QImage, QWheelEvent
from PySide6.QtWidgets import QApplication

from owlview_app.decode import Picture
from owlview_app.ui.canvas import ACTUAL, FIT, FREE, WIDTH, Canvas

app = QApplication.instance() or QApplication([])
RED, BLUE, BG = QColor("#c03020"), QColor("#2040c0"), QColor("#1d1c1a")


def pic(w, h, color=RED, full=None):
    im = QImage(w, h, QImage.Format.Format_RGB32)
    im.fill(color)
    return Picture(im, full or QSize(w, h))


class CanvasTest(unittest.TestCase):
    def setUp(self):
        self.c = Canvas(BG)
        self.c.resize(400, 300)

    def color(self, x, y):
        return self.c.grab().toImage().pixelColor(x, y)

    def wheel(self, dy, mod=Qt.KeyboardModifier.NoModifier, at=QPointF(200, 150)):
        self.c.wheelEvent(QWheelEvent(at, at, QPoint(), QPoint(0, dy), Qt.MouseButton.NoButton, mod,
                                      Qt.ScrollPhase.NoScrollPhase, False))

    def test_fit_draws_centered(self):
        self.c.show_pictures([pic(800, 200)])
        self.assertEqual(self.c.scale, 0.5)
        self.assertEqual((self.color(200, 150), self.color(200, 40)), (RED, BG))

    def test_fit_does_not_enlarge(self):
        self.c.show_pictures([pic(40, 30)])
        self.assertEqual(self.c.scale, 1.0)

    def test_two_pages_touch_with_equal_height(self):
        self.c.show_pictures([pic(100, 200), pic(200, 400, BLUE)])
        a, b = self.c.rects()
        self.assertAlmostEqual(a.right(), b.left())
        self.assertAlmostEqual(a.height(), b.height())
        self.assertEqual((self.color(195, 150), self.color(205, 150)), (RED, BLUE))

    def test_width_mode_starts_at_top(self):
        self.c.show_pictures([pic(200, 1000)])
        self.c.set_mode(WIDTH)
        self.assertEqual((self.c.scale, self.c.rects()[0].top()), (2.0, 0.0))

    def test_rotate_refits(self):
        self.c.show_pictures([pic(800, 200)])
        self.c.rotate(90)
        self.assertEqual(self.c.scale, 0.375)
        self.assertEqual((self.color(200, 10), self.color(100, 150)), (RED, BG))

    def test_zoom_keeps_point_under_cursor(self):
        self.c.show_pictures([pic(800, 600)])
        at = QPointF(300, 100)

        def under():
            r = self.c.rects()[0]
            return (at.x() - r.left()) / r.width(), (at.y() - r.top()) / r.height()
        before = under()
        self.c.zoom(3, at)
        self.assertEqual(self.c.mode, FREE)
        for a, b in zip(before, under()):
            self.assertAlmostEqual(a, b, places=2)

    def test_pan_stays_inside(self):
        self.c.show_pictures([pic(800, 600)])
        self.c.set_mode(ACTUAL)
        self.c.offset = QPointF(9999, -9999)
        self.c._changed()
        r = self.c.rects()[0]
        self.assertEqual((r.left(), r.bottom()), (0, 300))

    def test_full_quality_requested_only_when_needed(self):
        got = []
        self.c.need_full.connect(lambda: got.append(1))
        self.c.show_pictures([pic(400, 300, full=QSize(4000, 3000))])
        self.assertEqual(got, [])
        self.c.zoom(2)
        self.assertEqual(got, [1])
        scale = self.c.scale
        self.c.show_pictures([pic(4000, 3000)], keep_view=True)
        self.assertEqual((self.c.scale, got), (scale, [1]))

    def test_wheel(self):
        turns = []
        self.c.turn.connect(turns.append)
        self.c.show_pictures([pic(800, 600)])
        for dy in (-120, 120, -60, -60, -60):
            self.wheel(dy)
        self.assertEqual(turns, [1, -1, 1])
        self.wheel(120, Qt.KeyboardModifier.ControlModifier)
        self.assertAlmostEqual(self.c.scale, 0.6)
        self.assertEqual(len(turns), 3)

    def test_empty_and_next_picture_resets(self):
        self.c.zoom(2)
        self.assertEqual(self.color(5, 5), BG)
        self.c.show_pictures([pic(800, 600)])
        self.c.zoom(2)
        self.c.show_pictures([pic(800, 600)])
        self.assertEqual((self.c.mode, self.c.scale), (FIT, 0.5))


if __name__ == "__main__":
    unittest.main()
