"""주 창 — 그림 영역, 썸네일 띠, 켜고 끄는 아래 막대."""
from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import threading
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QEvent, QFile, QIODevice, QPoint, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QActionGroup, QColor, QCursor, QGuiApplication, QKeySequence, QMovie
from PySide6.QtWidgets import QApplication, QFileDialog, QLabel, QMenu, QPushButton, QWidget

from .. import i18n, shell, store
from ..common import Config, human_size, long_path
from ..decode import Picture, decode, full_size
from ..i18n import tr
from ..info import read_exif
from ..loader import Loader
from ..names import unique_path
from ..source import ARCHIVE_SUFFIXES, IMAGE_SUFFIXES, SourceError, next_archive, open_source
from ..spreads import pair_pages, screen_order
from . import theme as T
from .bar import Bar
from .canvas import FIT, FREE, STEP, Canvas
from .info_panel import InfoPanel
from .preview import Preview
from .strip import Strip
from .webtoon import PAGE_W, Webtoon

SLIDE_MS = 4000
HIDE_MS = 2000              # 전체 화면에서 마우스를 이만큼 두면 화살표를 숨긴다
MAX_PLACES = 300            # 읽던 쪽을 기억하는 만화 수
PEEK = 6                    # 창 아래 끝에서 이만큼 안에 마우스가 오면 막대를 잠깐 보인다


