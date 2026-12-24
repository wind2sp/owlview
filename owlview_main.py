"""뷰엉이(Owlview) 시작 파일.

  Owlview.exe [그림·폴더·ZIP·CBZ]          창 열기
  Owlview.exe --selftest                   자체 점검 (빌드·자동 업데이트)
  Owlview.exe --finish-update <폴더> <pid>  자동 업데이트 마무리
  Owlview.exe --register-shell | --unregister-shell   설치 프로그램이 부름
"""
import sys


def main() -> int:
    argv = sys.argv[1:]
    if argv[:1] == ["--selftest"]:
        from owlview_app.selftest import run
        return run()
    if argv[:1] == ["--finish-update"] and len(argv) >= 3:
        from owlview_app.updater import finish_update
        return finish_update(argv[1], argv[2])
    if argv[:1] in (["--register-shell"], ["--unregister-shell"]):
        from owlview_app import i18n, shell
        from owlview_app.common import Config
        i18n.set_lang(Config()["lang"] or None)
        shell.register() if argv[0] == "--register-shell" else shell.unregister()
        return 0
    from owlview_app.app import run_gui
    code = run_gui(argv)
    # 설정 저장과 스레드 정리는 창을 닫을 때 끝났다. 파이썬이 Qt 객체를 하나씩 치우다 가끔 죽는 단계(0xC0000409)를 건너뛴다.
    # os._exit도 DLL 정리에서 죽으므로 TerminateProcess를 쓴다.
    if sys.platform == "win32":
        import ctypes
        k = ctypes.windll.kernel32
        k.TerminateProcess(ctypes.c_void_p(-1), code)      # -1 = 지금 프로세스
    return code


if __name__ == "__main__":
    sys.exit(main())
