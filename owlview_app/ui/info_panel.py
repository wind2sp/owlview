"""오른쪽 정보 칸 — 파일과 촬영 정보를 이름·값 두 열로 보인다. 값은 골라서 복사할 수 있다."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QPainter, QTextOption
from PySide6.QtWidgets import QFrame, QGridLayout, QLabel, QScrollArea, QTextEdit, QWidget

from ..i18n import tr
from . import theme as T


LEFT, RIGHT = 20, 16
NAME_W, GAP = 71, 8
FULL_W = T.INFO_W - 1 - LEFT - RIGHT


class Value(QTextEdit):
    """값 하나. 띄어쓰기 없는 긴 이름도 줄이 바뀌고, 고른 글자는 그대로 복사된다."""

    def __init__(self, text: str, width: int, title: bool = False, anywhere: bool = False):
        super().__init__()
        if title:
            f = QFont(self.font())
            f.setPointSizeF(10.5)
            f.setWeight(QFont.Weight.DemiBold)
            self.setFont(f)
        self.setPlainText(text)
        self.setReadOnly(True)
        self.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setWordWrapMode(QTextOption.WrapMode.WrapAnywhere if anywhere
                             else QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        self.setStyleSheet(f"background:transparent;color:{T.TEXT};"
                           f"selection-background-color:{T.ACCENT};selection-color:{T.CANVAS}")
        self.document().setDocumentMargin(0)
        self.document().setTextWidth(width)
        self.setFixedWidth(width)
        self.setFixedHeight(round(self.document().size().height()) + 1)


class InfoPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(T.INFO_W)
        self.rows: list[tuple[str, str]] = []
        self.area = QScrollArea(self)
        self.area.setFrameShape(QFrame.Shape.NoFrame)
        self.area.setWidgetResizable(True)
        self.area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.area.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.area.setStyleSheet(f"QScrollArea,QScrollArea>QWidget>QWidget{{background:{T.STRIP}}}" + T.SCROLL_QSS)

    def set_rows(self, rows: list[tuple[str, str]]):
        """(문구 키, 값) 목록. 빈 값은 뺀다. 키가 빈 줄은 묶음을 나눈다."""
        rows = [r for r in rows if r[1] or not r[0]]
        if rows == self.rows:
            return
        self.rows = rows
        body = QWidget()
        g = QGridLayout(body)
        g.setContentsMargins(LEFT, 18, RIGHT, 18)
        g.setHorizontalSpacing(GAP)
        g.setVerticalSpacing(9)
        g.setColumnMinimumWidth(0, NAME_W)
        for n, (key, value) in enumerate(rows):
            if key == "i.name":                 # 파일 이름은 제목처럼 맨 위에 넓게
                box = QWidget()
                text = Value(value, FULL_W, title=True)
                text.setParent(box)
                box.setFixedSize(FULL_W, text.height() + 5)
                g.addWidget(box, n, 0, 1, 2)
            elif not key:
                line = QFrame()
                line.setFixedHeight(1)
                line.setStyleSheet(f"background:{T.LINE}")
                g.addWidget(line, n, 0, 1, 2)
                g.setRowMinimumHeight(n, 15)
            else:
                name = QLabel(tr(key))
                name.setStyleSheet(f"color:{T.DIM}")
                g.addWidget(name, n, 0, Qt.AlignmentFlag.AlignTop)
                g.addWidget(Value(value, FULL_W - NAME_W - GAP, anywhere=key == "i.folder"), n, 1,
                            Qt.AlignmentFlag.AlignTop)
        g.setRowStretch(len(rows), 1)
        self.area.setWidget(body)

    def resizeEvent(self, _):
        self.area.setGeometry(1, 0, self.width() - 1, self.height())

    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(T.STRIP))
        p.fillRect(0, 0, 1, self.height(), QColor(T.EDGE))
