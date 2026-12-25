"""배포 구성: 목록이 여러 곳에서 같은지, 자동 업데이트가 받은 파일을 제대로 가려내는지."""
import hashlib
import http.server
import json
import os
import re
import sys
import threading
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from owlview_app import __version__, i18n, shell, updater


class ReleaseTest(unittest.TestCase):
    def test_same_keys_and_variables_in_every_language(self):
        t = {n: json.loads((ROOT / "owlview_app/locales" / f"{n}.json").read_text("utf-8")) for n in i18n.LANGS}
        for n in t:
            self.assertEqual(set(t[n]), set(t["ko"]), n)
            for k in t[n]:
                if k != "mp":                   # 화소 단위는 언어마다 다른 변수를 쓴다
                    self.assertEqual(set(re.findall(r"{\w+}", t[n][k])), set(re.findall(r"{\w+}", t["ko"][k])), (n, k))

    def test_every_key_used_in_code_exists(self):
        ko = json.loads((ROOT / "owlview_app/locales/ko.json").read_text("utf-8"))
        used = {k for f in (ROOT / "owlview_app").rglob("*.py")
                for k in re.findall(r'\btr\("([\w.]+)"', f.read_text("utf-8"))}
        self.assertEqual(used - set(ko), set())

    def test_uninstaller_removes_the_same_types(self):
        nsi = (ROOT / "packaging/installer/owlview.nsi").read_text("utf-8")
        self.assertEqual(dict(re.findall(r'!insertmacro OwlviewUnregExt "(\.\w+)" "([\w.]+)"', nsi)), shell.TYPES)

    def test_medium_icon_scales_as_a_whole(self):
        """Store 로고는 중간 그림을 크게 그려 쓴다. 0.1.1에서는 얼굴만 64px 크기로 남았다."""
        sys.path.insert(0, str(ROOT / "assets"))
        import make_icon
        from PIL import Image, ImageChops, ImageStat
        def on_white(im):
            return Image.alpha_composite(Image.new("RGBA", im.size, "white"), im).convert("RGB")
        base = on_white(make_icon.medium(64).done())
        large = on_white(make_icon.medium(256).done()).resize((64, 64), Image.LANCZOS)
        diff = ImageStat.Stat(ImageChops.difference(base, large)).mean
        self.assertLess(max(diff), 6)

    def test_release_notes_exist(self):
        notes = json.loads((ROOT / f"docs/release-notes/{__version__}.json").read_text("utf-8"))
        self.assertEqual(set(notes), set(i18n.LANGS))
        self.assertTrue((ROOT / f"docs/release-notes/{__version__}.md").is_file())


class UpdaterTest(unittest.TestCase):
    def setUp(self):
        t = TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name)
        root = str(self.d)

        class Handler(http.server.SimpleHTTPRequestHandler):
            def __init__(self, *a):
                super().__init__(*a, directory=root)

            def log_message(self, *_):
                pass
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        self.base = f"http://127.0.0.1:{srv.server_port}/"
        self.data = b"new version" * 1000
        (self.d / "a.zip").write_bytes(self.data)
        self.addCleanup(setattr, updater, "UPDATE_DIR", updater.UPDATE_DIR)
        updater.UPDATE_DIR = self.d / "update"
        os.environ["OWLVIEW_UPDATE_URL"] = self.base + "version.json"
        self.addCleanup(os.environ.pop, "OWLVIEW_UPDATE_URL")

    def info(self, **kw):
        f = {"url": self.base + "a.zip", "size": len(self.data), "sha256": hashlib.sha256(self.data).hexdigest(), **kw}
        return {"version": "9.0.0", "files": {"win": f}}

    def test_download_checks_size_and_hash(self):
        (self.d / "version.json").write_text(json.dumps(self.info()))
        info = updater.fetch_info()
        self.assertTrue(updater.is_newer(info))
        self.assertEqual(updater.download(info).read_bytes(), self.data)
        for bad in ({"sha256": "0" * 64}, {"size": 5}, {"url": "http://example.com/a.zip"}):
            with self.assertRaises(updater.UpdateError):
                updater.download(self.info(**bad))

    def test_versions(self):
        self.assertFalse(updater.is_newer({"version": __version__}))
        self.assertTrue(updater.is_newer({"version": "0.10.0"}, "0.9.9"))
        self.assertFalse(updater.supported())   # 파이썬으로 돌릴 때는 쓰지 않는다


if __name__ == "__main__":
    unittest.main()
