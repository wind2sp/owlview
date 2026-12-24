r"""Store 스크린샷 (1920x1080, 언어마다 4장).   python packaging\msix\store_listing\make_screenshots.py [언어…]

tools/screens.py가 1.5배로 찍은 창을 한 단 어두운 종이색 바탕 가운데에 앉힌다. 글자는 넣지 않는다.
--readme를 붙이면 README용 그림(docs/screens)도 같이 만든다."""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
SHOTS = ("photo", "comic", "info", "webtoon")


def main() -> None:
    args = sys.argv[1:]
    langs = [a for a in args if a != "--readme"] or ["ko", "en", "ja", "zh"]
    with tempfile.TemporaryDirectory() as d:
        subprocess.run([sys.executable, str(ROOT / "tools" / "screens.py"), d, *langs], check=True, creationflags=NOWIN,
                       env=dict(os.environ, QT_SCALE_FACTOR="1.36"))
        for lang in langs:
            out = HERE / "screenshots" / lang
            out.mkdir(parents=True, exist_ok=True)
            for i, name in enumerate(SHOTS, 1):
                win = Image.open(Path(d) / f"{name}-{lang}.png").convert("RGB")
                page = Image.new("RGB", (1920, 1080), (233, 230, 221))
                x, y = (1920 - win.width) // 2, (1080 - win.height) // 2
                assert x > 0 and y > 0, win.size
                ImageDraw.Draw(page).rectangle([x - 1, y - 1, x + win.width, y + win.height], outline=(150, 146, 136))
                page.paste(win, (x, y))
                page.save(out / f"{i}-{name}.png", optimize=True)
                if "--readme" in args and name in ("photo", "comic") and lang in ("ko", "en"):
                    (ROOT / "docs/screens").mkdir(exist_ok=True)
                    win.save(ROOT / "docs/screens" / f"{name}-{lang}.png", optimize=True)


if __name__ == "__main__":
    main()
