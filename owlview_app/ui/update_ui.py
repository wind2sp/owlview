"""자동 업데이트 화면 — 하루 한 번 뒤에서 확인하고, 새 버전이 있으면 바뀐 점을 보여 주고 묻는다. 엔진은 updater.py."""
from __future__ import annotations

import threading
import time

from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices

from .. import __version__, i18n, updater
from ..i18n import tr
from .dialogs import NewVersion, Progress, notice


class UpdateController(QObject):
    checked = Signal(object)                    # 버전 정보 또는 예외
    progress = Signal(object, object)
    verifying = Signal()
    finished = Signal(object, object)           # (종류, 경로) | None, 예외 | None

    def __init__(self, app):
        super().__init__(app)
        self.app, self.cfg = app, app.cfg
        self.pending: dict | None = None        # 찾았지만 아직 설치하지 않은 새 버전
        self.enabled = updater.supported()
        self._checking = self._manual = self._busy = self._cancel = False
        self._dialog: Progress | None = None
        self.checked.connect(self._on_checked)
        self.progress.connect(lambda d, t: self._dialog and self._dialog.set_progress(d, t))
        self.verifying.connect(lambda: self._dialog and self._dialog.set_checking())
        self.finished.connect(self._on_finished)
        if not self.enabled:
            return
        started = time.time()
        QTimer.singleShot(20000, lambda: threading.Thread(target=updater.cleanup, args=(started,), daemon=True).start())
        QTimer.singleShot(2500, self.daily)
        self._timer = QTimer(self, interval=6 * 3600 * 1000)
        self._timer.timeout.connect(self.daily)
        self._timer.start()

    def daily(self):
        if self.cfg["update_check"] and self.cfg["last_check"] != time.strftime("%Y-%m-%d"):
            self.check()

    def menu(self):
        """메뉴에서 누름: 찾아 둔 새 버전이 있으면 바로 묻고, 없으면 확인한다."""
        self.ask() if self.pending else self.check(manual=True)

    # ------------------------------------------------------------ 확인
    def check(self, manual: bool = False):
        self._manual |= manual                  # 확인 중에 메뉴를 눌렀으면 그 결과를 알려 준다
        if self._checking or self._busy:
            return
        self._checking = True

        def work():
            try:
                found = updater.fetch_info()
            except Exception as ex:
                found = ex
            self.checked.emit(found)
        threading.Thread(target=work, daemon=True).start()

    def _on_checked(self, info):
        manual, self._manual, self._checking = self._manual, False, False
        win = self.app.win
        if isinstance(info, Exception):
            if manual:
                notice(win, tr("upd.title"), tr("upd.check_fail"))
            return
        self.cfg["last_check"] = time.strftime("%Y-%m-%d")
        self.cfg.save()
        if not updater.is_newer(info):
            if manual:
                notice(win, tr("upd.title"), tr("upd.latest", cur=__version__))
            return
        self.pending = info
        self.app.update_found()
        if manual:
            self.ask()
        elif info.get("important") or self.cfg["skip_version"] != info["version"]:
            if win.busy_watching or not win.isActiveWindow():       # 감상 중에는 창으로 막지 않는다
                self.app.notify(tr("upd.notify", new=info["version"]))
            else:
                self.ask()

    # ------------------------------------------------------------ 묻고 설치
    def ask(self):
        if self._busy:
            return
        self._busy = True
        info = self.pending
        self.app.win.bring_to_front()
        d = NewVersion(self.app.win, info, updater.notes_for(info, i18n.current()))
        d.exec()
        self._busy = False
        if d.choice == "skip":
            self.cfg["skip_version"] = info["version"]
            self.cfg.save()
        elif d.choice == "now":
            self.install(info)

    def install(self, info: dict):
        kind, target = updater.file_kind(), updater.app_dir()
        if not updater.has_file(info, kind):
            self._fail(tr("upd.fail", err="no file for this edition"))
            return
        if kind == "win" and not updater.can_replace(target):
            self._fail(tr("upd.readonly", path=target))
            return
        self._busy, self._cancel = True, False
        self._dialog = Progress(self.app.win, self._stop)
        self._dialog.show()

        def work():
            try:
                got = updater.download(info, self.progress.emit, lambda: self._cancel, kind)
                if kind == "win":
                    self.verifying.emit()
                    got = updater.extract(got, info["version"])
                    updater.selftest(got)
                self.finished.emit((kind, got), None)
            except Exception as ex:
                self.finished.emit(None, ex)
        threading.Thread(target=work, daemon=True).start()

    def _stop(self):
        self._cancel = True

    def _on_finished(self, result, err):
        self._dialog.done(0)
        self._dialog = None
        self._busy = False
        if err is None:
            kind, path = result
            try:
                updater.launch_setup(path) if kind == "setup" else updater.launch_finish(path, updater.app_dir())
            except Exception as ex:
                err = ex
        if err is None:
            self.app.win.close()                # 설정을 저장하고 끝나면 새 버전이 켜진다
            self.app.qapp.quit()
        elif not self._cancel:
            self._fail(tr("upd.fail", err=err))

    def _fail(self, text: str):
        if notice(self.app.win, tr("upd.title"), text, ("page", tr("upd.open_page"), "primary")) == "page":
            QDesktopServices.openUrl(QUrl(updater.DOWNLOAD_PAGE))
