"""자체 점검 (--selftest): 빌드 끝과 자동 업데이트(받은 새 exe)에서 돌린다. 0 = 통과.

결과는 %LOCALAPPDATA%\\Owlview\\selftest.log. 사용자 설정과 레지스트리는 건드리지 않는다."""
from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import time
import traceback
import zipfile
from pathlib import Path


def run() -> int:
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from . import __version__, i18n, shell, store, updater
    from .common import LOCAL_DIR, Config, resource
    log, ok = [f"Owlview {__version__}  packaged={store.IS_PACKAGED} {store.aumid()}"], True

    def assets():
        ico = resource("assets", "app.ico").read_bytes()
        assert int.from_bytes(ico[4:6], "little") >= 9, "app.ico sizes"
        for n in ("app.png", "app_small.png"):
            assert resource("assets", n).is_file(), n
        if getattr(sys, "frozen", False):
            for n in ("LICENSE", "NOTICE", "THIRD_PARTY_NOTICES.md", "licenses"):
                assert resource(n).exists(), n

    def exe_icon():
        if sys.platform == "win32" and getattr(sys, "frozen", False):
            import ctypes
            assert ctypes.windll.shell32.ExtractIconExW(sys.executable, -1, None, None, 0) > 0, "no icon in exe"

    def locales():
        tables = {n: json.loads(resource("owlview_app", "locales", f"{n}.json").read_text("utf-8")) for n in i18n.LANGS}
        for n, t in tables.items():
            assert set(t) == set(tables["ko"]), (n, set(t) ^ set(tables["ko"]))

    def formats():
        """배포본에 그림 형식 플러그인과 Pillow가 빠짐없이 들었는지 실제로 읽어 본다."""
        from PIL import Image
        from PySide6.QtCore import QSize
        from .decode import decode
        im = Image.new("RGB", (64, 40), (200, 120, 40))
        for fmt in ("JPEG", "PNG", "GIF", "WEBP", "BMP", "TIFF", "ICO", "TGA", "AVIF", "JPEG2000", "DDS"):
            b = io.BytesIO()
            im.save(b, fmt, **({"sizes": [(32, 32)]} if fmt == "ICO" else {}))
            assert not decode(b.getvalue(), QSize(32, 32)).image.isNull(), fmt
        for fmt in ("GIF", "WEBP"):
            b = io.BytesIO()
            im.save(b, fmt, save_all=True, append_images=[Image.new("RGB", (64, 40))], duration=50)
            assert decode(b.getvalue()).animated, f"animated {fmt}"
        svg = b'<svg xmlns="http://www.w3.org/2000/svg" width="20" height="10"><rect width="20" height="10"/></svg>'
        assert decode(svg).full == QSize(20, 10), "SVG"

    def window():
        from PIL import Image
        from PySide6.QtWidgets import QApplication
        from .ui import icons
        from .ui.dialogs import About, NewVersion
        from .ui.window import Window
        qapp = QApplication.instance() or QApplication(sys.argv[:1])
        i18n.set_lang("ko")
        for n in icons.SHAPES:
            assert not icons.icon(n, "#fff").isNull(), n
        with tempfile.TemporaryDirectory() as d:
            b = io.BytesIO()
            Image.new("RGB", (300, 200), (200, 30, 30)).save(b, "JPEG")
            book = Path(d) / "만화.cbz"
            with zipfile.ZipFile(book, "w") as z:
                for i in range(1, 4):
                    z.writestr(f"{i}.jpg", b.getvalue())
            w = Window(Config(Path(d) / "settings.json"))
            try:
                w.show()
                assert w.open_path(book) and w.count == 3
                end = time.time() + 20
                while not w.canvas.pictures:
                    assert time.time() < end, "picture not shown"
                    qapp.processEvents()
                    time.sleep(.005)
                About(w)
                NewVersion(w, {"version": "9.9.9"}, ["a"])
            finally:
                w.close()

    def store_mode():
        exe = Path(sys.executable)
        if "\\WindowsApps\\" not in str(exe) and not (exe.parent.parent / "AppxManifest.xml").is_file():
            assert not store.IS_PACKAGED, "unpackaged run detected as packaged"
        saved, keep = store.IS_PACKAGED, shell._set

        def no_registry(*_):
            raise AssertionError("registry written in Store mode")
        store.IS_PACKAGED, shell._set = True, no_registry
        try:
            assert not updater.supported()
            shell.register()
        finally:
            store.IS_PACKAGED, shell._set = saved, keep

    def update_cleanup():
        saved = updater.UPDATE_DIR
        with tempfile.TemporaryDirectory() as d:
            updater.UPDATE_DIR = Path(d)
            try:
                now = time.time()
                old, new = Path(d) / "old-setup.exe", Path(d) / "new-setup.exe"
                for p, t in ((old, now - 60), (new, now + 5)):
                    p.write_bytes(b"x")
                    os.utime(p, (t, t))
                updater.cleanup(now)
                assert not old.exists() and new.exists()
            finally:
                updater.UPDATE_DIR = saved
        import ssl
        ssl.create_default_context()            # 업데이트 확인에 쓰는 HTTPS

    for step in (assets, exe_icon, locales, formats, window, store_mode, update_cleanup):
        try:
            step()
            log.append(f"ok   {step.__name__}")
        except Exception:
            ok = False
            log.append(f"FAIL {step.__name__}\n{traceback.format_exc()}")
    text = "\n".join(log) + "\n"
    try:
        LOCAL_DIR.mkdir(parents=True, exist_ok=True)
        (LOCAL_DIR / "selftest.log").write_text(text, "utf-8")
    except OSError:
        pass
    if sys.stdout:
        print(text)
    return 0 if ok else 1
