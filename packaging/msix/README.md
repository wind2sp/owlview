# Microsoft Store용 MSIX

zip·설치판과 같은 `dist\Owlview\`를 MSIX 하나로 묶습니다. 서명하지 않습니다(Store에 올리면 Microsoft가 서명).

```powershell
python build.py
python packaging\msix\make_msix.py    # dist\Owlview-<버전>.msix
```

- 필요: Windows 10/11 SDK의 `makeappx.exe`, `makepri.exe`.
- `store_identity.json`의 `Name`은 Partner Center에서 이름을 예약한 뒤 나오는 값으로 바꿉니다. 지금은 자리만 채운 값이라 그대로 올리면 거절됩니다.
- 권한은 `runFullTrust` 하나. 파일 연결은 `owlview_app/shell.py`의 `TYPES`에서 채웁니다.
- Store판은 스스로 알아내(`owlview_app/store.py`) 업데이트 확인과 레지스트리 등록을 하지 않습니다.
- 등록 문구와 그림은 `store_listing\`, 제출 순서는 `docs/MS_STORE_SUBMISSION.md`.

이 PC에서 설치해 보기(개발자 모드 필요): `Add-AppxPackage -Register build\msix\layout\AppxManifest.xml`,
되돌리기: `Get-AppxPackage *Owlview* | Remove-AppxPackage`.
