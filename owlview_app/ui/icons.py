"""막대 아이콘 — 20×20 선 그림. 디자인 시안 A의 모양 그대로."""
from __future__ import annotations

from functools import lru_cache

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

SHAPES = {
    "prev": '<path d="M12.5 4.5L7 10l5.500 5.500"/>',
    "next": '<path d="M7.5 4.5L13 10l-5.500 5.500"/>',
    "minus": '<path d="M4.5 9.5h10"/>',
    "plus": '<path d="M4.5 9.5h10M9.5 4.5v10"/>',
    "rotate": '<path d="M15.800 8A6.300 6.300 0 1 0 16.300 11.500"/><path d="M16.300 3.800V8.200H11.900"/>',
    "rtl": '<path d="M16.5 9.5H4M8.5 5L4 9.5l4.5 4.5"/>',
    "info": '<circle cx="9.5" cy="9.5" r="7"/><path d="M9.5 9v4.5M9.5 6v.2"/>',
    "thumbs": '<rect x="2.5" y="3.5" width="14" height="8"/><path d="M3 14.5h2M8.5 14.5h2M14 14.5h2M3 15.5h2M8.5 15.5h2M14 15.5h2"/>',
    "slideshow": '<rect x="2.5" y="4.5" width="15" height="11"/><path d="M8.5 7.5v5l4-2.5z"/>',
    "copy_to": '<path d="M2.5 15.5v-11h5l1.5 2h8.5v9z"/><path d="M10.5 9v4M8.5 11.2l2 2 2-2"/>',
    "trash": '<path d="M3.5 5.5h13M7.5 5.5v-2h5v2M5 5.5l.7 11h8.6l.7-11M8.5 8.5v5M11.5 8.5v5"/>',
    "full": '<path d="M11.5 8.5l5-5M12.5 3.5h4v4M8.5 11.5l-5 5M3.5 12.5v4h4"/>',
    "menu": '<path d="M4 4.5h12M4 9.5h12M4 14.5h12"/>',
    "pause": '<rect x="2.5" y="4.5" width="15" height="11"/><path d="M8.5 8v4M11.5 8v4"/>',
    "exit_full": '<path d="M16.5 3.5l-5 5M11.5 4.5v4h4M3.5 16.5l5-5M8.5 15.5v-4h-4"/>',
    "broken": '<path d="M9 3.5H2.5v13H8M12.5 3.5h5v13h-6"/><path d="M11 3.5L8.5 8l3.5 3-3 5.5"/>',
}


@lru_cache(maxsize=256)
def icon(name: str, color: str, dpr: float = 1.0) -> QPixmap:
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20" fill="none" stroke="{color}" '
           f'stroke-width="1.4" stroke-linecap="square">{SHAPES[name]}</svg>')
    n = round(20 * dpr)
    pm = QPixmap(n, n)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    QSvgRenderer(QByteArray(svg.encode())).render(p, QRectF(0, 0, n, n))
    p.end()
    pm.setDevicePixelRatio(dpr)
    return pm
