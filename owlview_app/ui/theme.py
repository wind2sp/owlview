"""색과 크기는 여기에만 둔다."""
import ctypes
import sys

CANVAS = "#1C1B19"
STRIP = "#232220"
BAR = "#2A2825"
HOVER = "#36332E"
PRESS = "#4A453B"
SELECT = "#3D382E"          # 켜진 단추, 묶음에서 고른 칸
SELECT_HOVER = "#474135"
LINE = "#46433D"
EDGE = "#38352F"
TEXT = "#D9D4C8"
DIM = "#A09A8C"
OFF = "#6E695E"             # 사용 불가
TRACK = "#5A564D"
ACCENT = "#E8A33D"

BAR_H, STRIP_H, THUMB_H = 48, 76, 56
INFO_W = 280

FONTS = {"ko": "Malgun Gothic", "en": "Segoe UI", "ja": "Yu Gothic UI", "zh": "Microsoft YaHei UI"}

SCROLL_QSS = f"""
QScrollBar:vertical {{ background:transparent; width:10px; margin:0; }}
QScrollBar::handle:vertical {{ background:{LINE}; min-height:32px; margin:2px; border-radius:3px; }}
QScrollBar::handle:vertical:hover {{ background:{TRACK}; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ height:0; background:none; }}
"""

MENU_QSS = f"""
QMenu {{ background:{BAR}; color:{TEXT}; border:1px solid {LINE}; padding:5px 0; menu-scrollable:1; }}
QMenu::item {{ padding:4px 28px 5px 32px; min-width:140px; }}
QMenu::item:selected {{ background:{HOVER}; }}
QMenu::item:disabled {{ color:{OFF}; }}
QMenu::separator {{ height:1px; background:{LINE}; margin:5px 0; }}
QMenu::indicator {{ width:8px; height:8px; left:13px; }}
QMenu::indicator:checked {{ background:{ACCENT}; }}
QMenu::indicator:exclusive {{ border-radius:4px; }}
QToolTip {{ background:{BAR}; color:{TEXT}; border:1px solid {LINE}; padding:4px 6px; }}
"""


def set_font(app, lang: str):
    """화면 언어에 맞는 Windows 글꼴. Windows 언어와 다르게 골라도 한자·가나 모양이 어긋나지 않게 한다."""
    f = app.font()
    f.setFamilies([FONTS[lang], "Segoe UI"])
    app.setFont(f)


def dark_title(w):
    """제목 표시줄을 어둡게(Windows 11은 막대와 같은 색)."""
    if sys.platform != "win32":
        return
    try:
        rgb = int(BAR[1:], 16)
        color = ctypes.c_int((rgb & 0xFF) << 16 | rgb & 0xFF00 | rgb >> 16)
        hwnd, on = ctypes.c_void_p(int(w.winId())), ctypes.c_int(1)
        dwm = ctypes.windll.dwmapi.DwmSetWindowAttribute
        dwm(hwnd, 20, ctypes.byref(on), 4)
        dwm(hwnd, 35, ctypes.byref(color), 4)
    except (OSError, AttributeError):
        pass
