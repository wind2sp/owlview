import io
import os
import sys
import time
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
from tempfile import TemporaryDirectory

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PIL import Image
from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from owlview_app import i18n
from owlview_app.common import Config
from owlview_app.ui import theme as T
from owlview_app.ui.window import Window

app = QApplication.instance() or QApplication([])
i18n.set_lang("ko")


def img(w=300, h=200, color=(200, 30, 30)):
    b = io.BytesIO()
    Image.new("RGB", (w, h), color).save(b, "PNG")
    return b.getvalue()


class WindowTest(unittest.TestCase):
    def setUp(self):
        t = TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name)
        self.pics = self.d / "pics"
        self.pics.mkdir()
        for i in range(1, 7):
            (self.pics / f"{i}.png").write_bytes(img(color=(i * 30, 0, 0)))
        self.cfg = Config(self.d / "settings.json")
        self.w = Window(self.cfg)
        self.addCleanup(self.w.close)
        self.w.show()
        self.w.activateWindow()                 # 활성 창이어야 단축키가 듣는다
        self.assertTrue(QTest.qWaitForWindowActive(self.w, 3000))

    def wait(self, ok, ms=5000):
        end = time.time() + ms / 1000
        while not ok():
            self.assertLess(time.time(), end, "기다리다 시간 초과")
            app.processEvents()
            time.sleep(.002)

    def open(self, p):
        self.assertTrue(self.w.open_path(p))
        self.shown()

    def shown(self):
        self.wait(lambda: self.w._shown and self.w._shown[0] == self.w.pages)

    def red(self):
        return self.w.canvas.pictures[0].image.pixelColor(5, 5).red()

    def key(self, k):
        QTest.keyClick(self.w, k)
        app.processEvents()

    def comic(self, sizes):
        p = self.d / "c.cbz"
        with zipfile.ZipFile(p, "w") as z:
            for i, s in enumerate(sizes):
                z.writestr(f"{i:02}.png", img(*s))
        return p

    def test_open_and_turn(self):
        self.open(self.pics / "2.png")
        self.assertEqual((self.w.bar.count.text(), self.red()), ("2 / 6", 60))
        self.assertIn("300 × 200", self.w.windowTitle())
        self.key(Qt.Key.Key_Right)
        self.shown()
        self.assertEqual(self.red(), 90)
        self.key(Qt.Key.Key_End)
        self.key(Qt.Key.Key_Right)
        self.shown()
        self.assertEqual((self.w.index, self.red()), (5, 180))

    def test_bar_and_thumbs_toggle_separately_and_persist(self):
        self.open(self.pics)
        h = self.w.height()
        self.assertEqual(self.w.canvas.height(), h - T.BAR_H - T.STRIP_H)
        self.key(Qt.Key.Key_B)
        self.assertFalse(self.w.bar.isVisible())
        self.assertTrue(self.w.note.isVisible())
        self.assertEqual(self.w.canvas.height(), h - T.STRIP_H)
        self.key(Qt.Key.Key_T)
        self.assertEqual(self.w.canvas.height(), h)
        self.w.close()
        again = Config(self.d / "settings.json")
        self.assertEqual((again["show_bar"], again["show_thumbs"], again["bar_tip_seen"]), (False, False, True))

    def test_hidden_bar_peeks_at_bottom_edge(self):
        self.open(self.pics)
        h = self.w.height()
        self.w._peek_at(h - 1, True)
        self.assertFalse(self.w._peek)              # 고정돼 있으면 그대로
        self.key(Qt.Key.Key_B)
        size = self.w.canvas.size()
        self.w._peek_at(h - 1, True)
        self.assertTrue(self.w.bar.isVisible())
        self.assertEqual(self.w.canvas.size(), size)    # 그림이 흔들리지 않는다
        self.w._peek_at(h - 30, True)
        self.assertTrue(self.w.bar.isVisible())
        self.w._peek_at(h - 200, True)
        self.assertFalse(self.w.bar.isVisible())

    def test_two_pages_and_right_to_left(self):
        self.open(self.comic([(200, 300)] * 3 + [(600, 300)] + [(200, 300)] * 2))
        self.key(Qt.Key.Key_J)
        self.wait(lambda: any(self.w.wide))
        self.assertEqual(self.w.spreads, [(0,), (1, 2), (3,), (4, 5)])
        self.key(Qt.Key.Key_Left)                   # 오른쪽부터: 왼쪽 화살표가 다음
        self.shown()
        self.assertEqual((self.w.pages, len(self.w.canvas.pictures)), ((1, 2), 2))
        self.assertEqual(self.w.bar.count.text(), "2–3 / 6")
        self.w.go(5)
        self.shown()
        self.assertEqual(self.w.pages, (4, 5))
        self.w.run("next")                          # 오른쪽 단추는 이전
        self.assertEqual(self.w.pages, (3,))
        self.assertFalse(self.w.actions_["trash"].isEnabled())

    def test_bad_picture_then_next(self):
        (self.pics / "3.png").write_bytes(b"broken")
        self.open(self.pics / "3.png")
        self.assertEqual((self.w.canvas.pictures, self.w.canvas.message), ([], "이 그림을 열 수 없어요"))
        self.w.step(1)
        self.shown()
        self.assertEqual(self.red(), 120)

    def test_picture_appears_when_layout_changes(self):
        """창이 뜨고 한참 뒤에 열거나 막대를 켜고 꺼서 그림 영역 크기가 바뀌어도 그림이 보인다."""
        QTest.qWait(250)
        self.open(self.pics / "1.png")
        self.assertTrue(self.w.canvas.pictures)
        (self.pics / "1.png").write_bytes(img(4000, 3000))
        self.open(self.pics / "1.png")
        for key in ("show_bar", "show_thumbs", "show_bar", "show_thumbs"):
            self.w.toggle(key)
            self.wait(lambda: self.w._shown[2] == self.w._box().toTuple())
            shown = self.w.canvas.pictures[0].image.height()
            self.assertEqual(shown, min(self.w.canvas.height(), round(self.w.canvas.width() * .75)))

    def test_failed_open_keeps_current(self):
        self.open(self.pics / "1.png")
        self.assertFalse(self.w.open_path(self.d / "none.png"))
        (self.d / "empty").mkdir()
        self.assertFalse(self.w.open_path(self.d / "empty"))
        self.assertEqual(self.w.count, 6)

    def test_copy_does_not_overwrite(self):
        self.open(self.pics / "1.png")
        out = self.d / "out"
        out.mkdir()
        self.w.copy_into(out)
        self.w.copy_into(out)
        self.assertEqual(sorted(p.name for p in out.iterdir()), ["1 (2).png", "1.png"])

    def test_full_quality_after_zoom(self):
        (self.pics / "1.png").write_bytes(img(4000, 3000))
        self.open(self.pics / "1.png")
        self.assertFalse(self.w.canvas.pictures[0].is_full)
        self.key(Qt.Key.Key_2)
        self.wait(lambda: self.w.canvas.pictures[0].is_full)
        self.assertEqual(self.w.canvas.scale, 1.0)

    def test_bar_fits_narrow_window(self):
        for path in (self.pics, self.comic([(200, 300)] * 4)):
            self.open(path)
            for w in (1280, 1100, 900, 640, 540, 480, 420):
                self.w.resize(w, 500)
                app.processEvents()
                self.assertLessEqual(self.w.bar.layout().sizeHint().width(), w, (path.name, w))

    def test_info_panel(self):
        ex = Image.Exif()
        ex[0x010F], ex[0x0110] = "Canon", "Canon EOS R5"
        ex.get_ifd(0x8769).update({0x9003: "2026:05:04 13:20:11", 0x829A: 0.004, 0x829D: 2.8, 0x8827: 400})
        b = io.BytesIO()
        Image.new("RGB", (1600, 1000)).save(b, "JPEG", exif=ex)
        (self.pics / "1.jpg").write_bytes(b.getvalue())
        self.open(self.pics / "1.jpg")
        self.assertFalse(self.w.panel.isVisible())
        width = self.w.canvas.width()
        self.key(Qt.Key.Key_I)
        self.assertEqual(self.w.canvas.width(), width - T.INFO_W)
        self.wait(lambda: "i.camera" in dict(self.w.panel.rows))
        rows = dict(self.w.panel.rows)
        self.assertEqual((rows["i.camera"], rows["i.taken"]), ("Canon EOS R5", "2026-05-04 13:20"))
        self.assertEqual(rows["i.exposure"], "1/250s  f/2.8  ISO 400")
        self.assertIn("1600 × 1000", rows["i.dims"])
        self.w.go(1)                                # 촬영 정보가 없는 그림으로 옮기면 남지 않는다
        self.shown()
        self.assertNotIn("i.camera", dict(self.w.panel.rows))

    def test_info_values_copy_exactly(self):
        name = "아주긴파일이름_" * 8 + ".png"
        (self.pics / name).write_bytes(img())
        self.cfg["show_info"] = True
        self.open(self.pics / name)
        from owlview_app.ui.info_panel import Value
        text = self.w.panel.findChildren(Value)[0]
        self.assertGreater(text.height(), 30)           # 여러 줄로 나뉜다
        text.selectAll()
        self.assertEqual(text.createMimeDataFromSelection().text(), name)

    def web(self, sizes):
        self.open(self.comic(sizes))
        self.key(Qt.Key.Key_W)
        self.assertTrue(self.w.web.isVisible())
        self.wait(lambda: not any(s.isEmpty() for s in self.w.web.sizes))
        return self.w.web

    def test_webtoon_scrolls_through_every_page(self):
        v = self.web([(400, 2000)] * 5)
        self.assertEqual(v.tops, [i * 4000 for i in range(6)])      # 너비 800에 맞춰 두 배로 커진다
        seen = {self.w.index}
        for _ in range(60):
            self.key(Qt.Key.Key_Space)
            seen.add(self.w.index)
        self.assertEqual((seen, v.at_end()), ({0, 1, 2, 3, 4}, True))
        self.wait(lambda: v.loader.get(4, v._box()))
        self.w.go(1)
        self.assertEqual((v.y, self.w.bar.count.text()), (4000, "2 / 5"))

    def test_webtoon_keeps_place(self):
        v = self.web([(400, 1000 + 300 * i) for i in range(6)])
        self.w.go(3)
        v.scroll(500)
        part = lambda: (v.at(v.y), round((v.y - v.tops[v.at(v.y)]) / (v.tops[v.at(v.y) + 1] - v.tops[v.at(v.y)]), 3))
        before = part()
        v.zoom(1.2)
        self.assertEqual(part(), before)
        self.key(Qt.Key.Key_T)
        self.w.resize(700, 600)
        app.processEvents()
        self.assertEqual(part(), before)
        i = self.w.index
        self.w.set_layout("one")                    # 다른 보기로 바꿔도 보던 쪽 그대로
        self.shown()
        self.assertEqual((self.w.index, self.w.web.isVisible(), self.w.canvas.isVisible()), (i, False, True))

    def test_webtoon_survives_bad_page(self):
        p = self.comic([(400, 900)] * 3)
        with zipfile.ZipFile(p, "a") as z:
            z.writestr("03.png", b"broken")
        self.open(p)
        self.w.set_layout("webtoon")
        self.w.go(3)
        self.wait(lambda: 3 in self.w.web.failed)
        self.w.go(0)
        self.assertEqual(self.w.index, 0)

    def test_preview_follows_position_bar(self):
        self.open(self.comic([(200, 300)] * 9))
        pos = self.w.bar.position
        self.assertTrue(pos.isVisible())
        QTest.mouseMove(pos, pos.rect().center())
        pos.hovered.emit(pos.page_at(pos.width() / 2), pos.width() // 2)
        self.assertEqual((self.w.preview.isVisible(), self.w.preview.index), (True, 4))
        self.wait(self.w.preview._picture)
        app.processEvents()
        self.assertLessEqual(self.w.preview.geometry().bottom(), self.w.height() - T.BAR_H)
        pos.hovered.emit(-1, 0)
        self.assertFalse(self.w.preview.isVisible())

    def test_full_screen_has_position_bar_for_photos(self):
        self.open(self.pics)
        self.assertFalse(self.w.bar.position.isVisible())
        self.w.toggle_full()
        self.w._peek_at(self.w.height() - 1, True)
        self.assertTrue(self.w.bar.position.isVisible())
        self.assertFalse(self.w.strip.isVisible())
        self.w.toggle_full()
        self.assertFalse(self.w.bar.position.isVisible())

    def test_ends_disable_buttons(self):
        self.open(self.pics / "1.png")
        b = self.w.bar.b
        self.assertEqual((b["prev"].isEnabled(), b["next"].isEnabled()), (False, True))
        self.w.go(5)
        self.assertEqual((b["prev"].isEnabled(), b["next"].isEnabled()), (True, False))
        self.open(self.comic([(200, 300)] * 5))
        self.key(Qt.Key.Key_J)                      # 오른쪽부터: 첫 쪽에서는 오른쪽 단추가 꺼진다
        self.assertEqual((b["prev"].isEnabled(), b["next"].isEnabled()), (True, False))

    def test_photo_and_comic_remember_layout_separately(self):
        comic = self.comic([(200, 300)] * 5)
        self.open(comic)
        self.w.set_layout("two")
        self.open(self.pics)
        self.assertEqual((self.w.layout_, self.w.bar.layouts.isHidden()), ("one", True))
        self.open(comic)
        self.assertEqual((self.w.layout_, self.w.bar.layouts.isHidden()), ("two", False))

    def test_strip_fills_at_both_ends(self):
        for i in range(7, 41):
            (self.pics / f"{i}.png").write_bytes(img())
        self.open(self.pics / "1.png")
        for i in (0, 20, 39):
            self.w.go(i)
            cells = [r for _, r in self.w.strip.cells()]
            self.assertLessEqual(min(r.left() for r in cells), 14, i)
            self.assertGreaterEqual(max(r.right() for r in cells), self.w.strip.width() - 14, i)

    def test_bad_picture_disables_view_tools(self):
        (self.pics / "3.png").write_bytes(b"broken")
        self.open(self.pics / "3.png")
        self.assertFalse(self.w.actions_["rotate"].isEnabled() or self.w.bar.modes.isEnabled())
        self.assertTrue(self.w.actions_["trash"].isEnabled())
        self.wait(lambda: 2 in self.w.strip.failed)
        self.w.step(1)
        self.shown()
        self.assertTrue(self.w.actions_["rotate"].isEnabled())

    def test_empty_bar_has_only_full_and_menu(self):
        left = {n for n, b in self.w.bar.b.items() if not b.isHidden()}
        self.assertEqual(left, {"full", "menu"})
        self.assertTrue(self.w.folder_button.isVisible())

    def test_every_icon_draws(self):
        from owlview_app.ui.icons import SHAPES, icon
        for name in SHAPES:
            im = icon(name, "#ffffff").toImage()
            self.assertTrue(any(im.pixelColor(x, y).alpha() for x in range(20) for y in range(20)), name)

    def test_languages_have_same_keys(self):
        self.assertEqual(i18n._load("ko").keys(), i18n._load("en").keys())

    def test_copy_uses_the_original_size(self):
        big = self.d / "big"
        big.mkdir()
        (big / "a.png").write_bytes(img(3000, 2000))
        self.open(big)
        self.assertLess(self.w.canvas.pictures[0].image.width(), 3000)
        with patch("owlview_app.ui.window.QGuiApplication.clipboard") as clip:      # 실제 클립보드는 건드리지 않는다
            self.w.copy_image()
        self.assertEqual(clip().setImage.call_args[0][0].width(), 3000)

    def test_menu_has_settings_and_version_items(self):
        shown = [a.text() for a in self.w.menu.actions() if a.isVisible()]
        for name in ("settings", "update", "about", "quit"):
            self.assertIn(i18n.tr(name), shown)
        self.w.actions_["auto_update"].trigger()
        self.assertFalse(self.cfg["update_check"])

    def test_animated_picture_plays_and_stops(self):
        frames = [Image.new("RGB", (300, 200), (c, 0, 0)) for c in (10, 120, 240)]
        for name in ("0.gif", "0.webp"):
            with self.subTest(name):
                kw = {"lossless": True} if name.endswith("webp") else {}
                frames[0].save(self.pics / name, save_all=True, append_images=frames[1:], duration=30, loop=0, **kw)
                self.open(self.pics / name)
                seen = set()

                def all_seen():
                    seen.add(self.red() // 60)
                    return len(seen) == 3
                self.wait(all_seen)
                self.w.zoom(1.5)
                scale = self.w.canvas.scale
                seen.clear()
                self.wait(all_seen)                 # 확대해도 이어서 움직이고 배율이 그대로다
                self.assertEqual(self.w.canvas.scale, scale)
                self.w.canvas.set_mode("fit")
                self.w.resize(500, 340)             # 창보다 커서 줄여 읽는 경우
                self.wait(lambda: self.w.canvas.pictures[0].image.width() <= 500)
                self.w.go(self.w.count - 1)
                self.shown()
                self.assertIsNone(self.w._movie)
                self.assertEqual(self.red(), 180)
                (self.pics / name).unlink()         # 파일을 붙잡고 있지 않다

    def test_comic_opens_where_reading_stopped(self):
        a = self.comic([(200, 300)] * 6)
        self.open(a)
        self.w.go(3)
        self.open(self.pics)
        self.open(a)
        self.assertEqual(self.w.index, 3)
        self.assertIn("4", self.w.note.text())
        self.assertNotIn("c.cbz", str(self.cfg["comic_pages"]))
        self.w.close()
        self.assertEqual(len(Config(self.d / "settings.json")["comic_pages"]), 1)
        self.w.open_path(a)
        self.w.go(5)                                # 끝까지 읽었으면 처음부터
        self.w.open_path(self.pics)
        self.w.open_path(a)
        self.assertEqual(self.w.index, 0)
        self.w.go(2)
        self.w.open_path(a)                         # 보던 만화를 다시 열어도 그 쪽
        self.assertEqual(self.w.index, 2)
        self.w._close_source()
        self.assertEqual(Config(self.d / "none.json")["comic_pages"], {})

    def test_next_and_previous_comic(self):
        data = self.comic([(200, 300)] * 2).read_bytes()
        (self.d / "c.cbz").unlink()
        for n in ("book 2.cbz", "book 10.zip", "book 1.cbz"):
            (self.d / n).write_bytes(data)
        self.open(self.d / "book 2.cbz")
        self.w.step(1)
        self.assertFalse(self.w.note.isVisible())
        self.w.step(1)
        self.assertEqual(self.w.note.text(), i18n.tr("comic_end"))
        self.key(Qt.Key.Key_BracketRight)
        self.assertEqual((self.w.source.path.name, self.w.index), ("book 10.zip", 0))
        self.key(Qt.Key.Key_BracketRight)
        self.assertEqual(self.w.note.text(), i18n.tr("last_comic"))
        self.key(Qt.Key.Key_BracketLeft)
        self.key(Qt.Key.Key_BracketLeft)
        self.assertEqual(self.w.source.path.name, "book 1.cbz")
        self.open(self.pics)
        self.assertFalse(self.w.actions_["next_comic"].isVisible())

    def test_double_click_and_hidden_cursor(self):
        self.open(self.pics)
        QTest.mouseDClick(self.w.canvas, Qt.MouseButton.LeftButton)
        self.assertTrue(self.w.isFullScreen())
        self.w._hide_cursor()
        self.assertEqual(self.w.canvas.cursor().shape(), Qt.CursorShape.BlankCursor)
        QTest.mouseDClick(self.w.canvas, Qt.MouseButton.LeftButton)
        self.assertFalse(self.w.isFullScreen())
        self.assertNotEqual(self.w.canvas.cursor().shape(), Qt.CursorShape.BlankCursor)
        self.w._hide_cursor()
        self.assertNotEqual(self.w.canvas.cursor().shape(), Qt.CursorShape.BlankCursor)

    def test_reveal_selects_the_file(self):
        self.open(self.pics / "2.png")
        with patch("owlview_app.ui.window.subprocess.Popen") as run:
            self.w.reveal()
        self.assertIn(f'/select,"{self.pics / "2.png"}"', run.call_args[0][0])


if __name__ == "__main__":
    unittest.main()
