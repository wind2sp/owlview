import io
import sys
import threading
import unittest
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PIL import Image
from PySide6.QtCore import QSize

from owlview_app.decode import DecodeError, decode
from owlview_app.loader import Loader
from owlview_app.source import SourceError, natural_key, open_source
from owlview_app.spreads import pair_pages, screen_order


def img(fmt="PNG", size=(40, 20), color=(200, 30, 30), **kw):
    b = io.BytesIO()
    Image.new("RGB", size, color).save(b, fmt, **kw)
    return b.getvalue()


class Sources(unittest.TestCase):
    def setUp(self):
        t = TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name)

    def test_natural_order(self):
        self.assertEqual(sorted(["10.png", "2.png", "b/1.png", "a/12.png", "a/3.png"], key=natural_key),
                         ["2.png", "10.png", "a/3.png", "a/12.png", "b/1.png"])

    def test_folder_starts_at_opened_file(self):
        for n in ("10.png", "2.PNG", "1.png"):
            (self.d / n).write_bytes(img())
        (self.d / "memo.txt").write_text("x")
        s, i = open_source(self.d / "10.png")
        self.assertEqual((s.names, i), (["1.png", "2.PNG", "10.png"], 2))

    def test_unsupported_and_missing(self):
        (self.d / "a.txt").write_text("x")
        for n in ("a.txt", "none.png"):
            with self.assertRaises(SourceError):
                open_source(self.d / n)

    def test_zip_cp949_junk_order(self):
        p = self.d / "만화.cbz"
        with zipfile.ZipFile(p, "w") as z:
            for n in ("AAAA10.png", "AAAA2.png", "__MACOSX/._1.png", "info.txt"):
                z.writestr(n, img())
        # 옛 한국어 프로그램처럼 UTF-8 표시 없이 CP949 바이트로 적힌 이름
        p.write_bytes(p.read_bytes().replace(b"AAAA", "한글".encode("cp949")))
        s, _ = open_source(p)
        self.addCleanup(s.close)
        self.assertEqual(s.names, ["한글2.png", "한글10.png"])
        self.assertEqual(decode(s.read(0)).full, QSize(40, 20))

    def test_broken_zip(self):
        p = self.d / "bad.zip"
        p.write_bytes(b"not a zip")
        with self.assertRaises(SourceError):
            open_source(p)


class Decode(unittest.TestCase):
    def test_formats(self):
        for f in ("JPEG", "PNG", "GIF", "WEBP", "BMP", "TIFF", "AVIF", "JPEG2000"):
            with self.subTest(f):
                p = decode(img(f))
                self.assertEqual(p.full, QSize(40, 20))
                c = p.image.pixelColor(20, 10)
                self.assertGreater(c.red(), 150)
                self.assertLess(c.blue(), 90)

    def test_scaled_not_enlarged(self):
        self.assertEqual(decode(img("JPEG", (400, 200)), QSize(100, 100)).image.size(), QSize(100, 50))
        self.assertEqual(decode(img(), QSize(1000, 1000)).image.size(), QSize(40, 20))

    def test_exif_rotation(self):
        ex = Image.Exif()
        ex[0x0112] = 6
        for fmt in ("JPEG", "AVIF"):
            with self.subTest(fmt):
                p = decode(img(fmt, (400, 200), exif=ex), QSize(100, 100))
                self.assertEqual((p.full, p.image.size()), (QSize(200, 400), QSize(50, 100)))

    def test_damaged(self):
        with self.assertRaises(DecodeError):
            decode(b"\x89PNG broken")


class Loading(unittest.TestCase):
    class Src:
        def __init__(self, n):
            self.names = [str(i) for i in range(n)]
            self.reads = []

        def read(self, i):
            self.reads.append(i)
            return b"broken" if i == 2 else img()

    def run_loader(self, current, direction, expect, **kw):
        s, got, ev = self.Src(6), {}, threading.Event()

        def ready(i, r):
            got[i] = r
            if len(got) == expect:
                ev.set()
        ld = Loader(s, ready, workers=1, **kw)
        self.addCleanup(ld.close)
        ld.request(current, None, direction)
        self.assertTrue(ev.wait(10))
        return s, got, ld

    def test_priority_and_error(self):
        s, got, ld = self.run_loader([1], 1, 5)
        self.assertEqual(s.reads, [1, 2, 3, 4, 0])
        self.assertIsInstance(got[2], DecodeError)
        self.assertIsNotNone(ld.get(1, None))

    def test_backward(self):
        s, _, _ = self.run_loader([4], -1, 5)
        self.assertEqual(s.reads, [4, 3, 2, 1, 5])

    def test_budget(self):
        _, _, ld = self.run_loader([3], 1, 3, budget=1)
        self.assertEqual(len(ld._done), 1)


class Spreads(unittest.TestCase):
    def test_pairs(self):
        f, w = False, True
        self.assertEqual(pair_pages([f] * 5), [(0,), (1, 2), (3, 4)])
        self.assertEqual(pair_pages([f] * 4, cover=False), [(0, 1), (2, 3)])
        self.assertEqual(pair_pages([f, f, w, f, f]), [(0,), (1,), (2,), (3, 4)])
        self.assertEqual(pair_pages([]), [])
        self.assertEqual(screen_order((1, 2), True), (2, 1))


if __name__ == "__main__":
    unittest.main()