class Window(QWidget):
    _decoded = Signal(object, int, object)
    _measured = Signal(object, list)
    _exif = Signal(object, int, dict)

    def __init__(self, cfg: Config):
        super().__init__()
        self.cfg = cfg
        self.source = self.loader = None
        self.index, self.direction = 0, 1
        self.sizes: list[QSize] = []            # 쪽마다 원본 크기. 재기 전에는 빈 크기
        self._measuring = False
        self.spreads: list[tuple[int, ...]] = []
        self.errors: dict[int, str] = {}
        self._shown: tuple | None = None        # (쪽들, 원본 화질인지)
        self._full = False                      # 지금 쪽을 원본 화질로 읽는 중
        self._peek = False
        self._was_max = False
        self.app = None
        self._movie: QMovie | None = None
        self._movie_data = None
        self._mouse_at = QPoint()

        self.setMinimumSize(420, 300)
        self.resize(*(cfg["size"] if len(cfg["size"]) == 2 else (1280, 800)))
        self.setAcceptDrops(True)
        self.canvas = Canvas(QColor(T.CANVAS), self)
        self.canvas.message_color, self.canvas.detail_color = QColor(T.TEXT), QColor(T.DIM)
        self.canvas.mode = cfg["mode"] if cfg["mode"] in ("fit", "actual", "width") else "fit"
        self.web = Webtoon(QColor(T.CANVAS), QColor(T.STRIP), self)
        self.web.hide()
        self.strip = Strip(self)
        self.panel = InfoPanel(self)
        self.panel.hide()
        self._exif_of: tuple[int, dict] = (-1, {})
        self.bar = Bar(self)
        self.preview = Preview(self)
        self.open_button = QPushButton(tr("open_file"), self)
        self.folder_button = QPushButton(tr("open_folder"), self)
        style = (
            f"QPushButton{{background:{T.BAR};color:{T.TEXT};border:1px solid {T.LINE};border-radius:3px;padding:7px 20px}}"
            f"QPushButton:hover{{background:{T.HOVER}}}QPushButton:pressed{{background:{T.PRESS}}}"
            f"QPushButton:focus{{border-color:{T.TEXT}}}")
        for b, fn in ((self.open_button, self.ask_open), (self.folder_button, self.ask_folder)):
            b.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            b.setStyleSheet(style)
            b.clicked.connect(fn)
        self.drop_frame = QWidget(self)         # 파일을 끌어 온 동안만 보이는 테두리
        self.drop_frame.setObjectName("drop")
        self.drop_frame.setStyleSheet(f"#drop{{border:2px solid {T.ACCENT}}}")
        self.drop_frame.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.drop_frame.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.drop_frame.hide()
        self.note = QLabel(self)
        self.note.setStyleSheet(f"background:{T.BAR};color:{T.TEXT};border:1px solid {T.LINE};padding:8px 14px;")
        self.note.hide()
        self._note_timer = QTimer(self, singleShot=True, interval=3500)
        self._note_timer.timeout.connect(self.note.hide)
        self._slide = QTimer(self, interval=SLIDE_MS)
        self._slide.timeout.connect(self._slide_next)
        self._resized = QTimer(self, singleShot=True, interval=120)
        self._resized.timeout.connect(self._reload)

        self._still = QTimer(self, singleShot=True, interval=HIDE_MS)
        self._still.timeout.connect(self._hide_cursor)

        self.canvas.turn.connect(self.step)
        self.canvas.double.connect(self.toggle_full)
        self.web.double.connect(self.toggle_full)
        self.canvas.zoomed.connect(lambda _: self._sync_zoom())
        self.canvas.need_full.connect(self._want_full)
        self.strip.picked.connect(self.go)
        self.bar.position.moved.connect(self.go)
        self.bar.position.hovered.connect(self._preview_at)
        self.bar.command.connect(self.run)
        self.web.page_changed.connect(self._web_page)
        self.web.zoomed.connect(lambda _: self._sync_zoom())
        self._exif.connect(self._on_exif)
        self._decoded.connect(self._on_decoded)
        self._measured.connect(self._on_measured)
        self._make_actions()
        QApplication.instance().installEventFilter(self)
        self._sync()

    # ------------------------------------------------------------ 명령
    def _make_actions(self):
        left, right = Qt.Key.Key_Left, Qt.Key.Key_Right
        table = {
            "open": (self.ask_open, ["Ctrl+O"]),
            "open_folder": (self.ask_folder, ["Ctrl+Shift+O"]),
            "prev": (lambda: self.step(-1), [Qt.Key.Key_PageUp, Qt.Key.Key_Backspace]),
            "next": (lambda: self.step(1), [Qt.Key.Key_PageDown, Qt.Key.Key_Space]),
            "first": (lambda: self.go(0), [Qt.Key.Key_Home]),
            "last": (lambda: self.go(self.count - 1), [Qt.Key.Key_End]),
            "next_comic": (lambda: self.open_next_comic(1), ["]"]),
            "prev_comic": (lambda: self.open_next_comic(-1), ["["]),
            "fit": (lambda: self.set_mode("fit"), ["1"]),
            "actual": (lambda: self.set_mode("actual"), ["2"]),
            "width": (lambda: self.set_mode("width"), ["3"]),
            "zoom_in": (lambda: self.zoom(STEP), ["+", "="]),
            "zoom_out": (lambda: self.zoom(1 / STEP), ["-"]),
            "rotate": (lambda: self.canvas.rotate(90), ["R"]),
            "one": (lambda: self.set_layout("one"), ["4"]),
            "two": (lambda: self.set_layout("two"), ["5", "D"]),
            "webtoon": (lambda: self.set_layout("webtoon"), ["6", "W"]),
            "rtl": (lambda: self.toggle("right_to_left"), ["J"]),
            "thumbs": (lambda: self.toggle("show_thumbs"), ["T"]),
            "info": (lambda: self.toggle("show_info"), ["I"]),
            "bar": (lambda: self.toggle("show_bar"), ["B"]),
            "slideshow": (self.toggle_slides, ["S"]),
            "copy": (self.copy_image, ["Ctrl+C"]),
            "copy_to": (self.copy_to, ["C"]),
            "trash": (self.trash, ["Delete"]),
            "reveal": (self.reveal, ["Ctrl+E"]),
            "full": (self.toggle_full, ["F11", "F"]),
            "menu": (self.show_menu, []),
            "auto_update": (lambda: self.toggle("update_check"), []),
            "default_app": (shell.open_default_apps, []),
            "update": (lambda: None, []),       # 업데이트와 정보 창은 app.py가 잇는다
            "about": (lambda: None, []),
            "quit": (self.close, ["Ctrl+Q"]),
        }
        self.actions_: dict[str, QAction] = {}
        for name, (fn, keys) in table.items():
            a = self.actions_[name] = QAction(tr(name), self)
            a.setShortcuts([QKeySequence(k) for k in keys])
            a.triggered.connect(lambda _=False, f=fn: f())
            self.addAction(a)
        self.actions_["trash"].setText(tr("trash_menu"))
        for name in self.bar.b:
            self.bar.b[name].set_tip(self._tip(name))
        for group in (self.bar.modes, self.bar.layouts):
            for name, b in group.buttons.items():
                b.set_tip(self._tip(name))
        for name in ("fit", "actual", "width", "one", "two", "webtoon", "rtl", "thumbs", "info", "bar",
                     "slideshow", "full", "auto_update"):
            self.actions_[name].setCheckable(True)
        for names in (("fit", "actual", "width"), ("one", "two", "webtoon")):
            g = QActionGroup(self)
            g.setExclusionPolicy(QActionGroup.ExclusionPolicy.ExclusiveOptional)
            for name in names:
                g.addAction(self.actions_[name])
        # 오른쪽부터 읽을 때는 왼쪽 화살표가 다음이다
        for key, side in ((left, -1), (right, 1)):
            a = QAction(self)
            a.setShortcut(QKeySequence(key))
            a.triggered.connect(lambda _=False, s=side: self.step(-s if self.rtl else s))
            self.addAction(a)
        for key, d in ((Qt.Key.Key_Up, -1), (Qt.Key.Key_Down, 1)):
            a = QAction(self)
            a.setShortcut(QKeySequence(key))
            a.triggered.connect(lambda _=False, d=d: self.web.scroll(d * 90) if self.webtoon else self.step(d))
            self.addAction(a)
        esc = QAction(self)
        esc.setShortcut(QKeySequence(Qt.Key.Key_Escape))
        esc.triggered.connect(lambda: self.toggle_full() if self.isFullScreen() else None)
        self.addAction(esc)
        self.menu = QMenu(self)
        for name in ("open", "open_folder", "prev_comic", "next_comic", None, "fit", "actual", "width", "rotate", None, "one", "two", "webtoon", "rtl", None,
                     "bar", "thumbs", "info", None, "slideshow", "full", None, "copy", "copy_to", "reveal", "trash", None, "settings", "update", "about", None, "quit"):
            if name == "settings":
                self.menu.addMenu(self._settings_menu())
            else:
                self.menu.addAction(self.actions_[name]) if name else self.menu.addSeparator()
        for name in ("update", "auto_update"):  # Store판은 Store가 업데이트한다
            self.actions_[name].setVisible(not store.IS_PACKAGED)

    def _settings_menu(self) -> QMenu:
        m = QMenu(tr("settings"), self.menu)
        langs = m.addMenu(tr("language"))
        group = QActionGroup(langs)
        for code, name in (("", tr("lang_auto")), *i18n.LANGS.items()):
            a = group.addAction(langs.addAction(name))
            a.setCheckable(True)
            a.setChecked(self.cfg["lang"] == code)
            a.triggered.connect(lambda _=False, c=code: QTimer.singleShot(0, lambda: self.app.set_language(c)))
        m.addAction(self.actions_["auto_update"])
        m.addAction(self.actions_["default_app"])
        return m

    def _tip(self, name: str) -> str:
        a = self.actions_[name]
        key = a.shortcut().toString(QKeySequence.SequenceFormat.NativeText)
        return f"{a.text()} ({key})" if key else a.text()

    def run(self, name: str):
        """막대 단추. 오른쪽부터 읽을 때 왼쪽 단추는 다음 쪽이다."""
        if name in ("prev", "next") and self.rtl:
            name = "next" if name == "prev" else "prev"
        self.actions_[name].trigger()

    def show_menu(self):
        b = self.bar.b["menu"]
        at = b.mapToGlobal(QPoint(b.width(), 0)) if b.isVisible() else QCursor.pos()
        size = self.menu.sizeHint()
        self.menu.popup(at - QPoint(size.width(), size.height() + 4) if b.isVisible() else at)

    def contextMenuEvent(self, e):
        self.menu.popup(e.globalPos())

    # ------------------------------------------------------------ 열기
    @property
    def count(self) -> int:
        return len(self.source.names) if self.source else 0

    @property
    def _layout_key(self) -> str:
        return "comic_layout" if self.comic else "layout"

    @property
    def layout_(self) -> str:
        """사진과 만화가 보기 방식을 따로 기억한다."""
        return self.cfg[self._layout_key]

    @property
    def rtl(self) -> bool:
        return self.cfg["right_to_left"] and self.layout_ == "two"

    @property
    def webtoon(self) -> bool:
        return self.layout_ == "webtoon" and self.count > 0

    @property
    def wide(self) -> list[bool]:
        return [s.width() > s.height() for s in self.sizes]

    @property
    def comic(self) -> bool:
        return bool(self.source and self.source.is_archive)

    def open_path(self, path: str | Path) -> bool:
        try:
            source, index = open_source(path)
        except SourceError:
            self.tell(tr("open_failed"))
            return False
        if not source.names:
            source.close()
            self.tell(tr("no_pictures"))
            return False
        self._close_source()
        self._save_page()                       # 같은 만화를 다시 열 때도 지금 쪽에서
        resumed = self._saved_page(source) if source.is_archive else 0
        index = resumed or index
        self.source = source
        self.sizes, self._measuring = [QSize()] * len(source.names), False
        self._exif_of = (-1, {})
        self.loader = Loader(source, lambda i, r, s=source: self._decoded.emit(s, i, r))
        self.strip.set_source(source)
        self.preview.set_source(source)
        self._pair()
        self.index, self.direction = index, 1
        if self.layout_ != "one":
            self._measure()
        self.canvas.message = ""
        self._place()                           # 띠가 나타나 줄어든 크기로 읽도록 자리부터 잡는다
        self._turned()
        self._enter_webtoon()
        if resumed:
            self.tell(tr("resumed", n=self.index + 1))
        return True

    # ---- 만화의 읽던 쪽과 앞뒤 파일
    @staticmethod
    def _place_key(source) -> str:
        return hashlib.sha1(os.path.normcase(os.path.abspath(source.path)).encode("utf-8", "replace")).hexdigest()[:16]

    def _saved_page(self, source) -> int:
        n = self.cfg["comic_pages"].get(self._place_key(source), 0)
        return n if type(n) is int and 0 < n < len(source.names) else 0

    def _save_page(self):
        """첫 쪽이거나 끝까지 읽었으면 지워서 다음에는 처음부터 연다."""
        if not self.comic:
            return
        places, key = self.cfg["comic_pages"], self._place_key(self.source)
        places.pop(key, None)
        if self.index and self.count - 1 not in self.pages:
            places[key] = self.index
            while len(places) > MAX_PLACES:
                del places[next(iter(places))]

    def open_next_comic(self, d: int):
        if not self.comic:
            return
        path = next_archive(self.source.path, d)
        if not path:
            self.tell(tr("last_comic" if d > 0 else "first_comic"))
        elif self.open_path(path) and self.note.isHidden():
            self.tell(path.name)

    def _at_last_page(self):
        if self.comic and next_archive(self.source.path, 1):
            self.tell(tr("comic_end"))

    def _close_source(self):
        self._save_page()
        self._stop_movie()
        self._slide.stop()
        self.strip.stop()
        self.web.stop()
        self.preview.stop()
        if self.loader:
            self.loader.close()
            self.source.close()
        self.source = self.loader = None
        self.errors, self._shown = {}, None

    def _measure(self):
        """두 쪽 짝짓기와 웹툰 자리 셈에 쓸 가로세로를 뒤에서 한 번만 잰다."""
        if self._measuring:
            return
        self._measuring = True
        source = self.source

        def work():
            out = []
            for i in range(len(source.names)):
                if self.source is not source:
                    return
                try:
                    s = full_size(source.read(i))
                except Exception:
                    s = QSize()
                out.append(s)
            self._measured.emit(source, out)
        threading.Thread(target=work, daemon=True).start()

    def _on_measured(self, source, sizes):
        if source is not self.source:
            return
        before, self.sizes = self.wide, sizes
        if self.webtoon:
            self.web.set_sizes(sizes)
        elif self.wide != before and self.layout_ == "two":
            self._pair()
            self.index = self._spread_start(self.index)
            self._turned()

    def _pair(self):
        n = self.count
        self.spreads = pair_pages(self.wide) if self.layout_ == "two" else [(i,) for i in range(n)]
        self._spread_of = {i: k for k, s in enumerate(self.spreads) for i in s}

    def ask_open(self):
        pat = " ".join(f"*{s}" for s in sorted(IMAGE_SUFFIXES | ARCHIVE_SUFFIXES))
        path, _ = QFileDialog.getOpenFileName(self, tr("open"), self._folder(), f"{tr('filter')} ({pat})")
        if path:
            self.open_path(path)

    def ask_folder(self):
        path = QFileDialog.getExistingDirectory(self, tr("open_folder"), self._folder())
        if path:
            self.open_path(path)

    def _folder(self) -> str:
        return "" if not self.source else str(self.source.path.parent if self.comic else self.source.path)

    # ------------------------------------------------------------ 넘기기와 보이기
    @property
    def pages(self) -> tuple[int, ...]:
        return self.spreads[self._spread_of[self.index]] if self.count else ()

    def step(self, d: int):
        if self.webtoon:
            if d > 0 and self.web.at_end():
                self._at_last_page()
            self.web.page(d)
        elif self.count:
            k = self._spread_of[self.index] + d
            if 0 <= k < len(self.spreads):
                self.direction = d
                self.index = self.spreads[k][0]
                self._turned()
            elif d > 0:
                self._at_last_page()

    def go(self, i: int):
        if self.webtoon and 0 <= i < self.count:
            self.web.go(i)
        elif 0 <= i < self.count and i not in self.pages:
            self.direction = 1 if i > self.index else -1
            self.index = self._spread_start(i)
            self._turned()

    def _spread_start(self, i: int) -> int:
        return self.spreads[self._spread_of[i]][0]

    def _box(self) -> QSize:
        return self.canvas.view().toSize().expandedTo(QSize(64, 64))

    def _turned(self):
        self._stop_movie()
        self._full = False
        self._shown = None
        self._reload()
        self._read_exif()
        self.strip.set_current(self.pages, self.rtl)
        self._sync()

    def _reload(self):
        if self.loader and not self.webtoon:
            self.loader.request(list(self.pages), self._box(), self.direction)
            self._try_show()

    def _want_full(self):
        if self.canvas.mode == FIT and self._shown and self._shown[2] != self._box().toTuple():
            return                              # 영역 크기만 바뀐 것 — 곧 새 크기로 다시 읽는다
        if self.loader and not self._full:
            self._full = True
            self.loader.request(list(self.pages), None, ahead=0, behind=0)
            QTimer.singleShot(0, self._try_show)

    def _try_show(self):
        """이 쪽들이 모두 준비됐으면 보인다. 그 전에는 앞 그림을 그대로 둔다."""
        if not self.loader:
            return
        pages = self.pages
        for full in ((True, False) if self._full else (False,)):
            pics = {i: self.loader.get(i, None if full else self._box()) for i in pages}
            if not all(pics[i] or i in self.errors for i in pages):
                continue
            key = (pages, full, self._box().toTuple() if not full else None)
            if key == self._shown:
                return
            same = self._shown is not None and self._shown[0] == pages
            self._shown = key
            order = [pics[i] for i in screen_order(pages, self.rtl) if pics[i]]
            self.canvas.message = "" if order else self.errors[pages[0]]
            self.canvas.detail = tr("bad_sub") if self.canvas.message == tr("bad_picture") else ""
            if self._movie and same:            # 재생하던 그림은 그 장면에서 크기만 바꾼다
                self._movie.setScaledSize(order[0].image.size())
                order = [Picture(self._movie.currentImage(), order[0].full, True)]
            self.canvas.show_pictures(order, keep_view=same)
            if not self._movie and len(order) == 1 and order[0].animated:
                self._play(order[0])
            self._sync_title()
            self._sync_info()
            if not order:
                self._sync()                    # 못 쓰는 도구를 끈다
            return

    def _play(self, pic: Picture):
        """움직이는 그림. 첫 장은 이미 보였고, 이어지는 장면만 바꿔 끼운다."""
        try:
            data = self.source.read(self.pages[0])
        except SourceError:
            return
        buf = QBuffer(self)
        buf.setData(QByteArray(data))
        buf.open(QIODevice.OpenModeFlag.ReadOnly)
        self._movie_data = buf
        self._movie = movie = QMovie(buf, QByteArray(), self)
        movie.setScaledSize(pic.image.size())

        def frame(_):
            image = movie.currentImage()
            if movie is self._movie and not image.isNull():
                self.canvas.set_frame(Picture(image, pic.full, True))
        movie.frameChanged.connect(frame)
        movie.start()

    def _stop_movie(self):
        if self._movie:
            self._movie.stop()
            self._movie.deleteLater()
            self._movie_data.deleteLater()
        self._movie = self._movie_data = None

    def _on_decoded(self, source, i, result):
        if source is not self.source:
            return
        if isinstance(result, Exception):
            self.errors[i] = tr("encrypted") if str(result) == "encrypted" else tr("bad_picture")
        if i in self.pages:
            self._try_show()

    # ------------------------------------------------------------ 켜고 끄기
    def set_mode(self, mode: str):
        self.cfg["mode"] = mode
        self.canvas.set_mode(mode)
        self._sync()

    def toggle(self, key: str):
        self.cfg[key] = not self.cfg[key]
        if key == "right_to_left":
            if self.cfg[key] and self.layout_ != "two":
                self.set_layout("two")
            elif self.source:
                self._turned()
        if key == "show_bar" and not self.cfg[key]:
            self._peek = False
            if not self.cfg["bar_tip_seen"]:
                self.cfg["bar_tip_seen"] = True
                self.tell(tr("bar_off"))
        self._place()
        self._read_exif()
        self._sync()

    def set_layout(self, layout: str):
        """한 쪽 · 두 쪽 · 웹툰. 보던 쪽은 그대로 둔다."""
        if layout == self.layout_:
            self._sync()
            return
        self.cfg[self._layout_key] = layout
        if self.source:
            self._slide.stop()
            self.web.stop()
            if layout != "one":
                self._measure()
            self._pair()
            self.index = self._spread_start(self.index)
            self._place()
            self._turned()
            self._enter_webtoon()
        self._sync()

    def _enter_webtoon(self):
        if self.webtoon:
            self.web.start(self.source, self.sizes, self.index)

    def _web_page(self, i: int):
        self.index = i
        self._read_exif()
        self.strip.set_current((i,), False)
        self._sync()

    def zoom(self, factor: float):
        self.web.zoom(factor) if self.webtoon else self.canvas.zoom(factor)

    def _preview_at(self, i: int, x: int):
        pos = self.bar.position
        at = pos.mapTo(self, QPoint(x, 0)).x() if i >= 0 else 0
        self.preview.show_page(i, at, self.height() - T.BAR_H - 6)

    # ------------------------------------------------------------ 정보 칸
    def _read_exif(self):
        """정보 칸이 켜져 있을 때만 뒤에서 읽는다."""
        if not self.cfg["show_info"] or not self.count or self._exif_of[0] == self.index:
            self._sync_info()
            return
        source, i = self.source, self.index
        self._exif_of = (i, {})
        self._sync_info()

        def work():
            try:
                found = read_exif(source.read(i))
            except Exception:
                found = {}
            self._exif.emit(source, i, found)
        threading.Thread(target=work, daemon=True).start()

    def _on_exif(self, source, i, found):
        if source is self.source and i == self.index:
            self._exif_of = (i, found)
            self._sync_info()

    def _sync_info(self):
        if not self.cfg["show_info"] or not self.count:
            return
        i, path = self.index, self._current_file()
        full = self.sizes[i]
        if full.isEmpty() and self.canvas.pictures and self._shown and self._shown[0] == self.pages:
            pics = dict(zip((k for k in screen_order(self.pages, self.rtl) if k not in self.errors), self.canvas.pictures))
            full = pics[i].full if i in pics else full
        dims = ""
        if not full.isEmpty():
            n = full.width() * full.height()
            dims = f"{full.width()} × {full.height()}"
            if n >= 1e6:
                dims += f"  ({tr('mp', man=round(n / 1e4), mp=f'{n / 1e6:.1f}')})"
        rows = [("i.name", Path(self.source.names[i]).name), ("i.dims", dims)]
        try:
            st = (path or self.source.path).stat()
            when = datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M")
        except (OSError, ValueError, OverflowError):
            st, when = None, ""
        if path:
            rows += [("i.size", human_size(st.st_size) if st else ""), ("i.modified", when),
                     ("i.folder", long_path(path.parent))]
        else:
            rows += [("i.archive", self.source.path.name), ("i.folder", long_path(self.source.path.parent))]
        found = self._exif_of[1] if self._exif_of[0] == i else {}
        if found:
            rows += [("", "")] + [(f"i.{k}", found.get(k, ""))
                                  for k in ("taken", "camera", "lens", "exposure", "focal", "gps")]
        self.panel.set_rows(rows)

    def toggle_slides(self):
        self._slide.stop() if self._slide.isActive() or not self.count else self._slide.start()
        self._sync()

    def _slide_next(self):
        self.go(0) if self.pages == self.spreads[-1] else self.step(1)

    def toggle_full(self):
        if self.isFullScreen():
            self.showMaximized() if self._was_max else self.showNormal()
        else:
            self._was_max = self.isMaximized()
            self.showFullScreen()
        self._peek = False
        self._show_cursor()
        self._place()
        self._sync()

    @property
    def busy_watching(self) -> bool:
        """감상 중이라 창을 띄워 방해하지 않아야 할 때."""
        return self.isFullScreen() or self._slide.isActive()

    # ------------------------------------------------------------ 파일
    def current_path(self) -> tuple[Path, int] | None:
        """지금 연 것과 쪽 번호."""
        return (self._current_file() or self.source.path, self.index) if self.count else None

    def _current_file(self) -> Path | None:
        return self.source.file_path(self.index) if self.count else None

    def copy_image(self):
        """화면에 맞춰 줄인 것이 아니라 원본 크기로 복사한다. 두 쪽 보기에서는 앞쪽 하나."""
        if not self.canvas.pictures:
            return
        try:
            image = decode(self.source.read(self.index)).image
        except Exception as ex:
            self.tell(tr("copy_failed", why=self._why(ex)))
            return
        QGuiApplication.clipboard().setImage(image)
        self.tell(tr("copied"))

    @staticmethod
    def _why(ex: Exception) -> str:
        return tr("encrypted") if str(ex) == "encrypted" else getattr(ex, "strerror", None) or str(ex)

    def copy_to(self):
        if not self.count:
            return
        folder = QFileDialog.getExistingDirectory(self, tr("copy_to"), self.cfg["copy_folder"] or self._folder())
        if folder:
            self.cfg["copy_folder"] = folder
            self.copy_into(Path(folder))

    def copy_into(self, folder: Path):
        i = self.index
        target = unique_path(folder / Path(self.source.names[i]).name)
        try:
            src = self.source.file_path(i)
            shutil.copy2(src, target) if src else target.write_bytes(self.source.read(i))
        except (OSError, SourceError) as ex:
            self.tell(tr("copy_failed", why=self._why(ex)))
        else:
            self.tell(tr("copied_to", name=folder.name or str(folder)))

    def reveal(self):
        """탐색기를 열고 지금 파일을 골라 둔다. 압축 파일 속 그림이면 그 압축 파일."""
        if self.count:
            path = self._current_file() or self.source.path
            explorer = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "explorer.exe")
            subprocess.Popen(f'"{explorer}" /select,"{os.path.abspath(path)}"')

    def trash(self):
        path = self._current_file()
        if not path:
            return
        if not QFile.moveToTrash(str(path)):
            self.tell(tr("trash_failed"))
            return
        i, folder = self.index, self.source.path
        mode_dir = self.direction
        try:
            source, _ = open_source(folder)
        except SourceError:
            source = None
        self._close_source()
        if source and source.names:
            self.open_path(folder / source.names[min(i, len(source.names) - 1)])
            self.direction = mode_dir
        else:
            self.canvas.message = ""
            self.canvas.show_pictures([])
            self.strip.set_source(None)
            self._place()
            self._sync()
        self.tell(tr("trashed"))

    # ------------------------------------------------------------ 배치와 표시
    def _place(self):
        w, h = self.width(), self.height()
        full = self.isFullScreen()
        pinned = self.cfg["show_bar"] and not full
        thumbs = self.cfg["show_thumbs"] and not full and self.count > 0
        info = self.cfg["show_info"] and not full and self.count > 0
        bottom = h
        if pinned or self._peek:
            self.bar.setGeometry(0, h - T.BAR_H, w, T.BAR_H)
        if pinned:
            bottom -= T.BAR_H
        if thumbs:
            bottom -= T.STRIP_H
            self.strip.setGeometry(0, bottom, w, T.STRIP_H)
        self.strip.setVisible(thumbs)
        self.bar.setVisible(pinned or self._peek)
        self.bar.raise_()
        self.panel.setVisible(info)
        if info:                                # 좁은 창에서는 그림 옆자리 대신 위에 겹친다
            self.panel.setGeometry(w - T.INFO_W, 0, T.INFO_W, bottom)
            if w >= T.INFO_W * 2.5:
                w -= T.INFO_W
        self.web.setGeometry(0, 0, w, bottom)
        self.web.setVisible(self.webtoon)
        self.canvas.setVisible(not self.webtoon)
        if self.canvas.size() != QSize(w, bottom):
            self.canvas.setGeometry(0, 0, w, bottom)
            self._resized.start()               # 새 크기에 맞춰 다시 읽는다
        a, b = self.open_button, self.folder_button
        for x in (a, b):
            x.setVisible(not self.count)
            x.adjustSize()
        a.move((w - a.width() - b.width() - 8) // 2, bottom // 2 + 26)
        b.move(a.x() + a.width() + 8, a.y())
        self.drop_frame.setGeometry(0, 0, w, bottom)
        self._place_note()

    def _place_note(self):
        self.note.adjustSize()
        self.note.move((self.canvas.width() - self.note.width()) // 2,
                       self.canvas.height() - self.note.height() - (T.BAR_H + 16 if self._peek else 20))
        self.note.raise_()

    def tell(self, text: str):
        self.note.setText(text)
        self._place_note()
        self.note.show()
        self._note_timer.start()

    def _peek_at(self, y: int, inside: bool):
        """막대가 고정되지 않았을 때 아래 끝에서만 잠깐 보인다."""
        if self.cfg["show_bar"] and not self.isFullScreen():
            return
        h = self.height()
        want = inside and (y >= h - PEEK or (self._peek and y >= h - T.BAR_H))
        if self.menu.isVisible():
            want = self._peek
        if want != self._peek:
            self._peek = want
            self._place()

    def _sync_zoom(self):
        scale = self.web.page_width() / PAGE_W if self.webtoon else self.canvas.scale if self.canvas.pictures else 0
        self.bar.percent.setText(f"{scale * 100:.0f}%" if scale else "")
        mode = self.canvas.mode if self.canvas.mode != FREE else ""
        self.bar.modes.set_current(mode)
        for m in ("fit", "actual", "width"):
            self.actions_[m].setChecked(m == mode)

    def _sync(self):
        c, n, pages = self.cfg, self.count, self.pages
        label = f"{pages[0] + 1}–{pages[-1] + 1}" if len(pages) > 1 else f"{pages[0] + 1}" if pages else ""
        self.bar.position.set_state(self.index, n, self.rtl)
        self.bar.layouts.set_current(self.layout_)
        for name, on in (("one", self.layout_ == "one"), ("two", self.layout_ == "two"),
                         ("webtoon", self.layout_ == "webtoon"),
                         ("rtl", self.rtl), ("thumbs", c["show_thumbs"]), ("info", c["show_info"]),
                         ("slideshow", self._slide.isActive()), ("full", self.isFullScreen()), ("bar", c["show_bar"]),
                         ("auto_update", c["update_check"])):
            self.actions_[name].setChecked(on)
            if name in self.bar.b and name != "full":
                self.bar.b[name].set_on(on)
        for name in ("prev_comic", "next_comic"):
            self.actions_[name].setVisible(self.comic)
        self.actions_["reveal"].setEnabled(n > 0)
        full = self.isFullScreen()
        self.bar.b["full"].set_icon("exit_full" if full else "full")
        self.bar.b["full"].set_tip(f"{tr('exit_full')} (Esc)" if full else self._tip("full"))
        self.bar.b["slideshow"].set_icon("pause" if self._slide.isActive() else "slideshow")
        for name, other, arrow in (("prev", "next", "←"), ("next", "prev", "→")):
            self.bar.b[name].set_tip(f"{tr(other if self.rtl else name)} ({arrow})")
        self.bar.set_state(self.comic, self.layout_, full, not n)
        self.bar.set_count(f"{label} / {n}" if n else "", n)
        single = bool(self._current_file())
        bad = n > 0 and all(i in self.errors for i in pages)
        spread = self._spread_of[self.index] if n else 0
        for name in ("prev", "next", "first", "last", "fit", "actual", "width", "zoom_in", "zoom_out", "rotate",
                     "slideshow", "copy", "copy_to", "trash"):
            on = n > 0 and (single or name != "trash")
            if self.webtoon and name in ("fit", "actual", "width", "rotate", "slideshow", "copy"):
                on = False
            if not self.webtoon:
                if bad and name in ("fit", "actual", "width", "zoom_in", "zoom_out", "rotate", "copy"):
                    on = False
                if name in ("prev", "first") and spread == 0 or name in ("next", "last") and spread == len(self.spreads) - 1:
                    on = False
            self.actions_[name].setEnabled(on)
            if name in self.bar.b:              # 오른쪽부터 읽을 때 왼쪽 단추는 다음 쪽이다
                shown = {"prev": "next", "next": "prev"}.get(name, name) if self.rtl else name
                self.bar.b[shown].setEnabled(on)
        self.bar.modes.setEnabled(n > 0 and not bad)
        if not n:
            self.canvas.message, self.canvas.detail = tr("empty"), tr("empty_sub")
            self.canvas.update()
        self._sync_zoom()
        self._sync_title()
        self._place()

    def _sync_title(self):
        if not self.count:
            self.setWindowTitle(tr("app.name"))
            return
        name = self.source.path.name if self.comic else self.source.names[self.index]
        parts = [name]
        if not self.comic and self.canvas.pictures and self._shown and self._shown[0] == self.pages:
            s = self.canvas.pictures[0].full
            parts.append(f"{s.width()} × {s.height()}")
            try:
                parts.append(human_size(self._current_file().stat().st_size))
            except OSError:
                pass
        self.setWindowTitle("   ".join(parts))

    # ------------------------------------------------------------ 창 사건
    def eventFilter(self, obj, e):
        if e.type() == QEvent.Type.MouseMove and isinstance(obj, QWidget) and obj.window() is self:
            p = self.mapFromGlobal(e.globalPosition().toPoint())
            self._peek_at(p.y(), self.rect().contains(p))
            if p != self._mouse_at:
                self._mouse_at = p
                self._show_cursor()
        return False

    def _show_cursor(self):
        for w in (self.canvas, self.web):
            if w.cursor().shape() == Qt.CursorShape.BlankCursor:
                w.unsetCursor()
        if self.isFullScreen():
            self._still.start()

    def _hide_cursor(self):
        if self.isFullScreen() and not self._peek and not self.menu.isVisible() and self.count:
            for w in (self.canvas, self.web):
                w.setCursor(Qt.CursorShape.BlankCursor)

    def leaveEvent(self, _):
        self._peek_at(-1, False)

    def resizeEvent(self, _):
        self._place()

    def showEvent(self, _):
        self._place()
        T.dark_title(self)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() and e.mimeData().urls()[0].isLocalFile():
            e.acceptProposedAction()
            self.drop_frame.show()
            self.drop_frame.raise_()

    def dragLeaveEvent(self, _):
        self.drop_frame.hide()

    def dropEvent(self, e):
        self.drop_frame.hide()
        e.acceptProposedAction()
        self.open_path(e.mimeData().urls()[0].toLocalFile())

    def bring_to_front(self):
        if self.isMinimized():
            self.showMaximized() if self.isMaximized() else self.showNormal()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, e):
        if not self.isFullScreen():
            self.cfg["maximized"] = self.isMaximized()
            if not self.isMaximized():
                self.cfg["size"] = [self.width(), self.height()]
        QApplication.instance().removeEventFilter(self)
        self._close_source()
        self.cfg.save()
        e.accept()
