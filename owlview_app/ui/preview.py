"""쪽 미리보기 — 위치 막대에 마우스를 올리면 그 쪽을 작게 보여 준다."""
from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QWidget

from ..loader import Loader
from . import theme as T

W, H, PAD, TEXT_H = 200, 200, 6, 24


class Preview(QWidget):
    _ready = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.loader: Loader | None = None
        self.index = -1
        self.anchor = (0, 0)
        self._ready.connect(self._fit)
        self.hide()

    def set_source(self, source):
        self.stop()
        if source:
            self.loader = Loader(source, lambda *_: self._ready.emit(), workers=2, budget=32 << 20)

    def stop(self):
        self.hide()
        if self.loader:
            self.loader.close()
            self.loader = None

    def _box(self) -> QSize:
        d = self.devicePixelRatioF()
        return QSize(round(W * d), round(H * d))

    def show_page(self, i: int, x: int, bottom: int):
        """x는 가운데, bottom은 아래 끝(부모 좌표)."""
        if i < 0 or not self.loader:
            self.hide()
            return
        self.index, self.anchor = i, (x, bottom)
        self.loader.request([i], self._box(), 1, ahead=1, behind=1)
        self._fit()
        self.show()
        self.raise_()

    def _picture(self):
        return self.loader.get(self.index, self._box()) if self.loader and self.index >= 0 else None

    def _fit(self):
        pic, d = self._picture(), self.devicePixelRatioF()
        if pic:
            w, h = max(64, round(pic.image.width() / d)), round(pic.image.height() / d)
        elif self.isVisible():
            return                          # 읽는 동안은 앞 크기를 지켜 깜빡이지 않게
        else:
            w, h = 140, H
        w, h = w + PAD * 2, h + PAD * 2 + TEXT_H
        x = max(8, min(self.parentWidget().width() - w - 8, self.anchor[0] - w // 2))
        self.setGeometry(x, self.anchor[1] - h, w, h)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(T.BAR))
        p.setPen(QColor(T.LINE))
        p.drawRect(self.rect().adjusted(0, 0, -1, -1))
        pic, d = self._picture(), self.devicePixelRatioF()
        if pic:
            w, h = pic.image.width() / d, pic.image.height() / d
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            p.drawImage(QRectF((self.width() - w) / 2, PAD, w, h), pic.image)
        p.setPen(QColor(T.TEXT))
        p.drawText(QRectF(0, self.height() - TEXT_H - 2, self.width(), TEXT_H), Qt.AlignmentFlag.AlignCenter,
                   str(self.index + 1))
