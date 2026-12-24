"""작은 창들 — 정보, 알림, 새 버전, 받는 중. 주 창과 같은 숯색 바탕에 강조색은 주 단추 하나."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QProgressBar, QPushButton, QVBoxLayout

from .. import __version__
from ..common import CONTACT, REPO, resource
from ..i18n import tr
from . import theme as T

QSS = f"""
QDialog {{ background:{T.STRIP}; }}
QLabel {{ color:{T.TEXT}; }}
QLabel#head {{ font-size:18px; font-weight:600; }}
QLabel#dim {{ color:{T.DIM}; }}
QLabel#part {{ font-weight:600; }}
QPushButton {{ background:{T.BAR}; color:{T.TEXT}; border:1px solid {T.LINE}; border-radius:3px; padding:6px 18px; min-height:18px; }}
QPushButton:hover {{ background:{T.HOVER}; }}
QPushButton:pressed {{ background:{T.PRESS}; }}
QPushButton:focus {{ border-color:{T.TEXT}; }}
QPushButton#primary {{ background:{T.ACCENT}; color:{T.CANVAS}; border-color:{T.ACCENT}; font-weight:600; }}
QPushButton#primary:hover {{ background:#F0B255; }}
QPushButton#primary:pressed {{ background:#CF8E2E; }}
QPushButton#primary:focus {{ border-color:{T.TEXT}; }}
QPushButton#quiet {{ background:transparent; border-color:transparent; color:{T.DIM}; padding:6px 8px; }}
QPushButton#quiet:hover {{ color:{T.TEXT}; }}
QPushButton#quiet:focus {{ border-color:{T.LINE}; }}
QProgressBar {{ background:{T.CANVAS}; border:none; border-radius:2px; max-height:4px; min-height:4px; }}
QProgressBar::chunk {{ background:{T.ACCENT}; border-radius:2px; }}
"""


def label(text: str, name: str = "", wrap: bool = True) -> QLabel:
    w = QLabel(text)
    w.setTextFormat(Qt.TextFormat.PlainText)
    w.setObjectName(name)
    w.setWordWrap(wrap)
    return w


class Dialog(QDialog):
    def __init__(self, parent, title: str, width: int = 420):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.setStyleSheet(QSS)
        self.setFixedWidth(width)
        self.choice = ""
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(24, 22, 24, 18)
        self.box.setSpacing(0)

    def buttons(self, *items):
        """(이름, 글, 모양) — 모양 quiet은 왼쪽, 나머지는 오른쪽. primary가 Enter를 받는다."""
        row = QHBoxLayout()
        row.setSpacing(8)
        for name, text, kind in items:
            if kind != "quiet" and row.count() == sum(i[2] == "quiet" for i in items):
                row.addStretch(1)
            b = QPushButton(text)
            b.setObjectName(kind)
            b.setAutoDefault(False)
            b.setDefault(kind == "primary")
            b.clicked.connect(lambda _=False, n=name: self.pick(n))
            row.addWidget(b)
            if kind == "primary":
                b.setFocus()
        self.box.addSpacing(22)
        self.box.addLayout(row)

    def pick(self, name: str):
        self.choice = name
        self.accept()

    def showEvent(self, e):
        T.dark_title(self)
        super().showEvent(e)


def notice(parent, title: str, text: str, *extra) -> str:
    """알림 하나. extra로 앞에 놓을 단추를 더한다. 누른 단추 이름을 돌려준다."""
    d = Dialog(parent, title, 400)
    d.box.addWidget(label(text))
    d.buttons(*extra, ("close", tr("close"), "" if extra else "primary"))
    d.exec()
    return d.choice


class About(Dialog):
    def __init__(self, parent):
        super().__init__(parent, tr("about"), 470)
        row = QHBoxLayout()
        row.setSpacing(18)
        icon = QLabel()
        dpr = self.devicePixelRatioF()
        pm = QPixmap(str(resource("assets", "app.png"))).scaled(
            round(72 * dpr), round(72 * dpr), Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation)
        pm.setDevicePixelRatio(dpr)
        icon.setPixmap(pm)
        row.addWidget(icon, 0, Qt.AlignmentFlag.AlignTop)
        col = QVBoxLayout()
        col.setSpacing(3)
        col.addWidget(label(tr("app.brand"), "head"))
        col.addWidget(label(tr("about.version", version=__version__), "dim"))
        col.addSpacing(8)
        col.addWidget(label(tr("about.tagline")))
        col.addSpacing(12)
        col.addWidget(label(tr("about.legal"), "dim"))
        links = QLabel(f'<a style="color:{T.ACCENT}" href="{REPO}">GitHub</a>&nbsp;&nbsp;·&nbsp;&nbsp;'
                       f'<a style="color:{T.ACCENT}" href="{REPO}/blob/main/THIRD_PARTY_NOTICES.md">{tr("about.licenses")}</a>'
                       f'&nbsp;&nbsp;·&nbsp;&nbsp;<a style="color:{T.ACCENT}" href="mailto:{CONTACT}">{CONTACT}</a>')
        links.setOpenExternalLinks(True)
        col.addWidget(links)
        row.addLayout(col, 1)
        self.box.addLayout(row)
        self.buttons(("close", tr("close"), "primary"))


class NewVersion(Dialog):
    MAX_NOTES = 8

    def __init__(self, parent, info: dict, notes: list[str]):
        super().__init__(parent, tr("upd.title"), 440)
        self.choice = "later"
        self.box.addWidget(label(tr("upd.head", new=info["version"]), "head"))
        self.box.addSpacing(3)
        date = f"  ·  {info['date']}" if info.get("date") else ""
        self.box.addWidget(label(tr("upd.current", cur=__version__) + date, "dim"))
        if info.get("important"):
            self.box.addSpacing(12)
            self.box.addWidget(label(tr("upd.important")))
        if notes:
            self.box.addSpacing(16)
            self.box.addWidget(label(tr("upd.notes"), "part"))
        for n in notes[:self.MAX_NOTES]:
            row = QHBoxLayout()
            row.setSpacing(8)
            row.addWidget(label("•", "dim", False), 0, Qt.AlignmentFlag.AlignTop)
            row.addWidget(label(n), 1)
            self.box.addSpacing(5)
            self.box.addLayout(row)
        skip = [] if info.get("important") else [("skip", tr("upd.skip"), "quiet")]
        self.buttons(*skip, ("later", tr("upd.later"), ""), ("now", tr("upd.now"), "primary"))


class Progress(Dialog):
    def __init__(self, parent, on_cancel):
        super().__init__(parent, tr("upd.title"), 380)
        self.on_cancel = on_cancel
        self.head = label(tr("upd.downloading"))
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.detail = label(" ", "dim")
        for w in (self.head, self.bar, self.detail):
            self.box.addWidget(w)
            self.box.addSpacing(10)
        self.buttons(("cancel", tr("cancel"), ""))
        self.setWindowModality(Qt.WindowModality.WindowModal)

    def pick(self, _):
        self.reject()

    def reject(self):                           # 단추·Esc·닫기 모두 받기를 그만둔다
        if self.on_cancel:
            self.on_cancel()

    def set_progress(self, done: int, total: int):
        self.bar.setRange(0, 1000)
        self.bar.setValue(done * 1000 // total)
        self.detail.setText(f"{done / 1048576:.1f} / {total / 1048576:.1f} MB")

    def set_checking(self):
        """받은 파일을 확인하는 동안에는 멈출 수 없다."""
        self.on_cancel = None
        self.head.setText(tr("upd.verifying"))
        self.bar.setRange(0, 0)
        for b in self.findChildren(QPushButton):
            b.setEnabled(False)
