"""썸네일 띠 — 보는 그림을 가운데 두고 양옆으로 늘어놓는다. 보이는 것만 읽는다."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

from ..loader import Loader
from . import theme as T
from .icons import icon

EDGE = 14
GAP, MIN_W, MAX_W, DEFAULT_W = 10, 30, 112, 84


class Strip(QWidget):
    picked = Signal(int)
    _ready = Signal(object, int, bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(T.STRIP_H)
        self.setMouseTracking(True)
        self.loader: Loader | None = None
        self.count, self.current, self.rtl = 0, (0,), False
        self._hover = -1
        self.source = None
        self.failed: set[int] = set()
        self._ready.connect(self._on_ready)

    def set_source(self, source):
        self.stop()
        self.source, self.failed = source, set()
        self.count = len(source.names) if source else 0
        if source:
            self.loader = Loader(source, lambda i, r, s=source: self._ready.emit(s, i, isinstance(r, Exception)), workers=1, budget=48 << 20)

    def _on_ready(self, source, i: int, failed: bool):
        if source is self.source:
            if failed:
                self.failed.add(i)
            self.update()

    def stop(self):
        if self.loader:
            self.loader.close()
            self.loader = None

    def set_current(self, current: tuple[int, ...], rtl: bool):
        self.current, self.rtl = current, rtl
        self.load()
        self.update()

    def _box(self) -> QSize:
        d = self.devicePixelRatioF()
        return QSize(round(MAX_W * d), round(T.THUMB_H * d))

    def load(self):
        if self.loader and self.isVisible():
            n = self.width() // (MIN_W + GAP) // 2 + 1      # 세로 그림만 있어도 끝까지 찬다
            self.loader.request(list(self.current), self._box(), 1,     # 끝에 가까우면 반대쪽을 더 읽는다
                                ahead=n + max(0, n - self.current[0]),
                                behind=n + max(0, n - (self.count - 1 - self.current[-1])))

    def showEvent(self, _):
        self.load()

    def resizeEvent(self, _):
        self.load()

    def _width(self, i: int) -> float:
        pic = self.loader.get(i, self._box()) if self.loader else None
        if not pic:
            return DEFAULT_W
        return max(MIN_W, min(MAX_W, pic.full.width() * T.THUMB_H / max(1, pic.full.height())))

    def cells(self) -> list[tuple[int, QRectF]]:
        if not self.count or not self.loader:
            return []
        y, d, out = 10, -1 if self.rtl else 1, []
        first = self.current[0]
        w = self._width(first)
        c = (self.width() - w) / 2
        out.append((first, QRectF(c, y, w, T.THUMB_H)))
        for step in (1, -1):
            i, edge = first + step, c + w if step * d > 0 else c
            while 0 <= i < self.count and -self.width() < edge < self.width() * 2:
                iw = self._width(i)
                x = edge + GAP if step * d > 0 else edge - GAP - iw
                out.append((i, QRectF(x, y, iw, T.THUMB_H)))
                edge = x + iw if step * d > 0 else x
                i += step
        return self._settle(out)

    def _settle(self, out):
        """처음과 끝에서는 띠가 비지 않게 멈추고, 모두 들어가면 전체를 가운데 놓는다."""
        lo, hi = min(r.left() for _, r in out), max(r.right() for _, r in out)
        start, end = EDGE, self.width() - EDGE
        ids, last = {i for i, _ in out}, self.count - 1
        left, right = (last, 0) if self.rtl else (0, last)
        dx = 0
        if left in ids and right in ids and hi - lo <= end - start:
            dx = (start + end - lo - hi) / 2
        elif left in ids and lo > start:
            dx = start - lo
        elif right in ids and hi < end:
            dx = end - hi
        return [(i, r.translated(round(dx), 0)) for i, r in out]

    def _at(self, pos) -> int:
        return next((i for i, r in self.cells() if r.contains(pos)), -1)

    def mousePressEvent(self, e):
        i = self._at(e.position())
        if i >= 0 and e.button() == Qt.MouseButton.LeftButton:
            self.picked.emit(i)

    def mouseMoveEvent(self, e):
        i = self._at(e.position())
        if i != self._hover:
            self._hover = i
            self.setCursor(Qt.CursorShape.PointingHandCursor if i >= 0 else Qt.CursorShape.ArrowCursor)
            self.update()

    def leaveEvent(self, _):
        self._hover = -1
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(T.STRIP))
        p.fillRect(0, 0, self.width(), 1, QColor(T.EDGE))
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        for i, r in self.cells():
            pic = self.loader.get(i, self._box())
            here = i in self.current
            if pic:
                p.setOpacity(1 if here or i == self._hover else .72)
                s = QRectF(pic.image.rect())        # 아주 긴 그림은 가운데만 보인다
                k = max(r.width() / s.width(), r.height() / s.height())
                v = QRectF(0, 0, r.width() / k, r.height() / k)
                v.moveCenter(s.center())
                p.drawImage(r, pic.image, v)
                p.setOpacity(1)
            else:
                p.fillRect(r, QColor(T.BAR))
                if i in self.failed:
                    c = r.center().toPoint()
                    p.drawPixmap(QPointF(c.x() - 10, c.y() - 10), icon("broken", T.DIM, self.devicePixelRatioF()))
            if here:
                p.setPen(QPen(QColor(T.ACCENT), 2))
                p.drawRect(r.adjusted(-3, -3, 3, 3))
