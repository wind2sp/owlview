# Owlview Windows 설치 프로그램

`owlview.nsi`(NSIS 3)와 그것을 만드는 `make_installer.py`. 화면과 스위치는 집사(Zipsa) 설치 프로그램과 같다.

```
python build.py                                  # dist\Owlview\
python packaging\installer\make_installer.py     # dist\Owlview-win64-setup.exe (+ .sha256)
```

- 이 계정에만 설치: `%LOCALAPPDATA%\Programs\Owlview`. 끝에 `Owlview.exe --register-shell`로 '연결 프로그램'에 올리고, 제거할 때 지운다. 기본 앱은 바꾸지 않는다.
- 언어 4개, 업데이트·다시 설치·이전 버전 설치 화면, 설치 위치와 바탕화면 바로가기 옵션.
- 설정(`%APPDATA%\Owlview`)은 제거 화면에서 고를 때만 지운다. 사진과 만화는 건드리지 않는다.

| 스위치 | 뜻 |
|---|---|
| `/S` | 창 없이 설치·제거 |
| `/WAITPID=<pid>` | 그 프로세스가 끝나기를 기다린다(최대 60초) |
| `/RELAUNCH` | 끝나면 뷰엉이를 켠다 |
| `/P` | 작은 진행 창만 |
| `/D=<폴더>` | 설치 위치(맨 끝에) |

자동 업데이트(`owlview_app/updater.py`)는 `/S /WAITPID=<앱 pid> /RELAUNCH`로 부른다.

화면 확인용 빌드(아무것도 설치하지 않음): `--out <경로> /DSCREENSHOT_PAGE=welcome|progress|finish|unconfirm|unprogress|undone
/DFORCE_LANG=1042|1033|1041|2052 /DFORCE_KIND=0|1|2|3 /DSCREENSHOT_OPTS`.
