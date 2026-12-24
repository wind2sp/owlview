# Privacy

Owlview has no account and no server. It does not send your pictures, file names or usage data anywhere.

- **Settings** are stored in `%APPDATA%\Owlview`: display options, window size, language, the folder you last copied
  pictures to, the date of the last update check and the version you chose to skip.
  For comics, Owlview also stores the page where you stopped, for up to 300 files. Each file is stored as a code made
  from its path (a hash), not as a name. Owlview does not store the names or paths of
  the files you open.
- **File associations** are registered for the current user (HKCU) at install and removed at uninstall.
  The portable version registers them when you choose "Set as default app"; `Owlview.exe --unregister-shell` removes them.
- **Location in photos:** the info panel shows the coordinates stored in a photo. They are read on your computer and not looked up online.
- **Update check:** once a day, Owlview downloads a small version file from GitHub Releases, and downloads a new version only
  when you choose to update. GitHub may log your IP address as with any web request. Turn off
  "Check for updates automatically" in Menu › Settings to connect only when you check yourself.
- **Microsoft Store version:** makes no network connections. Microsoft Store handles updates.

Contact: wind2sp@9rowpar.com

## 한국어

뷰엉이는 계정도 서버도 없어요. 사진, 파일 이름, 사용 기록을 어디에도 보내지 않아요.

- **설정**은 `%APPDATA%\Owlview`에 저장해요. 보기 설정, 창 크기, 언어, 마지막으로 복사한 폴더, 업데이트를 확인한 날짜와
  건너뛴 버전이에요. 만화는 읽던 쪽 번호도 저장해요.
  최근 만화 300개까지이고, 파일은 이름 대신 경로로 만든 해시값으로 구분해요. 연 파일의 이름이나 경로는 저장하지 않아요.
- **파일 연결**은 설치할 때 지금 사용자(HKCU)에만 등록하고 제거할 때 지워요. zip판은 **기본 앱으로 정하기**를 누를 때
  등록하고, `Owlview.exe --unregister-shell`로 지울 수 있어요.
- **사진 속 위치:** 정보 칸은 사진에 저장된 좌표를 보여 줘요. 이 PC에서 읽기만 하고 인터넷으로 찾아보지 않아요.
- **업데이트 확인:** 하루 한 번 GitHub에서 작은 버전 파일을 받아요. 새 버전은 업데이트를 고를 때만 받아요. 다른 웹 접속처럼
  GitHub에 IP 주소가 남을 수 있어요. 메뉴 › 설정의 **업데이트 자동 확인**을 끄면 직접 확인할 때만 연결해요.
- **Microsoft Store판**은 인터넷에 연결하지 않아요. 업데이트는 Microsoft Store가 해요.
