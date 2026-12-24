"""앱 시작 — 창은 하나만 켜고, 두 번째 실행은 연 파일을 첫 창에 넘긴다. 트레이와 자동 업데이트도 여기서 붙인다."""
from __future__ import annotations

import json
import os
import sys
import time

from PySide6.QtCore import QObject, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from . import __version__, i18n, store
from .common import APP_ID, NAME, Config, resource
from .i18n import tr
from .ui import theme
from .ui.window import Window

SERVER = f"{NAME}-" + (os.environ.get("USERNAME") or "user")
_mutex = None


def become_primary() -> bool:
    """먼저 켜진 뷰엉이가 되면 True. 탐색기에서 여러 파일을 한꺼번에 열 때 창이 여럿 뜨는 것을 막는다."""
    global _mutex
    if sys.platform != "win32":
        return True
    import ctypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateMutexW.restype = ctypes.c_void_p
    _mutex = k.CreateMutexW(None, False, f"Local\\{SERVER}")        # 프로세스가 끝나면 저절로 풀린다
    if _mutex and ctypes.get_last_error() == 183:                    # ERROR_ALREADY_EXISTS
        k.CloseHandle(ctypes.c_void_p(_mutex))
        _mutex = None
        return False
    return True


def send_to_running(path: str) -> bool:
    s = QLocalSocket()
    s.connectToServer(SERVER)
    if not s.waitForConnected(300):
        return False
    if sys.platform == "win32":     # 먼저 켜진 창이 앞으로 나올 수 있게 허락한다
        import ctypes
        ctypes.windll.user32.AllowSetForegroundWindow(-1)
    s.write(json.dumps({"path": path}).encode() + b"\n")
    s.waitForBytesWritten(1000)
    s.disconnectFromServer()
    return True


class App(QObject):
    def __init__(self, qapp: QApplication, cfg: Config):
        super().__init__()
        self.qapp, self.cfg = qapp, cfg
        self.updates = self.tray = None
        self.server = self._listen()
        self.win = self._window()

    def _window(self) -> Window:
        win = Window(self.cfg)
        win.app = self
        win.actions_["update"].triggered.connect(lambda: self.updates and self.updates.menu())
        win.actions_["about"].triggered.connect(self.about)
        return win

    def _listen(self) -> QLocalServer:
        QLocalServer.removeServer(SERVER)
        server = QLocalServer(self)
        server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)

        def connected():
            c = server.nextPendingConnection()

            def read():
                if c.canReadLine():
                    try:
                        path = json.loads(bytes(c.readLine()).decode()).get("path", "")
                    except (ValueError, AttributeError):
                        return
                    self.win.bring_to_front()
                    if path:
                        self.win.open_path(path)
            c.readyRead.connect(read)
            c.disconnected.connect(c.deleteLater)
            read()
        server.newConnection.connect(connected)
        server.listen(SERVER)
        return server

    def show(self):
        self.win.showMaximized() if self.cfg["maximized"] else self.win.show()

    def start_extras(self):
        """첫 그림을 보인 뒤에 해도 되는 것들."""
        from . import shell
        from .ui.update_ui import UpdateController
        self.updates = UpdateController(self)
        self._make_tray()
        shell.sync_install_record()

    # ------------------------------------------------------------ 트레이
    def _make_tray(self):
        if self.tray:
            self.tray.hide()
        self.tray = QSystemTrayIcon(self.qapp.windowIcon(), self)
        self.tray.setToolTip(f"{tr('app.name')} {__version__}")
        m = self.tray_menu = QMenu()
        m.addAction(tr("tray.open"), lambda: self.win.bring_to_front())
        self.tray_update = m.addAction(tr("update"), lambda: self.updates.menu())
        self.tray_update.setVisible(self.updates.enabled)
        m.addAction(tr("about"), self.about)
        m.addSeparator()
        m.addAction(tr("quit"), lambda: self.win.close())
        self.tray.setContextMenu(m)
        self.tray.activated.connect(lambda why: self.win.bring_to_front()
                                    if why == QSystemTrayIcon.ActivationReason.Trigger else None)
        self.tray.messageClicked.connect(lambda: self.updates.menu())
        self.tray.show()
        self._name_update()

    def _name_update(self):
        info = self.updates.pending
        text = tr("upd.menu_install", new=info["version"]) if info else tr("update")
        self.tray_update.setText(text)
        self.win.actions_["update"].setText(text)

    def update_found(self):
        self._name_update()

    def notify(self, msg: str):
        self.tray.showMessage(tr("app.name"), msg, self.qapp.windowIcon(), 5000)

    # ------------------------------------------------------------ 메뉴
    def about(self):
        from .ui.dialogs import About
        self.win.bring_to_front()
        About(self.win).exec()

    def set_language(self, code: str):
        """문구는 창을 만들 때 정해지므로 새 언어로 창을 다시 만든다."""
        from . import shell
        self.cfg["lang"] = code
        i18n.set_lang(code or None)
        theme.set_font(self.qapp, i18n.current())
        if shell.registered_here():
            shell.register()                    # 탐색기에 보이는 이름도 새 언어로
        old, path = self.win, self.win.current_path()
        geometry = old.saveGeometry()
        self.win = self._window()
        self.win.restoreGeometry(geometry)
        self.win.show()
        if path:
            self.win.open_path(path[0])
            self.win.go(path[1])
        old.close()
        self._make_tray()


def run_gui(argv: list[str]) -> int:
    if sys.platform == "win32" and not store.IS_PACKAGED:       # Store판은 패키지의 앱 ID를 쓴다
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    qapp = QApplication([sys.argv[0]])
    path = os.path.abspath(argv[0]) if argv else ""
    if not become_primary():
        end = time.monotonic() + 5              # 첫 창이 막 켜지는 중이면 잠깐 기다린다
        while time.monotonic() < end:
            if send_to_running(path):
                return 0
            time.sleep(.05)
    cfg = Config()
    i18n.set_lang(cfg["lang"] or None)
    qapp.setApplicationName(NAME)
    qapp.setWindowIcon(QIcon(str(resource("assets", "app.ico"))))
    qapp.setStyleSheet(theme.MENU_QSS)
    theme.set_font(qapp, i18n.current())
    app = App(qapp, cfg)
    app.show()
    if path:
        app.win.open_path(path)
    QTimer.singleShot(700, app.start_extras)
    code = qapp.exec()
    if app.tray:
        app.tray.hide()
    return code
