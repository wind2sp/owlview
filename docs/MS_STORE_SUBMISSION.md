# 뷰엉이(Owlview) Microsoft Store 제출 안내

Hushpad·집사(Zipsa)와 같은 개인 개발자 계정(게시자 표시 이름 `Ninerow Partners`)으로 올립니다.
칸 배치와 겪은 문제는 집사 저장소의 `docs/MS_STORE_SUBMISSION.md`와 같고, 여기에는 뷰엉이에 넣을 값을 적습니다.

| 항목 | 상태 |
|---|---|
| 패키지, 문구 4개 언어, 스크린샷, 그림 | 준비됨 |
| 이름 예약 (`Owlview`, `뷰엉이 Owlview`) | 2026-12-24 완료. Store ID `9N7FGLB6QPT3`, 패키지 이름 `NinerowPartners.Owlview` |
| 제출 1 (0.1.1) | 2026-12-24 인증 제출, 2026-12-25 공개 확인 (제출 ID 1152921505702821053). https://apps.microsoft.com/detail/9N7FGLB6QPT3 |
| 제출 2 (0.1.2) | 2026-12-25 인증 제출, 심사 중 (제출 ID 1152921505702832586). 로고 얼굴이 잘못 그려진 것만 고침. GitHub에는 내지 않음 |

## 1. 이름 예약

https://partner.microsoft.com/dashboard › 앱 및 게임 › 신제품 › MSIX 또는 PWA 앱에서 `Owlview`를 예약하고,
제품 관리 › 앱 이름 관리에서 `뷰엉이 Owlview`도 예약합니다. 두 이름이 모두 있어야 패키지가 통과합니다.
이미 다른 사람이 쓰는 이름이면 `store_identity.json`의 `DisplayName`을 예약한 이름으로 바꿉니다.

## 2. 패키지 만들기

제품 관리 › 제품 ID의 `Package/Identity/Name`을 `packaging/msix/store_identity.json`의 `Name`에 넣습니다.
`Publisher`와 `PublisherDisplayName`은 집사와 같은 값을 넣어 두었으니 같은지만 확인합니다.

```powershell
python build.py
```

```powershell
python packaging\msix\make_msix.py
```

## 3. 제출 칸

| 칸 | 값 |
|---|---|
| 시장, 가격, 가시성 | 전체, 무료, 공개 |
| 카테고리 | 사진 및 비디오 (Photo & video) |
| 개인정보 처리방침 URL (필수) | https://gdra.mycafe24.com/owlview/privacy.html |
| 개인정보에 접근·수집·전송하나요? | 예. 사진 속 위치 좌표를 화면에 보여 주기 때문. 전송은 하지 않음 |
| 웹 사이트 | https://gdra.mycafe24.com/owlview/ |
| 지원 연락처 | https://github.com/wind2sp/owlview/issues |
| 제품 선언 | '다른 드라이브에 설치', 'OneDrive 백업'만 기본값 켬. 나머지 끔 (녹화·방송은 기본으로 켜져 있으니 끔) |
| 시스템 요구 사항, 전화번호, 주소 | 비워 둠 |
| 연령 등급 | 다른 모든 앱 유형, 이어지는 질문 모두 아니요 |
| 패키지 | `dist\Owlview-<버전>.msix`, Windows 10/11 Desktop만 |
| Store 목록 (언어마다) | `packaging/msix/store_listing/listing_{ko,en,ja,zh}.md`를 칸 이름대로 |
| 스크린샷 | `store_listing/screenshots/<언어>/` 4장, 번호 순서 |
| 2:3 포스터, 1:1 박스, 16:9 수퍼히어로 | `store_listing/art/` 3장 (네 언어 공통) |
| 게시 시점 | 인증을 통과하는 즉시 |

이번 버전의 새로운 기능은 첫 제출에서 비워 둡니다. 업데이트 때는 `docs/release-notes/<버전>.json`의 내용을 언어마다 씁니다(한국어는 합니다체).
패키지를 올리기 전에 `Assets/` 로고를 모든 크기로 펼쳐 눈으로 확인합니다. Store 페이지의 제품 로고도 이 파일을 씁니다.

runFullTrust 사유:

```
Owlview is a Win32 desktop image viewer (Python/Qt) packaged with MSIX. It needs runFullTrust to run as a regular desktop process: it opens the picture or ZIP/CBZ file the user chooses, lists the other pictures in the same folder for previous/next, and copies the current picture to a folder the user picks or moves it to the Recycle Bin. The Store version makes no network connections.
```

인증 참고 사항 (Supplemental info › Additional Testing Information):

```
No account or sign-in. Open the app and drop a picture, a folder of pictures, or a .zip/.cbz file that contains pictures on the window. Arrow keys or the mouse wheel move between pictures. The app does not change default apps; Menu > Settings > "Set as default app" opens Windows Settings > Default apps. The Store version makes no network connections; the GitHub update check of the website build is disabled.
```

## 4. 다음 버전

`owlview_app/__init__.py`의 버전을 올려 다시 만들고, Partner Center에서 새 제출을 만들어 패키지를 바꿉니다. Store는 더 높은 버전만 받습니다.
