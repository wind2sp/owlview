"""아래 막대 — 사진과 만화에 따라 내용이 바뀌고, 좁으면 글자를 숨긴다."""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QAbstractButton, QHBoxLayout, QLabel, QSizePolicy, QWidget

from ..i18n import tr
from . import theme as T
from .icons import icon


class BarButton(QAbstractButton):
    def __init__(self, icon_name: str = "", text: str = "", tip: str = "", segment: bool = False):
        super().__init__()
        self.icon_name, self.segment, self.compact = icon_name, segment, False
        self.on = False
        self._tab_focus = False
        self.setText(text)
        self.setToolTip(tip or text)
        self.setAccessibleName(tip or text)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)

    def set_on(self, on: bool):
        if on != self.on:
            self.on = on
            self.update()

    def set_icon(self, name: str):
        if name != self.icon_name:
            self.icon_name = name
            self.update()

    def set_tip(self, tip: str):
        self.setToolTip(tip)
        self.setAccessibleName(tip)

    def set_compact(self, compact: bool):
        if self.icon_name and compact != self.compact:
            self.compact = compact
            self.updateGeometry()

    def _label(self) -> str:
        return "" if self.compact else self.text()

    def sizeHint(self) -> QSize:
        w = self.fontMetrics().horizontalAdvance(self._label())
        if self.segment:
            return QSize(w + 24, 30)
        if self.icon_name:
            w += 20 + (6 if w else 0)
        return QSize(max(34, w + 14), 32)

    minimumSizeHint = sizeHint

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.click()
        else:
            super().keyPressEvent(e)

    def focusInEvent(self, e):
        self._tab_focus = e.reason() in (Qt.FocusReason.TabFocusReason, Qt.FocusReason.BacktabFocusReason)
        super().focusInEvent(e)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())
        on, hover = self.on and self.isEnabled(), self.underMouse() and self.isEnabled()
        fill = (T.PRESS if self.isDown() else (T.SELECT_HOVER if hover else T.SELECT) if on
                else T.HOVER if hover else "")
        if fill:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(fill))
            p.drawRoundedRect(r, *((0, 0) if self.segment else (3, 3)))
        color = T.OFF if not self.isEnabled() else T.ACCENT if self.on else T.TEXT
        text = self._label()
        tw = self.fontMetrics().horizontalAdvance(text)
        x = (r.width() - tw - (20 + (6 if text else 0) if self.icon_name else 0)) // 2    # 정수 자리라야 또렷하다
        if self.icon_name:
            p.drawPixmap(QPoint(int(x), (self.height() - 20) // 2), icon(self.icon_name, color, self.devicePixelRatioF()))
            x += 26
        p.setPen(QColor(T.TEXT if on and self.icon_name else color))
        p.drawText(QRectF(x, 0, tw + 2, r.height()), Qt.AlignmentFlag.AlignVCenter, text)
        if self.hasFocus() and self._tab_focus:
            p.setPen(QPen(QColor(T.TEXT), 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r.adjusted(.5, .5, -.5, -.5), 3, 3)


class Segments(QWidget):
    """하나만 고르는 단추 묶음."""
    picked = Signal(str)

    def __init__(self, items: list[tuple[str, str]]):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(1, 1, 1, 1)
        lay.setSpacing(1)
        self.setFixedHeight(32)
        self.buttons = {}
        for key, text in items:
            b = self.buttons[key] = BarButton(text=text, segment=True)
            b.clicked.connect(lambda _=False, k=key: self.picked.emit(k))
            lay.addWidget(b)

    def set_current(self, key: str):
        for k, b in self.buttons.items():
            b.set_on(k == key)

    def paintEvent(self, _):
        p = QPainter(self)
        w, h, line = self.width(), self.height(), QColor(T.LINE)
        # 선을 긋는 대신 채운다. 150% 배율에서 가장자리 선이 잘려 사라지지 않는다
        for r in ((0, 0, w, 1), (0, h - 1, w, 1), (0, 0, 1, h), (w - 1, 0, 1, h)):
            p.fillRect(*r, line)
        for b in list(self.buttons.values())[1:]:
            p.fillRect(b.x() - 1, 0, 1, h, line)


class Position(QWidget):
    """쪽 위치 막대. 오른쪽부터 읽으면 오른쪽 끝이 처음이다."""
    moved = Signal(int)
    hovered = Signal(int, int)          # (쪽, 가로 위치). 벗어나면 (-1, 0)

    def __init__(self):
        super().__init__()
        self.count, self.index, self.rtl = 1, 0, False
        self.setFixedHeight(32)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMouseTracking(True)

    def set_state(self, index: int, count: int, rtl: bool):
        self.index, self.count, self.rtl = index, max(1, count), rtl
        self.update()

    def _x(self) -> float:
        t = self.index / max(1, self.count - 1)
        return 10 + (1 - t if self.rtl else t) * (self.width() - 20)

    def page_at(self, x: float) -> int:
        t = max(0.0, min(1.0, (x - 10) / max(1, self.width() - 20)))
        return round((1 - t if self.rtl else t) * (self.count - 1))

    def _go(self, x: float):
        i = self.page_at(x)
        if i != self.index:
            self.moved.emit(i)

    def mousePressEvent(self, e):
        self._go(e.position().x())

    def mouseMoveEvent(self, e):
        self.hovered.emit(self.page_at(e.position().x()), round(e.position().x()))
        if e.buttons() & Qt.MouseButton.LeftButton:
            self._go(e.position().x())

    def leaveEvent(self, _):
        self.hovered.emit(-1, 0)

    def hideEvent(self, _):
        self.hovered.emit(-1, 0)

    def paintEvent(self, _):
        p = QPainter(self)
        y, x = self.height() / 2, self._x()
        start = self.width() - 10 if self.rtl else 10
        p.fillRect(QRectF(10, y - 1, self.width() - 20, 2), QColor(T.TRACK))
        p.fillRect(QRectF(min(x, start), y - 1, abs(x - start), 2), QColor(T.ACCENT))
        p.fillRect(QRectF(x - 3, y - 7, 6, 14), QColor(T.ACCENT))


class Rule(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(17, 20)

    def paintEvent(self, _):
        QPainter(self).fillRect(8, 0, 1, 20, QColor(T.LINE))


class Bar(QWidget):
    command = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(T.BAR_H)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 1, 10, 0)
        lay.setSpacing(0)
        self.b: dict[str, BarButton] = {}

        def add(name, icon_name=None, label=True):
            b = self.b[name] = BarButton(icon_name or name, tr(name) if label else "", tr(name))
            b.clicked.connect(lambda: self.command.emit(name))
            lay.addWidget(b)
            return b

        add("prev", label=False)
        add("next", label=False)
        self.count = QLabel()
        self.count.setStyleSheet(f"color:{T.TEXT}; padding:0 6px;")
        lay.addWidget(self.count)
        self.position = Position()
        lay.addWidget(self.position, 1)
        self.r1 = Rule()
        lay.addWidget(self.r1)
        self.modes = Segments([(m, tr(m)) for m in ("fit", "actual", "width")])
        self.modes.picked.connect(self.command)
        lay.addWidget(self.modes)
        lay.addSpacing(8)
        add("zoom_out", "minus", False)
        self.percent = QLabel()
        self.percent.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.percent.setFixedWidth(50)
        self.percent.setStyleSheet(f"color:{T.TEXT};")
        lay.addWidget(self.percent)
        add("zoom_in", "plus", False)
        self.r3 = Rule()
        lay.addWidget(self.r3)
        self.layouts = Segments([(m, tr(m)) for m in ("one", "two", "webtoon")])
        self.layouts.picked.connect(self.command)
        lay.addWidget(self.layouts)
        lay.addSpacing(4)
        add("rtl")
        add("rotate")
        lay.addSpacing(8)
        self.gap = QWidget()
        self.gap.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        lay.addWidget(self.gap, 1)
        add("thumbs")
        lay.addSpacing(2)
        add("info")
        lay.addSpacing(2)
        add("slideshow")
        self.r2 = Rule()
        lay.addWidget(self.r2)
        add("copy_to")
        add("trash")
        self.r4 = Rule()
        lay.addWidget(self.r4)
        add("full", label=False)
        add("menu", label=False)
        self._off: set[QWidget] = set()         # 지금 상태에서 쓰지 않는 것
        self.set_state(False, "one", False, True)

    def set_state(self, comic: bool, layout: str, full: bool, empty: bool):
        """만화와 전체 화면은 위치 막대를, 창에서 보는 사진은 파일 도구를 보인다.

        사진을 한 쪽씩 볼 때는 보기 묶음을 빼 자리를 아낀다(메뉴와 4·5·6 키로 바꾼다)."""
        slider, web = comic or full, layout == "webtoon"
        off = {self.gap, self.r2, self.b["copy_to"], self.b["trash"], self.b["rotate"]} if slider else {self.position}
        if web:
            off |= {self.modes, self.b["rotate"], self.b["slideshow"]}
        if layout != "two":
            off.add(self.b["rtl"])
        if layout == "one" and not comic:
            off.add(self.layouts)
        if full:
            off |= {self.b["thumbs"], self.b["info"]}
        elif comic:
            off.add(self.b["slideshow"])
        if empty:
            off = set(self._widgets()) - {self.gap, self.b["full"], self.b["menu"]}
        if off != self._off:
            self._off = off
            self.refit()

    def set_count(self, text: str, total: int):
        """자릿수가 바뀌어도 단추가 밀리지 않게 가장 긴 글자 너비로 잡아 둔다."""
        widest = f"{total}–{total} / {total}" if self.b["rtl"] not in self._off else f"{total} / {total}"
        w = self.count.fontMetrics().horizontalAdvance(widest) + 14 if total else 0
        self.count.setText(text)
        if w != self.count.minimumWidth():
            self.count.setFixedWidth(w)
            self.refit()

    def refit(self):
        """글자가 다 안 들어가면 아이콘만, 그래도 좁으면 덜 급한 것부터 숨긴다(메뉴에는 모두 있다)."""
        lay = self.layout()
        for w in self._widgets():
            w.setVisible(w not in self._off)
        for b in self.b.values():
            b.set_compact(False)
        self.position.setMinimumWidth(200)
        self._squeeze()
        # 뒤에 아무것도 남지 않은 구분선은 숨긴다
        after = [self.layouts, self.b["rtl"], self.b["rotate"]]
        if self.gap in self._off:
            after += [self.b["thumbs"], self.b["info"], self.b["slideshow"]]
        if all(w.isHidden() for w in after):
            self.r3.hide()

    def _widgets(self) -> list[QWidget]:
        lay = self.layout()
        return [w for i in range(lay.count()) if (w := lay.itemAt(i).widget())]

    def _squeeze(self):
        lay = self.layout()
        lay.invalidate()
        if lay.sizeHint().width() <= self.width():
            return
        b = self.b
        for group in (("rotate",), ("thumbs", "info", "slideshow"), ("copy_to", "trash"), ("rtl",)):
            for name in group:                  # 같은 묶음은 함께 줄여 들쭉날쭉하지 않게
                b[name].set_compact(True)
            lay.invalidate()
            if lay.sizeHint().width() <= self.width():
                return
        self.position.setMinimumWidth(80)
        for group in ((b["slideshow"],), (b["zoom_out"], self.percent, b["zoom_in"]),
                      (b["copy_to"], b["trash"], self.r2), (b["rotate"],), (b["thumbs"],), (self.modes, self.r1),
                      (b["info"],), (b["rtl"],), (self.layouts,)):
            lay.invalidate()
            if lay.sizeHint().width() <= self.width():
                break
            for w in group:
                w.hide()

    def resizeEvent(self, _):
        self.refit()

    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(T.BAR))
        p.fillRect(0, 0, self.width(), 1, QColor(T.EDGE))
