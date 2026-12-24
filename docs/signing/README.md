# 코드 서명 (SignPath Foundation)

공개 뒤 https://signpath.org/apply 에서 신청합니다(GitHub 로그인과 MFA 필요, 프로그램마다 따로).
승인되면 SignPath 프로젝트에 이 폴더의 두 설정(`app-exe.xml`, `installer.xml`)을 artifact configuration으로 올리고,
GitHub 저장소 설정에 아래 값을 넣습니다. 값이 없으면 `build.yml`은 서명 단계만 건너뜁니다.

- Variables: `SIGNPATH_ORGANIZATION_ID`, `SIGNPATH_PROJECT_SLUG`, `SIGNPATH_POLICY_SLUG`
- Secret: `SIGNPATH_API_TOKEN`
