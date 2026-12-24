r"""앱 만들기:  python build.py   → dist\Owlview\Owlview.exe, dist\Owlview-win64.zip
만든 앱으로 --selftest를 돌려 통과해야 zip을 만든다. --zip-only: exe를 서명한 것으로 바꾼 뒤 다시 점검하고 묶는다."""
import hashlib
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from owlview_app import __version__

NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
APP = HERE / "dist" / "Owlview"
LEGAL = ("LICENSE", "NOTICE", "THIRD_PARTY_NOTICES.md")
EXCLUDES = ("tkinter", "numpy", "PySide6.QtQuick", "PySide6.QtQml", "PySide6.QtOpenGL", "PySide6.QtOpenGLWidgets",
            "PySide6.QtSvgWidgets", "PySide6.QtTest", "PySide6.QtSql", "PySide6.QtPdf", "PySide6.QtDBus",
            "PIL.ImageTk", "PIL.ImageQt", "PIL._imagingtk", "PIL.ImageCms", "PIL._imagingcms", "unittest", "pydoc")

# 쓰지 않는데 딸려 오는 것: Qt 가상 키보드(GPL 전용)·QML·PDF, 소프트웨어 OpenGL, 쓰지 않는 플러그인, Qt용 OpenSSL 사본.
# (업데이트 확인은 Python urllib가 하므로 Python의 libssl-3.dll은 남긴다)
PRUNE = ("*VirtualKeyboard*", "*virtualkeyboard*", "Qt6Qml*", "Qt6Quick*", "QtQml*", "QtQuick*", "Qt6Pdf*",
         "Qt6OpenGL*", "opengl32sw.dll", "*qwbmp*", "*qicns*", "*qpdf*", "*qdirect2d*", "*qminimal*",
         "*qtuiotouchplugin*", "libssl-3-x64.dll", "libcrypto-3-x64.dll", "qtbase_*.qm", "qt_*.qm")
PRUNE_DIRS = ("tls", "networkinformation", "platforminputcontexts")


def version_file() -> Path:
    """exe 속성. FileDescription은 작업 표시줄과 작업 관리자에 보이는 이름이라 제품 이름만 적는다."""
    v = tuple(([int(x) for x in __version__.split(".")] + [0] * 4)[:4])
    out = HERE / "build" / "version_info.txt"
    out.parent.mkdir(exist_ok=True)
    fields = {"CompanyName": "NINEROW partners Co., Ltd.", "FileDescription": "Owlview", "FileVersion": __version__,
              "InternalName": "Owlview", "OriginalFilename": "Owlview.exe", "ProductName": "Owlview",
              "LegalCopyright": "(C) 2026 NINEROW partners Co., Ltd. and Owlview contributors. GPL-3.0-or-later",
              "ProductVersion": __version__}
    strings = ", ".join(f"StringStruct({k!r}, {s!r})" for k, s in fields.items())
    out.write_text(f"VSVersionInfo(ffi=FixedFileInfo(filevers={v}, prodvers={v}, mask=0x3f, flags=0x0, OS=0x40004, "
                   f"fileType=0x1, subtype=0x0, date=(0, 0)), kids=[StringFileInfo([StringTable('040904B0', "
                   f"[{strings}])]), VarFileInfo([VarStruct('Translation', [0x0409, 1200])])])\n", "utf-8")
    return out


def prune():
    n = 0
    found = [p / d for p in APP.rglob("plugins") for d in PRUNE_DIRS] + [f for pat in PRUNE for f in APP.rglob(pat)]
    for f in found:
        if f.is_dir():
            shutil.rmtree(f)
            n += 1
        elif f.exists():
            f.unlink()
            n += 1
    print(f"pruned {n} unused files")


def make_zip():
    for n in LEGAL:
        shutil.copy2(HERE / n, APP / n)
    shutil.copytree(HERE / "licenses", APP / "licenses", dirs_exist_ok=True)
    out = HERE / "dist" / "Owlview-win64.zip"
    tmp = out.with_suffix(".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in sorted(APP.rglob("*")):
            if f.is_file():
                z.write(f, Path("Owlview") / f.relative_to(APP))
    os.replace(tmp, out)
    h = hashlib.sha256(out.read_bytes()).hexdigest()
    out.with_name(out.name + ".sha256").write_text(f"{h}  {out.name}\n", "ascii")
    print(f"zip {out} {out.stat().st_size / 1e6:.1f}MB sha256 {h}")


def check():
    r = subprocess.run([str(APP / "Owlview.exe"), "--selftest"], creationflags=NOWIN)
    print("selftest", "PASS" if r.returncode == 0 else f"FAIL ({r.returncode})")
    if r.returncode:
        log = Path(os.environ["LOCALAPPDATA"]) / "Owlview" / "selftest.log"
        print(log.read_text("utf-8") if log.is_file() else "no selftest.log")
        sys.exit(r.returncode)


def main():
    if "--zip-only" not in sys.argv[1:]:
        cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", "--onedir", "--name", "Owlview",
               "--icon", str(HERE / "assets" / "app.ico"), "--version-file", str(version_file()),
               "--specpath", str(HERE / "build")]
        for src, dest in [*((f"assets/{n}", "assets") for n in ("app.ico", "app.png", "app_small.png")),
                          ("owlview_app/locales", "owlview_app/locales"), *((n, ".") for n in LEGAL), ("licenses", "licenses")]:
            cmd += ["--add-data", f"{HERE / src}{os.pathsep}{dest}"]
        for e in EXCLUDES:
            cmd += ["--exclude-module", e]
        subprocess.run([*cmd, str(HERE / "owlview_main.py")], check=True, cwd=HERE, creationflags=NOWIN)
        prune()
    check()
    make_zip()


if __name__ == "__main__":
    main()
