<p align="center"><img src="assets/app.png" width="112" alt="Owlview icon"></p>

# Owlview (뷰엉이)

A free, open-source image viewer for Windows that opens both photos and ZIP/CBZ comics. No ads, and free to use at work.

[Microsoft Store](https://apps.microsoft.com/detail/9N7FGLB6QPT3) · [Download from GitHub](https://github.com/wind2sp/owlview/releases/latest) · [한국어](#한국어)

![A photo in Owlview with the thumbnail strip and bottom bar](docs/screens/photo-en.png)

## What it does

- **Loads ahead.** Pictures are read at window size first, and the pages before and after are loaded while you look at the current one.
- **Photos.** Fit to window, actual size, fit width, zoom, rotate, slideshow. Plays animated GIF and WebP files. The info panel shows the camera, lens, exposure, date and location coordinates.
- **Comics.** Opens ZIP and CBZ files without extracting them. Two pages, right to left, or one long webtoon strip.
  A comic opens at the page where you stopped, and `]` opens the next comic in the folder.
  Garbled Korean file names inside ZIP files are repaired.
- **A bar you can hide.** Press `B` to turn off the bottom bar and `T` to turn off the thumbnails. With the bar off, move the mouse to
  the bottom edge to bring it up for a moment.
- **Sorting pictures.** Copy the current picture to a folder with `C`, or move it to the Recycle Bin with `Delete`.
- **Languages:** 한국어, English, 日本語, 简体中文.

![Two comic pages, read right to left](docs/screens/comic-en.png)

**Formats:** JPG, PNG, GIF, WebP, BMP, TIFF, SVG, ICO, TGA, AVIF, PSD (flattened image), JPEG 2000, DDS, and ZIP/CBZ archives.
**Not supported yet:** HEIC, RAW, RAR and 7z.

## Keys

| Key | Action | Key | Action |
| --- | --- | --- | --- |
| `←` `→`, wheel | previous, next | `4` `5` `6` | one page, two pages, webtoon |
| `Ctrl`+wheel, `+` `-` | zoom | `J` | right to left |
| `1` `2` `3` | fit, actual size, fit width | `B` `T` `I` | bottom bar, thumbnails, info |
| `R` | rotate | `F11`, `F`, double-click | full screen |
| `S` | slideshow | `C`, `Ctrl+C` | copy to folder, copy image |
| `[` `]` | previous, next comic | `Ctrl+E` | show in File Explorer |

## Install

Get Owlview from the [Microsoft Store](https://apps.microsoft.com/detail/9N7FGLB6QPT3), which also keeps it up to date, or
download `Owlview-win64-setup.exe` from [Releases](https://github.com/wind2sp/owlview/releases/latest) and run it. No administrator
rights are needed. There is also a portable `Owlview-win64.zip`. Windows 10 and 11, 64-bit.

The files on GitHub are not code-signed yet, so Windows SmartScreen may show a warning the first time.

The GitHub version checks for a new version once a day and asks before it installs anything. You can turn this off in Menu › Settings.
Neither version sends pictures, file names or usage data. See [PRIVACY.md](PRIVACY.md).

## Build from source

```
python -m pip install -r requirements.txt
python owlview_main.py                          # run
python build.py                                 # dist/Owlview and the zip, checked with --selftest
python packaging/installer/make_installer.py    # installer (needs NSIS 3)
```

Python 3.14. See [CONTRIBUTING.md](CONTRIBUTING.md) for tests and translations, and [SECURITY.md](SECURITY.md) for security problems.

## License

GPL-3.0-or-later. © 2026 NINEROW partners Co., Ltd. and Owlview contributors. Contact: wind2sp@9rowpar.com
Third-party components are listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
Code signing is described in [CODE_SIGNING_POLICY.md](CODE_SIGNING_POLICY.md).

---

## 한국어

**뷰엉이**는 사진과 ZIP·CBZ 만화를 보는 무료 오픈소스 Windows 이미지 뷰어예요. 광고가 없고 회사에서도 무료로 쓸 수 있어요.

![뷰엉이로 사진을 보는 화면](docs/screens/photo-ko.png)

- **미리 읽기:** 그림을 창 크기에 맞춰 줄여 읽고, 보는 동안 앞뒤 그림을 미리 읽어 둬요.
- **사진:** 창 맞춤, 원본 크기, 폭 맞춤, 확대, 회전, 슬라이드쇼. 움직이는 GIF·WebP도 재생해요. 정보 칸에서 카메라, 렌즈, 노출, 찍은 날짜, 위치 좌표를 볼 수 있어요.
- **만화:** ZIP·CBZ를 풀지 않고 열어요. 두 쪽 보기, 오른쪽부터 읽기, 세로로 이어 보는 웹툰 보기가 있어요.
  다시 열면 읽던 쪽부터 보여 주고, `]`를 누르면 같은 폴더의 다음 만화를 열어요. ZIP 안의 깨진 한글 이름도 바로잡아요.
- **아래 막대와 썸네일:** `B`로 아래 막대를, `T`로 썸네일을 켜고 꺼요. 막대를 꺼 두면 마우스를 창 아래 끝에 댈 때만 잠깐 나와요.
- **사진 정리:** `C`로 폴더에 복사하고 `Delete`로 휴지통으로 옮겨요.

HEIC, RAW, RAR, 7z는 아직 지원하지 않아요.

GitHub에서 받은 뷰엉이는 하루 한 번 새 버전을 확인하고, 설치하기 전에 물어봐요. 메뉴 › 설정에서 끌 수 있어요.
Microsoft Store에서 받은 뷰엉이는 Store가 업데이트해요.

[Microsoft Store에서 받기](https://apps.microsoft.com/detail/9N7FGLB6QPT3) · [GitHub에서 받기](https://github.com/wind2sp/owlview/releases/latest) · 문의 wind2sp@9rowpar.com
