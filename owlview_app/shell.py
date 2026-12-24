"""Windows '연결 프로그램'과 기본 앱 목록에 뷰엉이를 올린다 (HKCU — 관리자 권한 없음).

기본 앱을 몰래 바꾸지 않는다. 사용자가 Windows 설정에서 고를 수 있게 등록만 한다.
Store판은 패키지 매니페스트가 등록하므로 레지스트리를 쓰지 않는다(store.py).
확장자를 바꾸면 packaging/installer/owlview.nsi의 목록도 같게 고친다(tests/test_release.py가 검사).
"""
from __future__ import annotations

import os
import sys

from . import store
from .i18n import tr
from .source import ARCHIVE_SUFFIXES, IMAGE_SUFFIXES

IMAGE, COMIC = "Owlview.Image", "Owlview.Comic"
TYPES = {**{e: IMAGE for e in sorted(IMAGE_SUFFIXES)}, **{e: COMIC for e in sorted(ARCHIVE_SUFFIXES)}}
BASE = r"Software\Classes"
APP_KEY = BASE + r"\Applications\Owlview.exe"
CAPS = r"Software\Owlview\Capabilities"
UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\Owlview"


def _set(path: str, values: dict):
    import winreg
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, path, 0, winreg.KEY_WRITE) as k:
        for name, val in values.items():
            if val is None:
                winreg.SetValueEx(k, name, 0, winreg.REG_NONE, b"")
            else:
                winreg.SetValueEx(k, name, 0, winreg.REG_SZ, val)


def _delete_tree(path: str):
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path, 0, winreg.KEY_ALL_ACCESS) as k:
            while True:
                try:
                    sub = winreg.EnumKey(k, 0)
                except OSError:
                    break
                _delete_tree(path + "\\" + sub)
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, path)
    except OSError:
        pass


def _delete_value(path: str, name: str):
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path, 0, winreg.KEY_WRITE) as k:
            winreg.DeleteValue(k, name)
    except OSError:
        pass


def register() -> None:
    if sys.platform != "win32" or store.IS_PACKAGED or not getattr(sys, "frozen", False):
        return
    exe = sys.executable
    for progid, name in ((IMAGE, tr("shell.image")), (COMIC, tr("shell.comic"))):
        _set(f"{BASE}\\{progid}", {"": name})
        _set(f"{BASE}\\{progid}\\DefaultIcon", {"": f"{exe},0"})
        _set(f"{BASE}\\{progid}\\shell\\open\\command", {"": f'"{exe}" "%1"'})
    _set(APP_KEY, {"FriendlyAppName": tr("app.brand")})
    _set(APP_KEY + r"\shell\open\command", {"": f'"{exe}" "%1"'})
    _set(APP_KEY + r"\SupportedTypes", {e: "" for e in TYPES})
    _set(CAPS, {"ApplicationName": tr("app.brand"), "ApplicationDescription": tr("about.tagline"),
                "ApplicationIcon": f"{exe},0"})
    _set(CAPS + r"\FileAssociations", TYPES)
    for ext, progid in TYPES.items():
        _set(rf"{BASE}\{ext}\OpenWithProgids", {progid: None})
    _set(r"Software\RegisteredApplications", {"Owlview": CAPS})
    _notify()


def unregister() -> None:
    if sys.platform != "win32" or store.IS_PACKAGED:
        return
    for ext, progid in TYPES.items():
        _delete_value(rf"{BASE}\{ext}\OpenWithProgids", progid)
    for key in (f"{BASE}\\{IMAGE}", f"{BASE}\\{COMIC}", APP_KEY, r"Software\Owlview"):
        _delete_tree(key)
    _delete_value(r"Software\RegisteredApplications", "Owlview")
    _notify()


def registered_here() -> bool:
    """이 exe가 등록돼 있는가."""
    if sys.platform != "win32" or store.IS_PACKAGED:
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, APP_KEY + r"\shell\open\command") as k:
            return winreg.QueryValueEx(k, "")[0].lower() == f'"{sys.executable}" "%1"'.lower()
    except OSError:
        return False


def sync_install_record() -> None:
    """설치판이면 '설치된 앱' 목록의 버전을 지금 버전에 맞춘다."""
    if sys.platform != "win32" or not getattr(sys, "frozen", False) or store.IS_PACKAGED:
        return
    import winreg
    from . import __version__
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY, 0,
                            winreg.KEY_QUERY_VALUE | winreg.KEY_SET_VALUE) as k:
            loc = winreg.QueryValueEx(k, "InstallLocation")[0]
            if os.path.normcase(os.path.abspath(loc)) == os.path.normcase(os.path.dirname(sys.executable)) \
                    and winreg.QueryValueEx(k, "DisplayVersion")[0] != __version__:
                winreg.SetValueEx(k, "DisplayVersion", 0, winreg.REG_SZ, __version__)
    except OSError:
        pass


def open_default_apps() -> None:
    """Windows 설정 › 기본 앱의 뷰엉이 화면. zip판은 처음 누를 때 등록부터 한다."""
    if not registered_here():
        register()
    aumid = store.aumid()
    uri = "ms-settings:defaultapps?" + (f"registeredAUMID={aumid}" if aumid else "registeredAppUser=Owlview")
    try:
        os.startfile(uri)
    except OSError:
        pass


def _notify():
    import ctypes
    ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)      # SHCNE_ASSOCCHANGED
