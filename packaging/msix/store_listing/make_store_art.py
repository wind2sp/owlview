"""Microsoft Store 표시용 이미지 3장 (네 언어 공통).   python packaging/msix/store_listing/make_store_art.py

Store가 아래쪽 1/3에 글자를 겹치므로 아이콘과 이름은 위쪽 2/3에 둔다. 수퍼히어로 아트에는 글자를 넣지 않는다.
바탕은 앱과 같은 숯색, 양옆에는 예시 사진(tools/samples)을 어둡게 놓는다."""
from __future__ import annotations

import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CANVAS, FRAME, TEXT = (28, 27, 25), (70, 67, 61), (242, 240, 234)
FONT = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "seguisb.ttf")


def art(w: int, h: int, icon: int, cy: float, name: int) -> Image.Image:
    y, ph, pw = h * cy, icon * .74, icon * 1.1
    img = Image.new("RGB", (w, h), CANVAS)
    d = ImageDraw.Draw(img)
    for i, sample in ((-2, "p05"), (-1, "p01"), (1, "p03"), (2, "p02")):      # 가운데 뷰엉이 양옆으로 넘어가는 사진
        x = round(w / 2 + i * pw * 1.09 - pw / 2)
        with Image.open(ROOT / "tools/samples" / f"{sample}.jpg") as im:
            pic = ImageOps.fit(im.convert("RGB"), (round(pw), round(ph)), Image.LANCZOS)
        img.paste(Image.blend(pic, Image.new("RGB", pic.size, CANVAS), .35), (x, round(y - ph / 2)))
        d.rectangle([x, y - ph / 2, x + pw, y + ph / 2], outline=FRAME, width=max(2, icon // 200))
    ic = Image.open(ROOT / "assets/app_1024.png").convert("RGBA").resize((icon, icon), Image.LANCZOS)
    img.paste(ic, (w // 2 - icon // 2, int(h * cy) - icon // 2), ic)
    if name:
        f = ImageFont.truetype(FONT, name)
        d = ImageDraw.Draw(img)
        d.text((w / 2 - d.textlength("Owlview", font=f) / 2, h * cy + icon * .56), "Owlview", font=f, fill=TEXT)
    return img


def main():
    (HERE / "art").mkdir(exist_ok=True)
    for name, args in (("poster_2x3_1440x2160", (1440, 2160, 800, .3, 170)), ("box_1x1_2160x2160", (2160, 2160, 940, .31, 200)),
                       ("superhero_16x9_3840x2160", (3840, 2160, 1100, .42, 0))):
        art(*args).save(HERE / "art" / f"{name}.png", optimize=True)


if __name__ == "__main__":
    main()
