"""Owlview(뷰엉이) 앱 아이콘 - 사진 날개 부엉이. Pillow만 사용, 단독 실행.

128px 이상 large / 64px medium / 48px owl48 / 40px 이하 small(24px 이하는 얼굴만).
저장: app_1024.png app.png app_small.png app.ico icon_preview.png, concepts/a_final.png
"""
import math, os, re, sys
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ICO = (16, 20, 24, 32, 40, 48, 64, 128, 256)


def rgb(c):
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))


def mix(a, b, t):
    a, b = rgb(a), rgb(b)
    return '#%02x%02x%02x' % tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def path(d, n=40):
    """SVG 풍 경로(M L C Q, 절대좌표) -> 점 목록"""
    out, cur = [], None
    for cmd, body in re.findall(r'([MLCQ])([^MLCQZ]*)', d):
        v = [float(x) for x in re.findall(r'-?[\d.]+', body)]
        p = list(zip(v[::2], v[1::2]))
        step = {'M': 1, 'L': 1, 'C': 3, 'Q': 2}[cmd]
        for i in range(0, len(p), step):
            s = p[i:i + step]
            if step == 1:
                out.append(s[0])
            else:
                for k in range(1, n + 1):
                    t, u = k / n, 1 - k / n
                    w = (u**3, 3*u*u*t, 3*u*t*t, t**3) if step == 3 else (u*u, 2*u*t, t*t)
                    q = [cur] + s
                    out.append(tuple(sum(a * b[j] for a, b in zip(w, q)) for j in (0, 1)))
            cur = s[-1]
    return out


def circle(x, y, r, ry=None, n=180):
    ry = ry or r
    return [(x + r * math.cos(i * math.tau / n), y + ry * math.sin(i * math.tau / n)) for i in range(n)]


def rpoly(pts, r):
    """모서리를 둥글린 다각형"""
    out, n = [], len(pts)
    for i, p in enumerate(pts):
        a, b = pts[i - 1], pts[(i + 1) % n]
        rr = r[i] if isinstance(r, (list, tuple)) else r
        ends = []
        for q in (a, b):
            L = math.dist(p, q) or 1
            k = min(rr, L / 2) / L
            ends.append((p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k))
        for k in range(17):
            t, u = k / 16, 1 - k / 16
            out.append(tuple(u*u*ends[0][j] + 2*u*t*p[j] + t*t*ends[1][j] for j in (0, 1)))
    return out


def rect(x0, y0, x1, y1, r=0):
    return rpoly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], r)


def squircle(x0, y0, x1, y1, e=5, n=400):
    cx, cy, a, b = (x0+x1)/2, (y0+y1)/2, (x1-x0)/2, (y1-y0)/2
    f = lambda c: math.copysign(abs(c) ** (2 / e), c)
    return [(cx + a*f(math.cos(i*math.tau/n)), cy + b*f(math.sin(i*math.tau/n))) for i in range(n)]


def move(pts, dx=0, dy=0, rot=0, at=(0, 0), s=1):
    c, k = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    return [((x-at[0])*c*s - (y-at[1])*k*s + at[0] + dx, (x-at[0])*k*s + (y-at[1])*c*s + at[1] + dy) for x, y in pts]


