"""그림 묶음 — 폴더 또는 ZIP/CBZ 안의 그림을 자연스러운 순서로 늘어놓고 바이트를 읽는다."""
from __future__ import annotations

import os
import re
import zipfile
from pathlib import Path

from . import names

QT_SUFFIXES = {".jpg", ".jpeg", ".jfif", ".png", ".gif", ".webp", ".bmp", ".tif", ".tiff", ".svg", ".ico", ".tga"}
PIL_SUFFIXES = {".avif", ".psd", ".jp2", ".dds"}
IMAGE_SUFFIXES = QT_SUFFIXES | PIL_SUFFIXES
ARCHIVE_SUFFIXES = {".zip", ".cbz"}
MAX_ENTRY = 512 << 20           # 압축 파일 속 그림 하나의 한도(압축 폭탄 막기)
_NUM = re.compile(r"(\d+)")


class SourceError(Exception):
    pass


def natural_key(name: str):
    """2.jpg가 10.jpg보다 앞에 오는 순서. 폴더 단위로 먼저 비교한다."""
    return [[(0, int(t), "") if t.isdecimal() else (1, 0, t) for t in _NUM.split(part) if t]
            for part in name.casefold().replace("\\", "/").split("/")]


def is_image(name: str) -> bool:
    return os.path.splitext(name)[1].lower() in IMAGE_SUFFIXES


def is_archive(path: str | Path) -> bool:
    return os.path.splitext(str(path))[1].lower() in ARCHIVE_SUFFIXES


class FolderSource:
    is_archive = False

    def __init__(self, folder: str | Path):
        self.path = Path(folder)
        try:
            with os.scandir(self.path) as it:
                found = [e.name for e in it if is_image(e.name) and not names.is_junk(e.name) and e.is_file()]
        except OSError as ex:
            raise SourceError(str(ex)) from ex
        self.names = sorted(found, key=natural_key)

    def file_path(self, i: int) -> Path:
        return self.path / self.names[i]

    def read(self, i: int) -> bytes:
        try:
            return self.file_path(i).read_bytes()
        except OSError as ex:
            raise SourceError(str(ex)) from ex

    def close(self):
        pass


class ZipSource:
    is_archive = True

    def __init__(self, path: str | Path):
        self.path = Path(path)
        try:
            self._zip = zipfile.ZipFile(self.path)
        except (OSError, zipfile.BadZipFile) as ex:
            raise SourceError(str(ex)) from ex
        items = []
        for info in self._zip.infolist():
            name, _ = names.fix_zip_name(info.orig_filename, bool(info.flag_bits & 0x800))
            if not info.is_dir() and is_image(name) and not names.is_junk(name):
                items.append((name, info))
        items.sort(key=lambda x: natural_key(x[0]))
        self.names = [n for n, _ in items]
        self._infos = [i for _, i in items]

    def file_path(self, i: int) -> None:
        return None

    def read(self, i: int) -> bytes:
        info = self._infos[i]
        if info.flag_bits & 1:
            raise SourceError("encrypted")
        if info.file_size > MAX_ENTRY:
            raise SourceError("too large")
        try:
            with self._zip.open(info) as f:
                return f.read(MAX_ENTRY)
        except Exception as ex:             # 손상·미지원 압축 방식은 그 그림만 실패로 둔다
            raise SourceError(str(ex)) from ex

    def close(self):
        self._zip.close()


def next_archive(path: str | Path, d: int) -> Path | None:
    """같은 폴더에서 이름순으로 다음(d=1)·이전(d=-1) 압축 파일."""
    p = Path(path)
    try:
        with os.scandir(p.parent) as it:
            found = {e.name for e in it if is_archive(e.name) and not names.is_junk(e.name) and e.is_file()}
    except OSError:
        return None
    order = sorted(found | {p.name}, key=natural_key)
    k = order.index(p.name) + d
    return p.parent / order[k] if 0 <= k < len(order) else None


def open_source(path: str | Path):
    """파일·폴더·압축 파일을 연다. (묶음, 처음 보여 줄 번호)."""
    p = Path(path)
    if p.is_dir():
        return FolderSource(p), 0
    if not p.is_file():
        raise SourceError(f"not found: {p}")
    if is_archive(p):
        return ZipSource(p), 0
    src = FolderSource(p.parent)
    low = p.name.casefold()
    for i, n in enumerate(src.names):
        if n.casefold() == low:
            return src, i
    raise SourceError(f"unsupported: {p.name}")
