"""웹툰 보기 — 모든 쪽을 세로로 이어 붙여 굴려 읽는다. 화면 가까이 있는 쪽만 읽어 둔다."""
from __future__ import annotations

from bisect import bisect_right

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QWidget

from ..loader import Loader

PAGE_W = 800                    # 배율 100%에서 한 쪽의 너비(논리 픽셀). 창이 좁으면 창 너비
MIN_ZOOM, MAX_ZOOM = 0.3, 3.0
TALL = 1 << 20                  # 높이 제한 없이 너비에만 맞춰 읽으라는 뜻


class Webtoon(QWidget):
    page_changed = Signal(int)
    zoomed = Signal(float)
    double = Signal()
    _ready = Signal(object, int, object)

    def __init__(self, background: QColor, blank: QColor, parent=None):
        super().__init__(parent)
        self.background, self.blank = background, blank
        self.loader: Loader | None = None
        self.source = None
        self.sizes: list[QSize] = []
        self.tops: list[float] = [0.0]
        self.zoom_level, self.y, self.index = 1.0, 0.0, 0
        self.failed: set[int] = set()
        self._drag: QPointF | None = None
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.setMouseTracking(True)
        self._ready.connect(self._on_ready)

    def start(self, source, sizes: list[QSize], index: int):
        """sizes: 아직 모르는 쪽은 빈 크기. 알게 되면 set_sizes로 고친다."""
        self.stop()
        self.source, self.sizes, self.index = source, list(sizes), index
        self.failed = set()
        self.loader = Loader(source, lambda i, r, s=source: self._ready.emit(s, i, r), workers=3, budget=384 << 20)
        self._layout()
        self.go(index)

    def stop(self):
        if self.loader:
            self.loader.close()
        self.loader = self.source = None

    # ---- 자리 셈(논리 픽셀)
    def page_width(self) -> int:
        return max(1, round(min(self.width(), PAGE_W * self.zoom_level)))

    def _height(self, s: QSize) -> float:
        if s.isEmpty():
            known = next((k for k in self.sizes if not k.isEmpty()), QSize(5, 7))
            s = known
        return self.page_width() * s.height() / s.width()

    def _layout(self):
        self.tops = [0.0]
        for s in self.sizes:
            self.tops.append(self.tops[-1] + self._height(s))

    def _keep(self, change):
        """보던 곳(쪽 안에서의 비율)을 지키며 자리를 다시 셈한다."""
        i = self.at(self.y)
        h = self.tops[i + 1] - self.tops[i]
        part = (self.y - self.tops[i]) / h if h else 0
        change()
        self._layout()
        self.y = self.tops[i] + part * (self.tops[i + 1] - self.tops[i])
        self._moved()

    def at(self, y: float) -> int:
        return max(0, min(len(self.sizes) - 1, bisect_right(self.tops, y) - 1))

    def set_sizes(self, sizes: list[QSize]):
        if self.sizes and len(sizes) == len(self.sizes):
            self._keep(lambda: setattr(self, "sizes", list(sizes)))

    def limit(self) -> float:
        return max(0.0, self.tops[-1] - self.height())

    def at_end(self) -> bool:
        return self.y >= self.limit() - 1

    # ---- 움직이기
    def go(self, i: int):
        self.y = self.tops[i]
        self._moved(i)

    def scroll(self, dy: float):
        self.y += dy
        self._moved()

    def page(self, direction: int):
        """한 화면씩. 이어 읽기 쉽게 조금 겹친다."""
        self.scroll(direction * self.height() * 0.9)

    def zoom(self, factor: float):
        level = max(MIN_ZOOM, min(MAX_ZOOM, self.page_width() / PAGE_W * factor))
        self._keep(lambda: setattr(self, "zoom_level", level))

    def reset_zoom(self):
        self._keep(lambda: setattr(self, "zoom_level", 1.0))

    def _moved(self, index: int | None = None):
        self.y = max(0.0, min(self.limit(), self.y))
        # 지금 쪽 = 화면 가운데에 걸친 쪽. 끝까지 내리면 마지막 쪽
        i = index if index is not None else len(self.sizes) - 1 if self.at_end() and self.y > 0 \
            else self.at(self.y + self.height() / 2)
        if i != self.index:
            self.index = i
            self.page_changed.emit(i)
        self._load()
        self.zoomed.emit(self.page_width() / PAGE_W)
        self.update()

    # ---- 읽기
    def _box(self) -> QSize:
        return QSize(round(self.page_width() * self.devicePixelRatioF()), TALL)

    def visible_pages(self) -> list[int]:
        return list(range(self.at(self.y), self.at(self.y + self.height() - 1) + 1)) if self.sizes else []

    def _load(self):
        if self.loader and self.isVisible() and self.sizes:
            self.loader.request(self.visible_pages(), self._box(), 1, ahead=3, behind=1)

    def _on_ready(self, source, i, result):
        if source is not self.source:
            return
        if isinstance(result, Exception):
            self.failed.add(i)
        elif self.sizes[i] != result.full:
            sizes = list(self.sizes)
            sizes[i] = result.full
            self.set_sizes(sizes)
        self.update()

    # ---- 그리기와 입력
    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(), self.background)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        d, w = self.devicePixelRatioF(), self.page_width()
        x = round((self.width() - w) / 2 * d) / d
        for i in self.visible_pages():
            top = round((self.tops[i] - self.y) * d) / d
            r = QRectF(x, top, w, round((self.tops[i + 1] - self.y) * d) / d - top)   # 쪽 사이에 틈이 없게
            pic = self.loader.get(i, self._box()) if self.loader else None
            if pic:
                p.drawImage(r, pic.image)
            else:
                p.fillRect(r, self.blank)

    def showEvent(self, _):
        self._load()

    def resizeEvent(self, _):
        if self.sizes:
            self._keep(lambda: None)

    def wheelEvent(self, e):
        dy = e.angleDelta().y()
        if e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            if dy:
                self.zoom(1.2 ** (dy / 120))
        else:
            self.scroll(-e.pixelDelta().y() if not e.pixelDelta().isNull() else -dy * 1.2)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._drag = e.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.double.emit()

    def mouseMoveEvent(self, e):
        if self._drag is not None:
            self.scroll(self._drag.y() - e.position().y())
            self._drag = e.position()

    def mouseReleaseEvent(self, _):
        self._drag = None
        self.unsetCursor()
