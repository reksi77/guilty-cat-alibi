# SPDX-License-Identifier: MIT
"""Caught Red-Handed: The Guilty Cat.

A tuxedo cat whistles at the ceiling beside a knocked-over coffee mug,
while a trail of coffee pawprints leads straight to its stained paw.
Pure standard library; renders a deterministic 1024x1024 PNG.
"""
import math
import os
import struct
import zlib

S = 2                 # supersampling factor
W = H = 1024
SW, SH = W * S, H * S
buf = bytearray(SW * SH * 3)

# palette: warm cream / terracotta kitchen (deliberately not teal)
CREAM_TOP = (253, 238, 205)
CREAM_BOT = (247, 214, 160)
TERRA = (205, 108, 66)
TERRA_D = (172, 82, 48)
WOOD = (176, 116, 66)
WOOD_D = (146, 90, 48)
INK = (43, 32, 28)
BLACK = (38, 36, 44)
BLACK_HI = (66, 62, 78)
WHITE = (255, 252, 244)
PINK = (244, 141, 153)
PINK_D = (214, 96, 112)
MUSTARD = (242, 178, 42)
MUSTARD_D = (206, 140, 24)
COFFEE = (92, 52, 26)
COFFEE_D = (64, 34, 16)
COFFEE_L = (140, 88, 44)
GREEN = (96, 150, 84)
SKY = (178, 220, 232)
SWEAT = (110, 190, 235)


def px(x, y, c, a=255):
    if 0 <= x < SW and 0 <= y < SH:
        i = (y * SW + x) * 3
        if a >= 255:
            buf[i], buf[i + 1], buf[i + 2] = c
        else:
            buf[i] = (c[0] * a + buf[i] * (255 - a)) // 255
            buf[i + 1] = (c[1] * a + buf[i + 1] * (255 - a)) // 255
            buf[i + 2] = (c[2] * a + buf[i + 2] * (255 - a)) // 255


def ellipse(cx, cy, rx, ry, c, a=255, rot=0.0):
    cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
    r = max(rx, ry)
    cosr, sinr = math.cos(rot), math.sin(rot)
    for y in range(int(cy - r), int(cy + r) + 1):
        for x in range(int(cx - r), int(cx + r) + 1):
            dx, dy = x - cx, y - cy
            u = (dx * cosr + dy * sinr) / rx
            v = (-dx * sinr + dy * cosr) / ry
            if u * u + v * v <= 1.0:
                px(x, y, c, a)


def ring(cx, cy, rx, ry, width, c, a=255, rot=0.0, a0=0.0, a1=6.2832):
    cx, cy, rx, ry, width = cx * S, cy * S, rx * S, ry * S, width * S
    r = max(rx, ry) + width
    cosr, sinr = math.cos(rot), math.sin(rot)
    for y in range(int(cy - r), int(cy + r) + 1):
        for x in range(int(cx - r), int(cx + r) + 1):
            dx, dy = x - cx, y - cy
            u = (dx * cosr + dy * sinr) / rx
            v = (-dx * sinr + dy * cosr) / ry
            d = u * u + v * v
            if d <= 1.0:
                # distance-ish to rim
                if d >= ((rx - width) / rx) ** 2 * 0.92:
                    ang = math.atan2(v, u)
                    if ang < 0:
                        ang += 6.2832
                    lo, hi = a0, a1
                    ok = lo <= ang <= hi if lo <= hi else (ang >= lo or ang <= hi)
                    if ok:
                        px(x, y, c, a)


def poly(points, c, a=255):
    pts = [(x * S, y * S) for x, y in points]
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        for x in range(int(min(xs)), int(max(xs)) + 1):
            inside = False
            j = len(pts) - 1
            for i in range(len(pts)):
                xi, yi = pts[i]; xj, yj = pts[j]
                if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
                    inside = not inside
                j = i
            if inside:
                px(x, y, c, a)


def line(x1, y1, x2, y2, width, c, a=255):
    x1, y1, x2, y2, width = x1 * S, y1 * S, x2 * S, y2 * S, width * S
    r = width / 2
    dx, dy = x2 - x1, y2 - y1
    length2 = dx * dx + dy * dy or 1
    for y in range(int(min(y1, y2) - r), int(max(y1, y2) + r) + 1):
        for x in range(int(min(x1, x2) - r), int(max(x1, x2) + r) + 1):
            t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / length2))
            ex, ey = x1 + t * dx - x, y1 + t * dy - y
            if ex * ex + ey * ey <= r * r:
                px(x, y, c, a)


