"""그림 정보 — 사진에 들어 있는 촬영 정보(EXIF)를 읽어 보기 쉬운 값으로 바꾼다."""
from __future__ import annotations

import io
import re

_DATE = re.compile(r"(\d{4}):(\d\d):(\d\d) (\d\d):(\d\d)")


def _num(v) -> float:
    try:
        return float(v)
    except (TypeError, ValueError, ZeroDivisionError):
        return 0.0


def _text(v) -> str:
    if isinstance(v, bytes):
        v = v.decode("utf-8", "replace")
    return str(v or "").split("\0")[0].strip()


def shutter(seconds: float) -> str:
    if seconds <= 0:
        return ""
    return f"1/{round(1 / seconds)}" if seconds < 0.3 else f"{seconds:g}"


def _degrees(v, ref) -> float | None:
    try:
        d, m, s = (float(x) for x in v)
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    out = d + m / 60 + s / 3600
    if not out == out:
        return None
    return -out if _text(ref) in ("S", "W") else out


def read_exif(data: bytes) -> dict[str, str]:
    """있는 것만 담는다: taken camera lens exposure focal gps. 읽지 못하면 빈 사전."""
    try:
        from PIL import Image
        with Image.open(io.BytesIO(data)) as im:
            exif = im.getexif()
            sub, gps = exif.get_ifd(0x8769), exif.get_ifd(0x8825)
    except Exception:
        return {}
    out = {}
    m = _DATE.match(_text(sub.get(0x9003) or exif.get(0x0132)))
    if m and m[1] != "0000":
        out["taken"] = f"{m[1]}-{m[2]}-{m[3]} {m[4]}:{m[5]}"
    maker, model = _text(exif.get(0x010F)), _text(exif.get(0x0110))
    if model or maker:      # "Canon Canon EOS R5"처럼 겹치면 한 번만
        same = maker and model.lower().startswith(maker.split()[0].lower())
        out["camera"] = model if same else f"{maker} {model}".strip()
    if _text(sub.get(0xA434)):
        out["lens"] = _text(sub.get(0xA434))
    iso = sub.get(0x8827)
    iso = iso[0] if isinstance(iso, tuple) and iso else iso
    t, f = shutter(_num(sub.get(0x829A))), _num(sub.get(0x829D))
    parts = [f"{t}s" if t else "", f"f/{f:g}" if f else "", f"ISO {iso}" if _num(iso) else ""]
    if any(parts):
        out["exposure"] = "  ".join(p for p in parts if p)
    mm = _num(sub.get(0x920A))
    if mm:
        eq = _num(sub.get(0xA405))
        out["focal"] = f"{mm:g}mm" + (f" (35mm: {eq:g}mm)" if eq and abs(eq - mm) > 1 else "")
    lat, lon = _degrees(gps.get(2), gps.get(1)), _degrees(gps.get(4), gps.get(3))
    if lat is not None and lon is not None and (lat or lon):
        out["gps"] = f"{lat:.5f}, {lon:.5f}"
    return out
