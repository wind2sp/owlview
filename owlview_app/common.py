"""경로와 설정."""
from __future__ import annotations

import copy
import json
import os
import sys
from pathlib import Path

APP_ID = "NINEROW.Owlview"
NAME = "Owlview"
CONFIG_DIR = Path(os.environ.get("APPDATA", Path.home())) / NAME
LOCAL_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home())) / NAME
REPO = "https://github.com/wind2sp/owlview"
CONTACT = "wind2sp@9rowpar.com"

DEFAULTS = {
    "lang": "",
    "show_bar": True,           # 아래 막대
    "show_thumbs": True,        # 썸네일 띠
    "bar_tip_seen": False,      # 막대를 처음 끌 때 한 번만 알린다
    "mode": "fit",              # fit · actual · width
    "layout": "one",            # one · two · webtoon
    "comic_layout": "one",      # 압축 파일은 보기 방식을 따로 기억한다
    "show_info": False,
    "right_to_left": False,
    "size": [1280, 800],
    "maximized": False,
    "copy_folder": "",
    "comic_pages": {},          # 만화마다 읽던 쪽. 파일 이름 대신 경로를 바꾼 값으로 적는다
    "update_check": True,       # 하루 한 번 새 버전 확인
    "last_check": "",
    "skip_version": "",
}


def resource(*parts: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
    return base.joinpath(*parts)


class Config(dict):
    def __init__(self, path: Path | None = None):
        super().__init__(copy.deepcopy(DEFAULTS))
        self.path = path or CONFIG_DIR / "settings.json"
        try:
            data = json.loads(self.path.read_text("utf-8"))
            # 손으로 고쳐 형이 달라진 값은 기본값을 쓴다
            self.update({k: v for k, v in data.items() if k in DEFAULTS and type(v) is type(DEFAULTS[k])})
        except (OSError, ValueError, AttributeError):
            pass

    def save(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(dict(self), ensure_ascii=False, indent=2), "utf-8")
            os.replace(tmp, self.path)
        except OSError:
            pass


def long_path(path) -> str:
    """PROGRA~1 같은 짧은 이름을 원래 긴 이름으로 편다."""
    if sys.platform == "win32" and "~" in str(path):
        import ctypes
        buf = ctypes.create_unicode_buffer(32768)
        if ctypes.windll.kernel32.GetLongPathNameW(str(path), buf, 32768):
            return buf.value
    return str(path)


def human_size(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f}{unit}" if unit == "B" else f"{n:.1f}{unit}"
        n /= 1024
    return ""