def rrect(x, y, w, h, rad, c, a=255):
    x, y, w, h, rad = x * S, y * S, w * S, h * S, rad * S
    for yy in range(int(y), int(y + h) + 1):
        for xx in range(int(x), int(x + w) + 1):
            qx = max(x + rad - xx, 0, xx - (x + w - rad))
            qy = max(y + rad - yy, 0, yy - (y + h - rad))
            if qx * qx + qy * qy <= rad * rad:
                px(xx, yy, c, a)


def curve(points, width, c, a=255):
    for i in range(len(points) - 1):
        line(points[i][0], points[i][1], points[i + 1][0], points[i + 1][1], width, c, a)


def bez(p0, p1, p2, n=24):
    out = []
    for i in range(n + 1):
        t = i / n
        out.append(((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
                    (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]))
    return out


# ---- 5x7 bitmap font (only glyphs the caption needs, plus a few spares) ----
FONT = {
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "J": ["00111", "00010", "00010", "00010", "00010", "10010", "01100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "G": ["01110", "10001", "10000", "10111", "10001", "10001", "01111"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    ".": ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
    " ": ["00000"] * 7,
}


def text(txt, cx, cy, scale, c):
    w = len(txt) * 6 * scale - scale
    x0 = cx - w / 2
    y0 = cy - 7 * scale / 2
    for k, ch in enumerate(txt):
        glyph = FONT[ch]
        for row in range(7):
            for col in range(5):
                if glyph[row][col] == "1":
                    rrect(x0 + (k * 6 + col) * scale, y0 + row * scale,
                          scale + 0.7, scale + 0.7, scale * 0.12, c)


def pawprint(cx, cy, size, rot, c, a=255):
    ellipse(cx, cy, size * 0.62, size * 0.5, c, a, rot)
    for dx, dy in ((-0.62, -0.55), (-0.22, -0.78), (0.22, -0.78), (0.62, -0.55)):
        ca, sa = math.cos(rot), math.sin(rot)
        ellipse(cx + (dx * ca - dy * sa) * size, cy + (dx * sa + dy * ca) * size,
                size * 0.24, size * 0.3, c, a, rot)


def note(cx, cy, size, c):
    ellipse(cx, cy, size * 0.55, size * 0.42, c, 255, -0.35)
    line(cx + size * 0.48, cy - size * 0.1, cx + size * 0.48, cy - size * 1.7, size * 0.22, c)
    poly([(cx + size * 0.48, cy - size * 1.7), (cx + size * 1.25, cy - size * 1.35),
          (cx + size * 1.25, cy - size * 0.75), (cx + size * 0.48, cy - size * 1.05)], c)


def draw():
    # wall gradient
    for y in range(SH):
        t = y / SH
        c = tuple(int(CREAM_TOP[i] + (CREAM_BOT[i] - CREAM_TOP[i]) * t) for i in range(3))
        row = bytes(c) * SW
        buf[y * SW * 3:(y + 1) * SW * 3] = row
    # terracotta tile band behind the counter
    rrect(-10, 560, 1044, 150, 4, TERRA)
    for gx in range(0, 1025, 128):
        line(gx, 560, gx, 710, 5, TERRA_D, 160)
    line(0, 635, 1024, 635, 5, TERRA_D, 160)
    # window, top right, with sun
    rrect(742, 56, 226, 300, 90, WHITE)
    rrect(758, 72, 194, 268, 78, SKY)
    ellipse(880, 140, 42, 42, (255, 214, 90))
    ellipse(812, 300, 66, 30, WHITE, 200)
    ellipse(900, 322, 58, 26, WHITE, 200)
    line(855, 72, 855, 340, 9, WHITE)
    line(758, 212, 952, 212, 9, WHITE)
    # hanging plant, top left corner
    line(96, 0, 96, 74, 5, WOOD_D)
    poly([(52, 74), (140, 74), (126, 138), (66, 138)], TERRA_D)
    for ang, ln in ((-0.9, 86), (-0.45, 110), (0.0, 96), (0.45, 112), (0.9, 84)):
        ex, ey = 96 + math.sin(ang) * ln, 92 + math.cos(ang) * ln * 0.55
        curve(bez((96, 92), (96 + math.sin(ang) * ln * 0.4, 70), (ex, ey)), 9, GREEN)
        ellipse(ex, ey, 17, 10, GREEN, 255, ang)
    # wooden counter
    rrect(-10, 706, 1044, 330, 4, WOOD)
    rrect(-10, 706, 1044, 26, 4, (198, 138, 82))
    for gy in (790, 872, 950):
        line(0, gy, 1024, gy, 4, WOOD_D, 110)
    for gx, gy, ln in ((90, 830, 180), (700, 920, 220), (180, 985, 240)):
        line(gx, gy, gx + ln, gy, 4, WOOD_D, 90)

    # ---- coffee spill: big spreading pool from mug toward the cat ----
    ellipse(660, 872, 300, 88, COFFEE)
    ellipse(470, 902, 210, 64, COFFEE)
    ellipse(820, 838, 170, 60, COFFEE)
    ellipse(610, 856, 190, 48, COFFEE_L, 130)
    ellipse(430, 888, 110, 30, COFFEE_L, 110)
    for dx, dy, r in ((330, 940, 26), (905, 918, 30), (760, 952, 20), (545, 968, 16)):
        ellipse(dx, dy, r, r * 0.42, COFFEE)
    # ---- tail curling out to the right, white tip ----
    curve(bez((250, 880), (110, 920), (96, 790)), 52, INK)
    curve(bez((250, 880), (110, 920), (96, 790)), 40, BLACK)
    ellipse(98, 782, 30, 38, WHITE, 255, -0.4)
    ring(98, 782, 30, 38, 6, INK, 255, -0.4)

    # ---- body: sitting tuxedo, paws tucked behind (elbows poking out) ----
    ellipse(196, 690, 58, 96, INK, 255, 0.5)     # left elbow behind back
    ellipse(196, 690, 46, 84, BLACK, 255, 0.5)
    ellipse(612, 690, 58, 96, INK, 255, -0.5)    # right elbow behind back
    ellipse(612, 690, 46, 84, BLACK, 255, -0.5)
    ellipse(404, 730, 238, 232, INK)
    ellipse(404, 730, 226, 220, BLACK)
    ellipse(404, 768, 128, 172, WHITE)           # white chest bib
    ellipse(404, 712, 96, 118, (255, 246, 230))
    # hind paws (white socks) splayed at the base
    for hx, rot in ((238, 0.35), (566, -0.35)):
        ellipse(hx, 928, 86, 44, INK, 255, rot)
        ellipse(hx, 928, 74, 34, WHITE, 255, rot)
        for t in (-1, 0, 1):
            line(hx + t * 30 - 6, 906, hx + t * 30 - 10, 928, 6, INK, 170)
    # the incriminating front paw, planted in the spill, coffee-stained
    curve(bez((520, 800), (596, 862), (648, 884)), 56, INK)
    curve(bez((520, 800), (596, 862), (648, 884)), 44, BLACK)
    ellipse(668, 892, 58, 38, INK, 255, -0.25)
    ellipse(668, 892, 48, 30, WHITE, 255, -0.25)
    ellipse(686, 898, 34, 24, COFFEE, 255, -0.25)   # stained half
    ellipse(650, 880, 30, 18, COFFEE_L, 255, -0.25)
    for t in (-1, 0, 1):
        ellipse(700 + t * 4, 866 + abs(t) * 14, 13, 16, COFFEE_D, 255, -0.25)

    # ---- head: huge, whistling up at the ceiling ----
    poly([(238, 330), (268, 128), (404, 252)], INK)          # left ear
    poly([(252, 312), (276, 166), (378, 254)], BLACK)
    poly([(276, 282), (288, 196), (348, 252)], PINK)
    poly([(570, 330), (540, 128), (404, 252)], INK)          # right ear
    poly([(556, 312), (532, 166), (430, 254)], BLACK)
    poly([(532, 282), (520, 196), (460, 252)], PINK)
    ellipse(404, 428, 252, 216, INK)
    ellipse(404, 428, 240, 204, BLACK)
    ellipse(330, 300, 120, 62, BLACK_HI, 120, -0.35)         # sheen
    # white muzzle blaze
    ellipse(404, 540, 150, 104, WHITE)
    ellipse(404, 452, 62, 96, WHITE)
    # eyes rolled up-left, away from the mug
    for ex in (312, 496):
        ellipse(ex, 408, 62, 74, INK)
        ellipse(ex, 408, 54, 66, WHITE)
        ellipse(ex - 22, 376, 30, 38, (52, 110, 66))         # iris up-left
        ellipse(ex - 22, 376, 17, 24, INK)
        ellipse(ex - 32, 362, 9, 12, WHITE)
    # raised guilty brows
    curve(bez((252, 322), (312, 292), (368, 318)), 15, WHITE)
    curve(bez((440, 318), (496, 292), (556, 322)), 15, WHITE)
    # nose + whistling O mouth, off to the side
    poly([(378, 512), (430, 512), (404, 544)], PINK_D)
    ellipse(404, 518, 27, 15, PINK)
    ellipse(470, 572, 30, 36, INK)                            # whistle O
    ellipse(470, 572, 19, 25, (120, 52, 60))
    curve(bez((404, 544), (420, 578), (446, 578)), 8, INK)
    # whiskers
    for wy, tilt in ((520, -16), (548, 2), (576, 20)):
        line(300, wy, 176, wy + tilt, 6, WHITE, 220)
        line(508, wy, 632, wy + tilt, 6, WHITE, 220)
    # sweat drop of pure innocence
    poly([(646, 300), (620, 366), (672, 366)], SWEAT)
    ellipse(646, 372, 27, 27, SWEAT)
    ellipse(636, 360, 9, 13, WHITE, 200)
    # whistle notes drifting up-left
    note(196, 452, 30, TERRA_D)
    note(128, 372, 24, TERRA_D)

    # ---- knocked-over mustard mug, on its side, mouth toward the spill ----
    # handle first (behind body of mug)
    ring(938, 736, 56, 74, 26, INK)
    ring(938, 736, 56, 74, 17, MUSTARD_D)
    # body: tapered cylinder lying down
    poly([(688, 636), (908, 600), (922, 842), (700, 876)], INK)
    poly([(702, 650), (896, 616), (908, 826), (714, 860)], MUSTARD)
    poly([(702, 650), (776, 640), (784, 850), (714, 860)], (250, 198, 78))
    # paw emblem on the mug
    pawprint(842, 738, 40, 0.2, WHITE, 235)
    # open mouth ellipse with coffee still inside
    ellipse(700, 756, 46, 112, INK)
    ellipse(700, 756, 37, 102, WHITE)
    ellipse(696, 756, 29, 88, COFFEE_D)
    ellipse(686, 712, 14, 36, COFFEE_L, 160)
    # coffee pouring out of the mouth into the pool
    poly([(668, 812), (712, 824), (700, 892), (646, 884)], COFFEE)
    ellipse(672, 888, 50, 20, COFFEE)
    # a drip sliding down the mug
    ellipse(878, 830, 12, 22, COFFEE)
    line(878, 790, 878, 826, 10, COFFEE)

    # steam curls rising off the fresh spill (drawn late so they stay visible)
    for sx, ph in ((596, 0.0), (664, 1.4)):
        pts = [(sx + 20 * math.sin(ph + i * 0.55), 806 - i * 16) for i in range(7)]
        curve(pts, 12, WHITE, 200)
    # coffee splatter on the white chest: more evidence
    for dx, dy, r in ((468, 806, 13), (496, 848, 9), (440, 862, 7), (512, 790, 6)):
        ellipse(dx, dy, r, r * 0.8, COFFEE, 235)

    # ---- evidence: coffee pawprint trail, spill -> stained paw -> cat ----
    pawprint(648, 978, 30, -0.7, COFFEE_D, 245)
    pawprint(540, 990, 28, -1.05, COFFEE_D, 240)
    pawprint(438, 978, 26, -1.4, COFFEE_D, 235)
    pawprint(344, 992, 23, -1.65, COFFEE_D, 225)

    # ---- speech bubble ----
    rrect(186, 26, 500, 168, 52, INK)
    rrect(196, 36, 480, 148, 44, WHITE)
    poly([(470, 186), (540, 186), (512, 252)], INK)
    poly([(482, 182), (528, 182), (512, 232)], WHITE)
    text("I JUST", 436, 80, 8.2, INK)
    text("GOT HERE.", 436, 146, 8.2, INK)


def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        for x in range(W):
            i00 = ((2 * y) * SW + 2 * x) * 3
            i01 = i00 + 3
            i10 = i00 + SW * 3
            i11 = i10 + 3
            for ch in range(3):
                raw.append((buf[i00 + ch] + buf[i01 + ch] +
                            buf[i10 + ch] + buf[i11 + ch] + 2) // 4)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)


if __name__ == "__main__":
    draw()
    write_png("/output/entry.png")
