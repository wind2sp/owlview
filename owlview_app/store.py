"""Microsoft Store(MSIX) 패키지로 실행 중인지 알아내기.

Store판은 업데이트를 Store가 하므로 GitHub 자동 업데이트를 쓰지 않고(updater.supported), '연결 프로그램'은 패키지
매니페스트가 등록하므로 HKCU 레지스트리를 쓰지 않으며(shell.py), 앱 ID도 직접 정하지 않는다(app.py).
"""
from __future__ import annotations

import sys

APP_ID = "Owlview"               # 매니페스트의 <Application Id>
ERROR_INSUFFICIENT_BUFFER = 122


def _package_call(fn_name: str) -> tuple[int, str]:
    """(반환 코드, 값). 패키지가 아니면 15700(APPMODEL_ERROR_NO_PACKAGE)."""
    if sys.platform != "win32":
        return -1, ""
    try:
        import ctypes
        from ctypes import wintypes
        fn = getattr(ctypes.windll.kernel32, fn_name)
        fn.argtypes = [ctypes.POINTER(ctypes.c_uint32), wintypes.LPWSTR]
        fn.restype = ctypes.c_long
        n = ctypes.c_uint32(0)
        rc = fn(ctypes.byref(n), None)
        if rc != ERROR_INSUFFICIENT_BUFFER:
            return rc, ""
        buf = ctypes.create_unicode_buffer(n.value)
        rc = fn(ctypes.byref(n), buf)
        return rc, buf.value if rc == 0 else ""
    except Exception:
        return -1, ""


def detect_packaged() -> bool:
    return _package_call("GetCurrentPackageFullName")[0] in (0, ERROR_INSUFFICIENT_BUFFER)


def aumid() -> str:
    """패키지 앱의 AppUserModelID (<패키지 패밀리 이름>!Owlview). 패키지가 아니면 ''."""
    fam = _package_call("GetCurrentPackageFamilyName")[1]
    return f"{fam}!{APP_ID}" if fam else ""


IS_PACKAGED = detect_packaged()
