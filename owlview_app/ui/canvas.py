"""그림 영역 — 한 장 또는 두 장을 맞춤·확대·끌기·회전해서 그린다. 파일을 직접 읽지 않는다."""
from __future__ import annotations

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, QSize, QSizeF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QWidget

FIT, ACTUAL, WIDTH, FREE = "fit", "actual", "width", "free"
MIN_SCALE, MAX_SCALE = 0.02, 32.0
STEP = 1.2


class Canvas(QWidget):
    """좌표는 모두 화면 장치 픽셀로 셈해 원본 100%가 어느 배율에서도 화소 하나에 맞는다."""
    zoomed = Signal(float)          # 배율이 바뀜
    turn = Signal(int)              # 휠로 넘기기: +1 다음, -1 이전
    double = Signal()               # 두 번 누름
    need_full = Signal()            # 지금 읽은 크기보다 크게 보여야 함

    def __init__(self, background: QColor, parent=None):
        super().__init__(parent)
        self.background = background
        self.pictures = []          # 화면 왼쪽부터
        self.message = ""           # 그림이 없을 때 가운데 보일 글
        self.detail = ""            # 그 아래 작은 글
        self.message_color = self.detail_color = QColor("gray")
        self.mode, self.scale, self.angle = FIT, 1.0, 0
        self.offset = QPointF()     # 가운데에서 벗어난 거리(장치 픽셀)
        self._drag: QPoint | None = None
        self._wheel = 0
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.setMouseTracking(True)

    # ---- 크기 셈
    def view(self) -> QSizeF:
        d = self.devicePixelRatioF()
        return QSizeF(self.width() * d, self.height() * d)

    def _turned(self, s: QSize) -> QSizeF:
        return QSizeF(s.height(), s.width()) if self.angle % 180 else QSizeF(s)

    def content(self) -> QSizeF:
        """배율 1에서 전체 크기. 두 쪽은 높이를 큰 쪽에 맞춘다."""
        sizes = [self._turned(p.full) for p in self.pictures]
        if not sizes:
            return QSizeF()
        h = max(s.height() for s in sizes)
        return QSizeF(sum(s.width() * h / s.height() for s in sizes), h)

    def _mode_scale(self) -> float:
        c, v = self.content(), self.view()
        if c.isEmpty() or v.isEmpty():
            return 1.0
        if self.mode == FIT:
            return min(1.0, v.width() / c.width(), v.height() / c.height())
        if self.mode == WIDTH:
            return v.width() / c.width()
        return 1.0 if self.mode == ACTUAL else self.scale

    # ---- 바꾸기
    def show_pictures(self, pictures: list, keep_view: bool = False):
        """keep_view: 같은 그림을 더 큰 화질로 바꿔 끼울 때 위치와 배율을 지킨다."""
        self.pictures = list(pictures)
        if not keep_view:
            self.angle = 0
            if self.mode == FREE:
                self.mode = FIT
            self._apply_mode()
        self._changed()

    def set_frame(self, picture):
        """움직이는 그림의 다음 장. 배율과 위치는 그대로다."""
        self.pictures = [picture]
        self.update()

    def set_mode(self, mode: str):
        self.mode = mode
        self._apply_mode()
        self._changed()

    def rotate(self, degrees: int):
        self.angle = (self.angle + degrees) % 360
        self._apply_mode()
        self._changed()

    def zoom(self, factor: float, at: QPointF | None = None):
        """at(위젯 좌표) 아래의 점을 그 자리에 두고 확대한다."""
        if not self.pictures:
            return
        new = max(MIN_SCALE, min(MAX_SCALE, self.scale * factor))
        v, d = self.view(), self.devicePixelRatioF()
        p = QPointF(at.x() * d - v.width() / 2, at.y() * d - v.height() / 2) if at is not None else QPointF()
        self.offset = p - (p - self.offset) * (new / self.scale)
        self.mode, self.scale = FREE, new
        self._changed()

    def _apply_mode(self):
        self.scale = self._mode_scale()
        self.offset = QPointF()
        over = self.content().height() * self.scale - self.view().height()
        if self.mode == WIDTH and over > 0:     # 폭 맞춤은 맨 위부터 읽는다
            self.offset = QPointF(0, over / 2)

    def _changed(self):
        c, v = self.content() * self.scale, self.view()
        mx, my = max(0.0, (c.width() - v.width()) / 2), max(0.0, (c.height() - v.height()) / 2)
        self.offset = QPointF(max(-mx, min(mx, self.offset.x())), max(-my, min(my, self.offset.y())))
        self.update()
        self.zoomed.emit(self.scale)
        if any(not p.is_full and self._shown_scale(p) * p.full.width() > p.image.width() * 1.05 for p in self.pictures):
            self.need_full.emit()

    def _shown_scale(self, p) -> float:
        return self.scale * self.content().height() / self._turned(p.full).height()

    def rects(self) -> list[QRectF]:
        """그림마다 놓일 자리(장치 픽셀)."""
        c, v = self.content() * self.scale, self.view()
        x = round((v.width() - c.width()) / 2 + self.offset.x())
        y = round((v.height() - c.height()) / 2 + self.offset.y())
        out = []
        for p in self.pictures:
            s = self._turned(p.full) * self._shown_scale(p)
            out.append(QRectF(x, y, s.width(), s.height()))
            x += s.width()
        return out

    # ---- 그리기와 입력
    def paintEvent(self, _):
        q = QPainter(self)
        q.fillRect(self.rect(), self.background)
        if not self.pictures and self.message:
            q.setPen(self.message_color)
            mid, w = self.height() // 2, self.width() - 32
            small = q.font()
            big = QFont(small)
            big.setPointSizeF(12)
            q.setFont(big)
            q.drawText(QRect(16, mid - 50, w, 28), Qt.AlignmentFlag.AlignCenter, self.message)
            q.setFont(small)
            q.setPen(self.detail_color)
            q.drawText(QRect(16, mid - 18, w, 40), Qt.AlignmentFlag.AlignHCenter | Qt.TextFlag.TextWordWrap, self.detail)
        d = self.devicePixelRatioF()
        q.scale(1 / d, 1 / d)
        for p, r in zip(self.pictures, self.rects()):
            # 두 배 넘게 키우면 화소를 또렷하게, 그 밖에는 부드럽게
            q.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, self._shown_scale(p) < 2)
            q.save()
            q.translate(r.center())
            q.rotate(self.angle)
            w, h = (r.height(), r.width()) if self.angle % 180 else (r.width(), r.height())
            q.drawImage(QRectF(-w / 2, -h / 2, w, h), p.image)
            q.restore()

    def resizeEvent(self, _):
        if self.mode != FREE:
            self._apply_mode()
        self._changed()

    def pannable(self) -> bool:
        c, v = self.content() * self.scale, self.view()
        return c.width() > v.width() + 1 or c.height() > v.height() + 1

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.pannable():
            self._drag = e.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.pictures:
            self.double.emit()

    def mouseMoveEvent(self, e):
        if self._drag is not None:
            self.offset += (e.position() - self._drag) * self.devicePixelRatioF()
            self._drag = e.position()
            self._changed()

    def mouseReleaseEvent(self, e):
        if self._drag is not None:
            self._drag = None
            self.unsetCursor()

    def wheelEvent(self, e):
        dy = e.angleDelta().y()
        if e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            if dy:
                self.zoom(STEP ** (dy / 120), e.position())
            return
        if self._wheel * dy < 0:        # 방향을 바꾸면 남은 양을 버린다
            self._wheel = 0
        self._wheel += dy               # 터치패드의 잘게 나뉜 휠은 모아서 한 장씩
        while abs(self._wheel) >= 120:
            step = 120 if self._wheel > 0 else -120
            self._wheel -= step
            self.turn.emit(-1 if step > 0 else 1)