class Art:
    def __init__(self, out, units=None, ss=4):
        self.out, self.u, self.n = out, units or out, out * ss
        self.k = self.n / self.u
        self.img = Image.new('RGBA', (self.n, self.n))

    def mask(self, *shapes):
        m = Image.new('L', (self.n, self.n))
        d = ImageDraw.Draw(m)
        for s in shapes:
            d.polygon([(x * self.k, y * self.k) for x, y in s], fill=255)
        return m

    def shift(self, m, dx, dy):
        o = Image.new('L', m.size)
        o.paste(m, (round(dx * self.k), round(dy * self.k)))
        return o

    def sweep(self, m, dx, dy):
        """두께: 모양을 (dx,dy)만큼 밀어낸 자취"""
        steps = max(1, math.ceil(math.hypot(dx, dy) * self.k / 3))
        have, o = 1, m
        while have < steps + 1:
            a = min(have, steps + 1 - have)
            o = ImageChops.lighter(o, self.shift(o, dx * a / steps, dy * a / steps))
            have += a
        return o

    def soft(self, m, r):
        q = 8 if self.n >= 2048 else 1
        s = m.resize((self.n // q,) * 2, Image.BOX).filter(ImageFilter.GaussianBlur(r * self.k / q))
        return s.resize(m.size, Image.BICUBIC)

    def fill(self, m, paint, op=1.0, clip=None):
        """paint: 색 또는 (색, 색, ..., 각도). 각도 90=위에서 아래"""
        ox = oy = 0
        if isinstance(m, list):
            # 도형이 차지하는 자리만 그려 빠르게
            xs, ys = [x * self.k for x, _ in m], [y * self.k for _, y in m]
            ox, oy = max(0, int(min(xs)) - 2), max(0, int(min(ys)) - 2)
            x1, y1 = min(self.n, int(max(xs)) + 3), min(self.n, int(max(ys)) + 3)
            if x1 <= ox or y1 <= oy:
                return
            m = Image.new('L', (x1 - ox, y1 - oy))
            ImageDraw.Draw(m).polygon([(x - ox, y - oy) for x, y in zip(xs, ys)], fill=255)
            clip = clip.crop((ox, oy, x1, y1)) if clip is not None else None
        if clip is not None:
            m = ImageChops.multiply(m, clip)
        box = m.getbbox()
        if not box:
            return
        m = m.crop(box)
        box = (box[0] + ox, box[1] + oy)
        if isinstance(paint, str):
            src = Image.new('RGB', m.size, paint)
        else:
            *cs, ang = paint
            cs = [rgb(c) for c in cs]
            w, h = m.size
            ux, uy = math.cos(math.radians(ang)), math.sin(math.radians(ang))
            ext = (abs(ux) * w + abs(uy) * h) / 2
            G, px = 96, []
            for j in range(G):
                for i in range(G):
                    t = (((i+.5)/G-.5)*w*ux + ((j+.5)/G-.5)*h*uy) / ext / 2 + .5
                    t = min(max(t, 0), .9999) * (len(cs) - 1)
                    a, b, f = cs[int(t)], cs[int(t) + 1], t % 1
                    px.append(tuple(round(p + (q - p) * f) for p, q in zip(a, b)))
            g = Image.new('RGB', (G, G))
            g.putdata(px)
            src = g.resize(m.size, Image.BICUBIC)
        src = src.convert('RGBA')
        src.putalpha(m if op >= 1 else m.point(lambda v: round(v * op)))
        self.img.alpha_composite(src, box)

    def rim(self, m, dx, dy, color, op=1.0, clip=None):
        """빛 받는 모서리(모양 - 밀어낸 모양)"""
        self.fill(ImageChops.subtract(m, self.shift(m, dx, dy)), color, op, clip)

    def done(self, size=None):
        return self.img.resize((size or self.out,) * 2, Image.LANCZOS if (size or self.out) > 64 else Image.BOX)


# 숯색(밝은 -> 어두운), 종이색, 차분한 호박색
KR, K0, K1, K2, K3, K4 = '#94969a', '#74777b', '#5f6266', '#4b4e52', '#383a3e', '#1b1c1f'
C1, C2, C3, C4 = '#f3ebdb', '#dfd4bd', '#b8a986', '#8f8162'
A0, A1, A2, A3 = '#edb75c', '#dc972f', '#b8731c', '#82500f'

F1, F2, F3 = '#a87a3c', '#8a602a', '#573b18'   # 발: 가라앉은 호박색

HX = 432                       # 얼굴 가운데
PIVOT = (592, 452)             # 어깨. 사진과 덮깃이 모두 여기서 퍼진다
HEAD = ('M 142 52 C 210 118 316 140 432 140 C 548 140 654 118 722 52 C 768 132 786 230 780 326 '
        'C 770 470 624 556 432 556 C 240 556 94 470 84 326 C 78 230 96 132 142 52 Z')
BODY = ('M 128 400 C 74 520 60 690 104 822 C 124 890 166 926 240 932 C 372 944 540 944 660 930 '
        'C 730 920 764 880 772 800 C 784 660 770 520 736 400 Z')
LWING = 'M 60 430 C 150 440 232 500 246 610 C 258 730 226 850 150 936 L 40 936 Z'


def feather(x, y, w, h):
    return path(f'M {x-w} {y-h*.8} L {x+w} {y-h*.8} L {x+w} {y+h*.15} C {x+w} {y+h*.65} {x+w*.42} {y+h*.9} {x} {y+h} '
                f'C {x-w*.42} {y+h*.9} {x-w} {y+h*.65} {x-w} {y+h*.15} Z', 14)


def photo(a, ang, length, kind):
    """어깨에서 뻗은 인화지 한 장 = 긴 날개깃 하나"""
    px, py = PIVOT
    R = lambda p: move(p, rot=-ang, at=PIVOT)
    x0, x1, y1 = px - 150, px + 150, py + length
    m = a.mask(R(rect(x0, py, x1, y1, 18)))
    a.fill(a.sweep(a.shift(m, -18, 4), 0, 16), K4, .42, a.img.getchannel('A'))
    a.fill(a.sweep(m, 5, 18), (C3, C4, 90))
    a.fill(m, (C1, C1, C2, 90))
    a.rim(m, 4, 4, '#fdf8ee')
    ix0, ix1, iy0, iy1 = x0 + 24, x1 - 24, y1 - 318, y1 - 24
    pic = a.mask(R(rect(ix0, iy0, ix1, iy1, 6)))
    sky, moon, far, near = {0: ((A0, A1, '#cf8826'), C1, A3, K3),
                            1: ((K1, K2, K3), A0, K0, K4),
                            2: ((C2, '#d5bd8d', '#c39c58'), C1, A2, A3)}[kind]
    a.fill(pic, (*sky, 90 - ang))
    a.fill(R(circle(ix1 - 74, iy0 + 96, 35)), moon, 1, pic)
    if kind == 1:   # 뒤 사진은 달과 능선 하나로 단순하게
        a.fill(R(path(f'M {ix0-9} {iy1+9} L {ix0-9} {iy1-60} C {ix0+80} {iy1-70} {ix0+130} {iy1-150} {ix1+9} {iy1-128} L {ix1+9} {iy1+9} Z')), K0, 1, pic)
        a.rim(pic, 4, 5, K4, .35)
        return
    ridge = f'L {ix0+80} {iy1-184} L {ix0+146} {iy1-104} L {ix0+186} {iy1-138} L {ix1+9} {iy1-66} L {ix1+9} {iy1+9}'
    a.fill(R(path(f'M {ix0-9} {iy1+9} L {ix0-9} {iy1-86} {ridge} Z')), far, 1, pic)
    a.fill(R(path(f'M {ix0+112} {iy1+9} L {ix0+68} {iy1-100} {ridge} Z')), K4, .22, pic)
    a.fill(R(path(f'M {ix0-9} {iy1+9} L {ix0-9} {iy1-30} L {ix0+112} {iy1-80} L {ix0+192} {iy1-26} L {ix1+9} {iy1-50} L {ix1+9} {iy1+9} Z')), near, 1, pic)
    a.rim(pic, 4, 5, K4, .35)


def large(photos=2):
    a = Art(1024)
    body = a.mask(path(BODY))
    # 발: 몸 밑에 깔려 발가락 끝만 나온다. 몸과 앞 사진이 위를 덮는다
    for fx in (296, 492):
        for d in (-50, 50, 0):
            toe = a.mask(rpoly([(fx+d-25, 930), (fx+d+25, 930), (fx+d+25, 995 + (d == 0) * 5), (fx+d-25, 995 + (d == 0) * 5)], 22))
            a.fill(a.sweep(toe, 0, 9), F3)
            a.fill(toe, F2)
            a.fill(toe, F1, 1, a.shift(toe, -9, -5))
    a.fill(a.sweep(body, 0, 34), ('#46494d', '#33363a', 90))
    a.fill(body, (K1, K2, K3, 80))
    # 가슴깃: 가운데가 밝고 가장자리로 갈수록 몸색에 묻힌다
    for r in range(8, -1, -1):
        y = 520 + r * 56
        for i in range(-5, 6):
            x = 400 + (i + (r % 2) * .5) * 78
            far = min(1, math.hypot((x - 400) / 270, (y - 620) / 350) ** 1.7)
            f = feather(x, y, 39, 58)
            a.fill(move(f, 0, 8), K4, .42, body)
            a.fill(f, mix('#96938b', K2, far), 1, body)
            a.fill([(x - 3, y), (x + 3, y), (x, y + 46)], K3, .55, body)
    # 접은 왼쪽 날개: 덩어리에 무게를 준다
    wing = ImageChops.multiply(a.mask(path(LWING)), body)
    a.fill(a.shift(wing, 14, 6), K4, .42, body)
    a.fill(wing, (K0, K1, K2, 90))
    for i, (dx, dy) in enumerate(((-52, -8), (-100, -30), (-146, -60))):
        w = ImageChops.multiply(a.mask(move(path(LWING), dx, dy)), wing)
        a.fill(a.shift(w, 9, 5), K4, .38, wing)
        a.fill(w, (K0, K1, K2, 90))
        a.rim(w, -5, -2, K0, .9)
    a.rim(wing, -5, -2, K0, 1)
    a.rim(body, 8, 0, KR, .8)
    a.rim(body, 0, -7, K0, .9)
    # 사진 날개
    if photos == 3:
        photo(a, 64, 408, 1); photo(a, 38, 446, 2); photo(a, 11, 484, 0)
    else:
        photo(a, 56, 408, 1); photo(a, 14, 488, 0)
    # 어깨 덮깃: 사진이 날개에서 자라난 것으로 보이게 뿌리를 덮는다
    cap = a.mask(circle(*PIVOT, 142))
    a.fill(cap, K2, 1, a.img.getchannel('A'))
    for r, n, h, w in ((192, 5, 92, 47), (142, 5, 80, 40)):
        for i in range(n):
            t = -8 + 94 * i / (n - 1)
            f = move(feather(PIVOT[0], PIVOT[1] + r - h, w, h), rot=-t, at=PIVOT)
            a.fill(move(f, -3, 13), K4, .45, a.img.getchannel('A'))
            m = a.mask(f)
            a.fill(m, (K1, K2, 90))
            a.rim(m, -4, -4, K0)
            a.fill(move([(PIVOT[0] - 3, PIVOT[1] + r - 50), (PIVOT[0] + 3, PIVOT[1] + r - 50), (PIVOT[0], PIVOT[1] + r - 12)], rot=-t, at=PIVOT), K3, .6)
    # 머리
    head = a.mask(path(HEAD))
    a.fill(a.sweep(a.shift(head, 0, 20), 0, 26), K4, .42, a.img.getchannel('A'))
    a.fill(a.sweep(head, 0, 26), ('#46494d', '#33363a', 90))
    a.fill(head, (K1, K2, 90))
    # 얼굴판
    ey, dx = 344, 132
    disc = a.mask(circle(HX - dx, ey, 158), circle(HX + dx, ey, 158),
                  path(f'M {HX-150} {ey+140} C {HX-70} {ey+146} {HX-34} {ey+168} {HX} {ey+196} C {HX+34} {ey+168} {HX+70} {ey+146} {HX+150} {ey+140} L {HX} {ey-60} Z'))
    a.fill(a.shift(disc, 0, 10), K4, .5, head)
    a.fill(disc, (C1, C2, '#cbbd9e', 90))
    for s in (-1, 1):
        cx = HX + s * dx
        for i in range(52):
            t = i * math.tau / 52
            a.fill([(cx + math.cos(t + o) * r, ey + math.sin(t + o) * r) for r, o in ((108, 0), (149, .02), (149, -.02))], C3, .7, disc)
        a.fill(circle(cx, ey, 98), K4)
        a.fill(circle(cx, ey, 86), (A2, A1, A0, 90))
        for i in range(44):
            t = i * math.tau / 44
            a.fill([(cx + math.cos(t + o) * r, ey + math.sin(t + o) * r) for r, o in ((56, .03), (56, -.03), (80, 0))], A3, .5)
        a.fill(circle(cx, ey, 56), K4)
        a.fill(circle(cx - 20, ey - 14, 16), C1)
    # 이마와 눈꺼풀이 한 덩어리로 눈 위를 덮는다
    brow = ImageChops.multiply(head, a.mask(path(
        f'M 60 0 L 60 322 C 120 286 200 268 {HX-dx} 268 C {HX-70} 270 {HX-26} 306 {HX} 362 '
        f'C {HX+26} 306 {HX+70} 270 {HX+dx} 268 C 664 268 744 286 804 322 L 804 0 Z')))
    a.fill(a.shift(brow, 0, 14), K4, .5, head)
    a.fill(brow, (K0, K1, K2, 90))
    a.rim(brow, 0, -6, K0)
    for i in range(1, 5):   # 이마 깃 결
        for s in (-1, 1):
            X = lambda v: HX + s * v
            q = i * 40
            a.fill(path(f'M {X(0)} {360-q*1.3} C {X(24)} {312-q*1.15} {X(70)} {276-q} {X(150)} {262-q} C {X(200)} {254-q} {X(250)} {236-q} {X(290)} {206-q} '
                        f'C {X(250)} {242-q} {X(200)} {262-q} {X(150)} {270-q} C {X(74)} {284-q} {X(26)} {322-q*1.15} {X(0)} {378-q*1.3} Z'), K3, .55, brow)
    a.rim(head, 0, 8, KR)
    a.rim(head, 5, 0, KR, .7); a.rim(head, -5, 0, KR, .5)
    # 부리
    b = lambda k=1: path(f'M {HX} {ey+18} C {HX+30*k} {ey+38} {HX+44*k} {ey+64} {HX+40*k} {ey+90} C {HX+34*k} {ey+122} {HX+13*k} {ey+142} {HX} {ey+158} '
                         f'C {HX-13*k} {ey+142} {HX-34*k} {ey+122} {HX-40*k} {ey+90} C {HX-44*k} {ey+64} {HX-30*k} {ey+38} {HX} {ey+18} Z')
    beak = a.mask(b())
    a.fill(a.sweep(beak, 0, 14), K4, .35, head)
    a.fill(beak, (K1, K3, 90))
    a.fill(beak, K4, .45, a.mask(rect(HX, 300, 600, 600)))
    a.rim(beak, 5, 5, K0, 1, a.mask(rect(300, 300, HX, 600)))
    return a


def medium(size=64):
    """64px: 깃 무늬를 빼고 얼굴, 몸, 사진 두 장만."""
    a = Art(size, None, 12)
    k = size / 64
    P = lambda d: [(x * k, y * k) for x, y in path(d)]
    # 얼굴·발 좌표도 몸처럼 크기에 맞춰 키운다 (빠뜨리면 64px가 아닐 때 얼굴만 왼쪽 위에 작게 남는다)
    v = dict(ey=22 * k, ex=(18.5 * k, 35.5 * k), hx=27 * k, disc=9.5 * k, ring=7.5 * k, iris=6.5 * k, pupil=4 * k, px=k)
    body = P('M 8 26 C 4 36 3 48 7 55 Q 8.5 59 14 59 L 42 59 Q 47 59 48 52 L 48 26 Z')
    w, y1 = 3 * k, 63 * k
    for fx in (14, 27):
        for i in range(3):
            x = fx * k + i * (w + k)
            a.fill(rect(x, y1 - 6 * k, x + w, y1), F1); a.fill(rect(x, y1 - k, x + w, y1), F2)
            if i < 2:
                a.fill(rect(x + w, y1 - 6 * k, x + w + k, y1), mix(F2, F3, .5))
    a.fill(move(body, 0, 2 * k), K3); a.fill(body, (K1, K2, 90))
    a.fill(P('M 8 28 C 13 30 16 36 15.5 43 C 15 50 12 56 9 59 C 3 57 3 38 8 28 Z'), K0, 1, a.mask(body))
    at = (37 * k, 29 * k)
    for ang, sky, hill in ((50, K2, K0), (14, A1, A3)):
        R = lambda p: move([(x * k, y * k) for x, y in p], rot=-ang, at=at)
        L = 28 if ang == 50 else 30
        card = R(rect(27.5, 31, 46.5, 29 + L, 1.4))
        m = a.mask(card)
        a.fill(a.shift(m, -1.2 * k, .6 * k), K4, .4, a.img.getchannel('A'))
        a.fill(a.sweep(m, 0, 1.5 * k), C3); a.fill(m, C1)
        pic = a.mask(R(rect(29.5, 36, 44.5, 27 + L)))
        a.fill(pic, sky)
        a.fill(R([(27, 60), (27, 21 + L), (34, 13 + L), (39, 20 + L), (42, 17 + L), (48, 23 + L), (48, 60)]), hill, 1, pic)
    head = P('M 9 3 Q 27 13 45 3 C 49 9 50 16 49 22 C 48 31 38 35.5 27 35.5 C 16 35.5 6 31 5 22 C 4 16 5 9 9 3 Z')
    hm = a.mask(head)
    a.fill(a.sweep(hm, 0, 2 * k), K3); a.fill(head, (K1, K2, 90))
    hx, ey = v['hx'], v['ey']
    a.fill([(hx - 8 * k, ey + 4 * k), (hx + 8 * k, ey + 4 * k), (hx, ey + 12 * k)], C2, 1, hm)
    for x in v['ex']:
        a.fill(circle(x, ey, v['disc']), C2, 1, hm)
    for x in v['ex']:
        a.fill(circle(x, ey, v['ring']), K4); a.fill(circle(x, ey, v['iris']), A1); a.fill(circle(x, ey, v['pupil']), K4)
        c = round(x - 1.5 * k)
        a.fill(rect(c - v['px'], round(ey - k), c, round(ey - k) + v['px']), C1)
    lid = ey - v['iris'] * .72
    brow = a.mask([(0, 0), (0, lid), (v['ex'][0], lid)] + path(f'M {v["ex"][0]} {lid} Q {hx-1.5*k} {lid} {hx} {ey+2*k} Q {hx+1.5*k} {lid} {v["ex"][1]} {lid}') + [(size, lid), (size, 0)])
    brow = ImageChops.multiply(brow, hm)
    a.fill(brow, (K0, K1, 90))
    a.rim(hm, 0, k, KR)
    a.fill([(hx, ey + 1.5 * k), (hx + 3 * k, ey + 5.5 * k), (hx, ey + 10 * k), (hx - 3 * k, ey + 5.5 * k)], K3)
    return a


def face_on(a, x0, y0, w, h, cx, cy, R, r, p, cut, hi, beak):
    """48px 이하 공용 얼굴. 눈 자리(cx, cy)·흰 테 R·홍채 r·동공 p는 화소 단위로 크기마다 따로 준다."""
    big = a.out >= 32
    mid, ey, exs = x0 + w / 2, y0 + cy, (x0 + cx, x0 + w - cx)
    head = a.mask([(x0 + x * w, y0 + y * h) for x, y in path(
        'M .035 0 C .16 .10 .33 .15 .5 .15 C .67 .15 .84 .10 .965 0 C 1 .16 1 .34 1 .5 C 1 .84 .76 1 .5 1 C .24 1 0 .84 0 .5 C 0 .34 0 .16 .035 0 Z')])
    a.fill(head, (K0, K1, K2, 90) if big else (mix(K0, K1, .5), K1, 90))
    # 흰 얼굴판: 두 눈 둘레에서 부리 밑까지 이어진 한 면
    inset = ImageChops.multiply(head, ImageChops.multiply(a.shift(head, .8, 0), a.shift(head, -.8, 0)))
    v = [(exs[0], ey + R * .86), (exs[0], ey), (exs[1], ey), (exs[1], ey + R * .86),
         (mid + R * .35, ey + R * .95), (mid, ey + R * 1.35), (mid - R * .35, ey + R * .95)]
    a.fill(a.mask(circle(exs[0], ey, R), circle(exs[1], ey, R), v), C1, 1, inset)
    for x in exs:
        a.fill(circle(x, ey, r), A1)
        a.fill(circle(x, ey, p), K4)
    # 이마 깃: 눈 위를 덮고 두 눈 사이로 내려온다
    lid, g = ey - cut, max(.9, r * .16)
    side = lid + r * .25
    brow = a.mask([(x0 - 1, y0 - 1), (x0 - 1, side)] + path(
        f'M {x0} {side} Q {exs[0]-r*.5} {lid} {exs[0]} {lid} C {exs[0]+r*.6} {lid} {mid-g} {ey-r*.3} {mid-g} {ey+r*.45} '
        f'L {mid+g} {ey+r*.45} C {mid+g} {ey-r*.3} {exs[1]-r*.6} {lid} {exs[1]} {lid} Q {exs[1]+r*.5} {lid} {x0+w} {side}') + [(x0 + w + 1, y0 - 1)])
    a.fill(ImageChops.multiply(brow, head), (K0, K1, 90) if big else (mix(K0, K1, .4), K1, 90))
    if hi:
        for x in exs:
            q, t = round(x - p * .55), round(ey - p * .55)
            a.fill(rect(q - hi + 1, t - hi + 1, q + 1 - PX, t + 1 - PX), C1)
    a.fill(path(f'M {mid} {ey+r*.1} Q {mid+beak*1.5} {ey+beak*1.4} {mid} {ey+r*.1+beak*3.4} Q {mid-beak*1.5} {ey+beak*1.4} {mid} {ey+r*.1} Z'), K3)
    a.rim(head, 0, 1, KR, .8 if big else .45)


PX = 1 / 16     # 16배 판에서 한 점. 사각형 끝이 옆 화소로 번지지 않게 뺀다


def photo_on(a, x0, y0, x1, y1, b):
    """얼굴 앞 오른쪽 아래의 사진. 테두리와 달은 화소에 딱 맞춘다."""
    R = lambda l, t, r, d: rect(l, t, r - PX, d - PX)
    a.fill(R(x0 - 1, y0 - 1, x1, y1), K4, .55, a.img.getchannel('A'))
    a.fill(R(x0, y0, x1, y1), C3)
    a.fill(R(x0, y0, x1, y1 - 1), C1)
    l, t, r, d = x0 + b, y0 + b, x1 - b, y1 - 1 - b
    w, h = r - l, d - t
    pic = a.mask(R(l, t, r, d))
    a.fill(pic, A0)
    a.fill([(l - 1, d), (l - 1, d - 1), (l + w * .38, d - h * .74), (l + w * .64, d - h * .3), (l + w * .8, d - h * .48), (r + 1, d - h * .2), (r + 1, d)], A3, 1, pic)
    a.fill(R(r - 3, t + 1, r - 1, t + 3), C1)


def owl48():
    """48px: 몸과 사진 한 장, 발은 두 덩어리"""
    a = Art(48, None, 16)
    for x in (10, 20):
        a.fill(rect(x, 42, x + 8 - PX, 47 - PX, 1), F2)
        a.fill(rect(x, 42, x + 8 - PX, 46 - PX), F1)
    body = a.mask(path('M 5 22 C 2 30 2 38 4 42 Q 5.5 45 10 45 L 34 45 Q 39 45 40 40 L 40 22 Z'))
    a.fill(body, (K1, K2, 90))
    a.rim(body, 0, -1, K3)
    a.fill(path('M 5 24 C 10 26 13 31 12.5 36 C 12 41 9.5 44 7 45 L 0 45 L 0 24 Z'), K0, 1, body)
    R = lambda q: move(q, rot=-10, at=(36, 26))
    m = a.mask(R(rect(27, 24, 45, 44.5, 1)))
    a.fill(a.shift(m, -1.2, 0), K4, .45, a.img.getchannel('A'))
    a.fill(a.sweep(m, 0, 1.2), C3)
    a.fill(m, C1)
    pic = a.mask(R(rect(29, 27.5, 43, 42.5)))
    a.fill(pic, A0)
    a.fill(R([(28, 44), (28, 39.5), (33.5, 33), (37, 38), (39, 35.5), (44, 40), (44, 44)]), A3, 1, pic)
    a.fill(R(circle(40, 31.5, 1.5)), C1, 1, pic)
    face_on(a, 3, 1, 38, 29, cx=10.5, cy=14.5, R=8.6, r=6.7, p=4.1, cut=5.2, hi=2, beak=1.9)
    return a


def small(s):
    """40px 이하. 24px부터는 사진이 얼굴을 갉아먹어 얼굴만 남긴다."""
    a = Art(s, None, 16)
    if s == 40:
        face_on(a, 0, 0, 38, 36, cx=10.8, cy=16.5, R=9.4, r=7.3, p=4.5, cut=5.8, hi=2, beak=2)
        photo_on(a, 23, 25, 40, 40, 2)
    elif s == 32:
        face_on(a, 0, 0, 31, 29, cx=8.8, cy=13, R=7.6, r=5.9, p=3.6, cut=4.7, hi=1, beak=1.6)
        photo_on(a, 19, 20, 32, 32, 1)
    elif s == 24:
        face_on(a, 0, 0, 24, 24, cx=6.8, cy=12, R=6.2, r=4.8, p=2.9, cut=4, hi=1, beak=1.3)
    elif s == 20:
        face_on(a, 0, 0, 20, 20, cx=5.5, cy=10.5, R=5.3, r=4.2, p=2.5, cut=3.5, hi=1, beak=1.1)
    else:
        face_on(a, 0, 0, 16, 16, cx=4.4, cy=8.5, R=4.4, r=3.4, p=1.9, cut=2.9, hi=0, beak=.9)
    return a.done()


FONT = lambda s, b=False: ImageFont.truetype('C:/Windows/Fonts/' + ('malgunbd.ttf' if b else 'malgun.ttf'), s)
LIGHT, DARK = '#f3f1ec', '#202123'


def preview(pics):
    im = Image.new('RGB', (1560, 1000), LIGHT)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 500, 1560, 1000), fill=DARK)
    for y0, ink in ((0, '#6d6960'), (500, '#a8a49a')):
        x = 30
        for s in ICO[::-1]:
            im.paste(pics[s], (x, y0 + 30 + 256 - s), pics[s])
            d.text((x, y0 + 294), str(s), font=FONT(15), fill=ink)
            x += s + 26
        x = 30
        for s in (16, 24, 32):
            g = pics[s].resize((s * 4,) * 2, 0)
            im.paste(g, (x, y0 + 340), g)
            d.text((x, y0 + 472), f'{s}px 4배', font=FONT(15), fill=ink)
            x += s * 4 + 40
        g = pics[1024].resize((440, 440), Image.LANCZOS)
        im.paste(g, (1090, y0 + 30), g)
    im.save(os.path.join(HERE, 'icon_preview.png'))


