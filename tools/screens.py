r"""README·Store용 화면 찍기.   python tools/screens.py <폴더> [언어…]

창을 화면에 보이지 않게 그린 뒤 제목 표시줄을 붙인다. 예시 사진과 만화는 tools/samples(직접 그린 것)이고,
설정과 예시 폴더는 임시 폴더에 만든다. 경로는 지어낸 것으로 바꿔 찍는다.
"""
import os
import sys
import tempfile
import time
import zipfile
from pathlib import Path

os.environ.setdefault("QT_SCALE_FACTOR", "1.25")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from PIL import Image
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QApplication

from owlview_app import i18n
from owlview_app.common import Config
from owlview_app.ui import dialogs, theme, window

SAMPLES = ROOT / "tools" / "samples"
BOOK = {"ko": "바다 등대 02.cbz", "en": "Lighthouse 02.cbz", "ja": "海の灯台 02.cbz", "zh": "海边灯塔 02.cbz"}
PLACE = {"ko": r"D:\사진\여행", "en": r"D:\Photos\Trip", "ja": r"D:\写真\旅行", "zh": r"D:\照片\旅行"}
app = QApplication([])
app.setStyleSheet(theme.MENU_QSS)


def pump(ok=lambda: True, least=.4):
    t = time.time()
    while time.time() - t < least or not ok():
        assert time.time() - t < 20, "그림이 나오지 않음"
        app.processEvents()
        time.sleep(.005)


def titled(w) -> QImage:
    """창 그림 위에 Windows 11 모양 제목 표시줄을 붙인다."""
    body, bar = w.grab(), 32
    d = body.devicePixelRatio()
    img = QImage(body.width(), body.height() + round(bar * d), QImage.Format.Format_RGB32)
    img.setDevicePixelRatio(d)
    img.fill(QColor(theme.BAR))
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    p.drawPixmap(0, bar, body)
    icon = QPixmap(str(ROOT / "assets/app_small.png"))
    p.drawPixmap(QRect(10, 8, 16, 16), icon)
    p.setPen(QColor(theme.TEXT))
    f = QFont(app.font())
    f.setPixelSize(12)
    p.setFont(f)
    p.drawText(QRect(34, 0, w.width() - 200, bar), Qt.AlignmentFlag.AlignVCenter, w.windowTitle())
    p.setPen(QPen(QColor(theme.TEXT), 1))
    x = w.width() - 23
    p.drawLine(x - 5, 11, x + 5, 21)
    p.drawLine(x - 5, 21, x + 5, 11)
    p.drawRect(x - 51, 11, 10, 10)
    p.drawLine(x - 97, 16, x - 87, 16)
    p.end()
    return img


def shoot(lang: str, out: Path, tmp: Path):
    i18n.set_lang(lang)
    theme.set_font(app, lang)
    window.long_path = lambda _: PLACE[lang]

    def make(size, **kw):
        c = Config(tmp / f"{lang}{time.time()}.json")
        c.update(size=list(size), **kw)
        w = window.Window(c)
        w.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
        w.show()
        return w

    def save(w, name):
        titled(w).save(str(out / f"{name}-{lang}.png"))

    def ready(w):
        pump(lambda: w._shown and w._shown[0] == w.pages, .8)

    photos, size = tmp / "photos", (1180, 718)
    book = tmp / BOOK[lang]
    with zipfile.ZipFile(book, "w") as z:
        for i, p in enumerate(sorted(SAMPLES.glob("m*.png"))):
            z.write(p, p.name)
    w = make(size)
    w.open_path(photos / "DSC_0421.jpg")
    ready(w)
    save(w, "photo")
    w.toggle("show_info")
    w.go(2)
    ready(w)
    save(w, "info")
    for name, d in (("about", dialogs.About(w)), ("update", dialogs.NewVersion(w, {"version": "0.2.0", "date": "2027-01-15"},
                                                  [i18n.tr("webtoon"), i18n.tr("empty_sub")]))):
        d.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
        d.show()
        pump(least=.1)
        d.grab().save(str(out / f"{name}-{lang}.png"))
        d.close()
    w.menu.ensurePolished()
    w.menu.adjustSize()
    w.menu.grab().save(str(out / f"menu-{lang}.png"))
    w.close()
    w = make(size, comic_layout="two", right_to_left=True)
    w.open_path(book)
    ready(w)
    w.step(1)
    ready(w)
    save(w, "comic")
    w.close()
    w = make(size, comic_layout="webtoon")
    w.open_path(book)
    pump(least=.8)
    w.web.scroll(560)
    pump(least=.8)
    save(w, "webtoon")
    w.close()


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        photos = Path(d) / "photos"
        photos.mkdir()
        ex = Image.Exif()
        ex[0x010F], ex[0x0110] = "Owl", "Sample Camera"
        ex.get_ifd(0x8769).update({0x9003: "2026:05:04 13:20:11", 0x829A: .004, 0x829D: 8.0, 0x8827: 200,
                                   0x920A: 24.0, 0xA434: "24-70mm F2.8"})
        for k in range(1, 11):
            with Image.open(SAMPLES / f"p{k:02}.jpg") as im:
                im.save(photos / f"DSC_{420 + k:04}.jpg", quality=92, exif=ex)
        for lang in sys.argv[2:] or theme.FONTS:
            shoot(lang, out, Path(d))


if __name__ == "__main__":
    main()
