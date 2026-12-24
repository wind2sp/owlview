"""그림 읽기 — 보여 줄 크기에 맞춰 바로 줄여 읽는다. Qt가 못 읽는 형식만 Pillow를 부른다."""
from __future__ import annotations

import io
from dataclasses import dataclass

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QSize, Qt
from PySide6.QtGui import QColorSpace, QImage, QImageIOHandler, QImageReader

QImageReader.setAllocationLimit(1024)       # MB
_ROT90 = QImageIOHandler.Transformation.TransformationRotate90


class DecodeError(Exception):
    pass


@dataclass
class Picture:
    image: QImage
    full: QSize                 # 회전 정보를 적용한 원본 크기
    animated: bool = False      # 움직이는 GIF·WebP

    @property
    def is_full(self) -> bool:
        return self.image.size() == self.full


def fit(full: QSize, box: QSize | None) -> QSize:
    """box 안에 들어가는 크기. 원본보다 키우지 않는다."""
    if box is None or (full.width() <= box.width() and full.height() <= box.height()):
        return QSize(full)
    return full.scaled(box, Qt.AspectRatioMode.KeepAspectRatio).expandedTo(QSize(1, 1))


def _srgb(img: QImage) -> QImage:
    cs = img.colorSpace()
    srgb = QColorSpace(QColorSpace.NamedColorSpace.SRgb)
    if cs.isValid() and cs != srgb:
        img.convertToColorSpace(srgb)
    return img


def decode(data: bytes, box: QSize | None = None) -> Picture:
    buf = QBuffer()
    buf.setData(QByteArray(data))
    buf.open(QIODevice.OpenModeFlag.ReadOnly)
    r = QImageReader(buf)
    r.setDecideFormatFromContent(True)
    r.setAutoTransform(True)
    if r.canRead():
        raw = r.size()
        turned = bool(r.transformation() & _ROT90)
        full = raw.transposed() if turned else raw
        if raw.isValid():
            want = fit(full, box)
            if want != full:
                r.setScaledSize(want.transposed() if turned else want)
        moving = r.supportsAnimation() and r.imageCount() > 1
        img = r.read()
        if not img.isNull():
            return Picture(_srgb(img), full if raw.isValid() else img.size(), moving)
    return _decode_pillow(data, box, r.errorString())


def full_size(data: bytes) -> QSize:
    """그림을 풀지 않고 크기만. 모르면 빈 크기."""
    buf = QBuffer()
    buf.setData(QByteArray(data))
    buf.open(QIODevice.OpenModeFlag.ReadOnly)
    r = QImageReader(buf)
    r.setDecideFormatFromContent(True)
    s = r.size() if r.canRead() else QSize()
    if s.isValid():
        return s.transposed() if r.transformation() & _ROT90 else s
    try:
        from PIL import Image
        with Image.open(io.BytesIO(data)) as im:
            turned = im.getexif().get(0x0112, 1) >= 5
            return QSize(*(im.size[::-1] if turned else im.size))
    except Exception:
        return QSize()


def _decode_pillow(data: bytes, box: QSize | None, why: str) -> Picture:
    try:
        from PIL import Image, ImageOps
        with Image.open(io.BytesIO(data)) as im:
            im = ImageOps.exif_transpose(im)
            full = QSize(*im.size)
            want = fit(full, box)
            im = im.convert("RGBA")
            if want != full:
                im = im.resize((want.width(), want.height()), Image.Resampling.BOX if full.width() > 4 * want.width()
                               else Image.Resampling.BILINEAR)
            img = QImage(im.tobytes(), im.width, im.height, im.width * 4, QImage.Format.Format_RGBA8888).copy()
    except Exception as ex:
        raise DecodeError(f"{why}; {ex}") from ex
    return Picture(img, full)