def final_sheet(pics):
    im = Image.new('RGB', (1500, 1120), LIGHT)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 560, 1500, 1120), fill=DARK)
    for y0, ink in ((0, '#6d6960'), (560, '#a8a49a')):
        g = pics[1024].resize((480, 480), Image.LANCZOS)
        im.paste(g, (30, y0 + 30), g)
        d.text((30, y0 + 522), '1024px 축소', font=FONT(15), fill=ink)
        x = 550
        for s in (256, 64, 48, 32, 24, 20, 16):
            im.paste(pics[s], (x, y0 + 286 - s), pics[s])
            d.text((x, y0 + 292), str(s), font=FONT(15), fill=ink)
            x += s + 40
        x = 550
        for s in (24, 20, 16):
            g = pics[s].resize((s * 8,) * 2, 0)
            im.paste(g, (x, y0 + 516 - s * 8), g)
            d.text((x, y0 + 522), f'{s}px 8배', font=FONT(15), fill=ink)
            x += s * 8 + 50
    im.save(os.path.join(HERE, 'concepts', 'a_final.png'))


def main():
    big = large()
    pics = {s: big.done(s) for s in (1024, 256, 128)}
    pics.update({64: medium().done(), 48: owl48().done()})
    pics.update({s: small(s) for s in (40, 32, 24, 20, 16)})
    at = lambda n: os.path.join(HERE, n)
    pics[1024].save(at('app_1024.png')); pics[256].save(at('app.png')); pics[32].save(at('app_small.png'))
    pics[256].save(at('app.ico'), sizes=[(s, s) for s in ICO], append_images=[pics[s] for s in ICO if s != 256])
    ico = Image.open(at('app.ico'))
    assert ico.info['sizes'] == {(s, s) for s in ICO}, ico.info['sizes']
    for s in ICO:
        got = ico.ico.getimage((s, s)).convert('RGBA')
        assert got.tobytes() == pics[s].tobytes(), f'{s}px 그림이 다름'
    print('app.ico 확인:', sorted(s for s, _ in ico.info['sizes']))
    preview(pics); final_sheet(pics)


if __name__ == '__main__':
    main()
