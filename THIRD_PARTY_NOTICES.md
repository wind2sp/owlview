# Third-party notices

## Owlview

Copyright (C) 2026 NINEROW partners Co., Ltd. (나인로우파트너스(주)) and Owlview contributors · wind2sp@9rowpar.com

Owlview is free software under the GNU General Public License, version 3 or later. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
The program, icons and sample pictures in this repository were made for Owlview, except the parts listed below.
The auto-update module, the repair of garbled ZIP names and the packaging scripts are adapted from Zipsa
(github.com/wind2sp/zipsa, GPL-3.0-or-later, same copyright holder). The installer UI goes back to the Tauri 2.1.0 NSIS
template (Apache-2.0 OR MIT, Copyright (c) 2017 - Present Tauri Programme within The Commons Conservancy).

The source code for each release is the Git tag of the same name (for example `v0.1.0`) at https://github.com/wind2sp/owlview.

## Components distributed in the release builds

The Windows builds bundle the components below, unmodified. Full license texts are in the `licenses/` folder of each build and of this repository.

| Component | Version | License | License text | Source |
| --- | --- | --- | --- | --- |
| Qt for Python: PySide6, shiboken6 | 6.12.0 | LGPL-3.0-only | `licenses/LGPL-3.0.txt` + `LICENSE` | https://code.qt.io/cgit/pyside/pyside-setup.git (tag v6.12.0) |
| Qt libraries (Core, Gui, Widgets, Network, Svg) and plugins (platforms, styles, icon engines, image formats) | 6.12.0 | LGPL-3.0-only | `licenses/LGPL-3.0.txt` | https://download.qt.io/official_releases/qt/6.12/6.12.0/ |
| Third-party code inside Qt (FreeType, libjpeg-turbo, libpng, libtiff, libwebp, zlib, PCRE2, HarfBuzz and others) | as shipped in Qt 6.12.0 | FreeType, IJG, libpng, zlib, BSD, MIT and similar | `licenses/Qt-third-party.txt` | Qt source above |
| Pillow, with the libraries in its wheel (libavif, OpenJPEG, libjpeg-turbo, libtiff, libwebp and others) | 12.1.1 | MIT-CMU and the licenses in the file | `licenses/Pillow-LICENSE.txt` | https://github.com/python-pillow/Pillow |
| Python runtime (with zlib, bzip2, liblzma, zstd, OpenSSL, libffi and others) | 3.14 | PSF-2.0 and the licenses in the file | `licenses/Python-PSF-2.0.txt`, `licenses/Python-incorporated-software.txt`, `licenses/zstd-BSD-3-Clause.txt`, `licenses/libffi-MIT.txt`, `licenses/Apache-2.0.txt` | https://www.python.org/downloads/source/ |
| PyInstaller bootloader | 6.19.0 | GPL-2.0-or-later with the bootloader exception | `licenses/PyInstaller-COPYING.txt` | https://github.com/pyinstaller/pyinstaller |
| Microsoft Visual C++ runtime / Universal C Runtime | 14.x / 10.0 | Microsoft redistribution terms | — | https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist |

### LGPL: replacing the libraries

Qt and PySide6/shiboken6 are shipped as separate files in `_internal/` that you may replace with your own modified builds of
the same version. The complete corresponding source code is available at the links above; on request we also send it on a
physical medium for no more than the cost of distribution (wind2sp@9rowpar.com, valid for three years from each release).
