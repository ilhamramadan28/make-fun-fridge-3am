#!/usr/bin/env python3
"""The Fridge at 3 A.M. — a midnight wedding on the middle shelf.

Pure-stdlib procedural PNG: own supersampled canvas + zlib PNG encoder.
Writes one 1024x1024 image to $MAKEFUN_OUTPUT_DIR/entry.png (default /output).
"""
import math
import os
import struct
import zlib

S = 2            # supersample factor, downsampled for anti-aliasing
W = H = 1024     # final image size

# palette
INK = (24, 28, 52)
NIGHT = (10, 14, 34)
WALL_TOP = (196, 222, 235)
WALL_BOT = (120, 160, 190)
SHELF = (225, 240, 248)
SHELF_EDGE = (90, 125, 155)
GLOW = (255, 214, 120)
CHEESE = (255, 196, 64)
CHEESE_D = (232, 158, 32)
SAUSAGE = (178, 84, 62)
SAUSAGE_D = (140, 58, 44)
RED = (214, 48, 58)
PINK = (244, 114, 152)
WHITE = (252, 252, 250)
CREAM = (255, 244, 214)
GREEN = (92, 176, 92)
GREEN_D = (52, 128, 66)
BLUE = (84, 144, 214)
BROWN = (110, 72, 44)
_BLEND_CACHE = {}


class Canvas:
    def __init__(self):
        self.w = W * S
        self.h = H * S
        self.buf = bytearray(self.w * self.h * 3)

    def span(self, x0, x1, y, color, alpha=255):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(x0))
        x1 = min(self.w - 1, int(x1))
        if x1 < x0:
            return
        r, g, b = color
        base = (y * self.w + x0) * 3
        n = x1 - x0 + 1
        if alpha >= 255:
            self.buf[base:base + n * 3] = bytes((r, g, b)) * n
        else:
            # per-channel lookup tables keep blending at C speed
            key = (r, g, b, alpha)
            tables = _BLEND_CACHE.get(key)
            if tables is None:
                a = alpha / 255.0
                ia = 1.0 - a
                tables = tuple(
                    bytes(int(c * a + i * ia) for i in range(256))
                    for c in (r, g, b))
                _BLEND_CACHE[key] = tables
            buf = self.buf
            end = base + n * 3
            for ch in range(3):
                buf[base + ch:end:3] = bytes(buf[base + ch:end:3]).translate(
                    tables[ch])

    def rect(self, x, y, w, h, color, alpha=255):
        for yy in range(int(y * S), int((y + h) * S)):
            self.span(x * S, (x + w) * S - 1, yy, color, alpha)

    def rrect(self, x, y, w, h, rad, color, alpha=255):
        for yy in range(int(y * S), int((y + h) * S)):
            fy = yy / S
            dy = 0.0
            if fy < y + rad:
                dy = (y + rad) - fy
            elif fy > y + h - rad:
                dy = fy - (y + h - rad)
            inset = 0.0
            if dy > 0:
                inset = rad - math.sqrt(max(0.0, rad * rad - dy * dy))
            self.span((x + inset) * S, (x + w - inset) * S - 1, yy, color, alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=255):
        for yy in range(int((cy - ry) * S), int((cy + ry) * S) + 1):
            fy = (yy / S - cy) / ry
            if abs(fy) > 1:
                continue
            dx = rx * math.sqrt(1 - fy * fy)
            self.span((cx - dx) * S, (cx + dx) * S - 1, yy, color, alpha)

    def circle(self, cx, cy, r, color, alpha=255):
        self.ellipse(cx, cy, r, r, color, alpha)

    def poly(self, pts, color, alpha=255):
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys) * S), int(max(ys) * S) + 1):
            fy = yy / S
            nodes = []
            for i in range(len(pts)):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % len(pts)]
                if (y0 <= fy < y1) or (y1 <= fy < y0):
                    nodes.append(x0 + (fy - y0) * (x1 - x0) / (y1 - y0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(nodes[i] * S, nodes[i + 1] * S - 1, yy, color, alpha)

    def line(self, x0, y0, x1, y1, width, color, alpha=255):
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(2, int(dist / 2))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                        width / 2, color, alpha)

    def arc(self, cx, cy, r, a0, a1, width, color, alpha=255):
        steps = max(8, int(abs(a1 - a0) * r / 3))
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            self.circle(cx + r * math.cos(a), cy + r * math.sin(a),
                        width / 2, color, alpha)

    def heart(self, cx, cy, size, color, alpha=255):
        self.circle(cx - size * 0.42, cy - size * 0.28, size * 0.46, color, alpha)
        self.circle(cx + size * 0.42, cy - size * 0.28, size * 0.46, color, alpha)
        self.poly([(cx - size * 0.86, cy - size * 0.05),
                   (cx + size * 0.86, cy - size * 0.05),
                   (cx, cy + size * 1.05)], color, alpha)

    def eyes(self, cx, cy, gap, look=0.0, happy=False):
        for sgn in (-1, 1):
            ex = cx + sgn * gap
            if happy:
                self.arc(ex, cy + 4, 11, math.pi * 1.08, math.pi * 1.92, 6, INK)
            else:
                self.ellipse(ex, cy, 13, 16, WHITE)
                self.circle(ex + look, cy + 2, 7, INK)
                self.circle(ex + look + 2.5, cy - 1, 2.4, WHITE)

    def smile(self, cx, cy, r, width=6):
        self.arc(cx, cy, r, math.pi * 0.18, math.pi * 0.82, width, INK)

    def blush(self, cx, cy, gap):
        for sgn in (-1, 1):
            self.ellipse(cx + sgn * gap, cy, 15, 8, PINK, 120)

    def downsample(self):
        out = bytearray(W * H * 3)
        buf, sw = self.buf, self.w
        for y in range(H):
            r0 = (2 * y) * sw * 3
            r1 = (2 * y + 1) * sw * 3
            o = y * W * 3
            for x in range(W):
                i0 = r0 + 6 * x
                i1 = r1 + 6 * x
                j = o + 3 * x
                out[j] = (buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3]) >> 2
                out[j + 1] = (buf[i0 + 1] + buf[i0 + 4] + buf[i1 + 1] + buf[i1 + 4]) >> 2
                out[j + 2] = (buf[i0 + 2] + buf[i0 + 5] + buf[i1 + 2] + buf[i1 + 5]) >> 2
        return out


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def draw(c):
    # night kitchen around the open fridge
    for y in range(H):
        c.rect(0, y, W, 1, lerp((16, 20, 48), NIGHT, y / H))
    # fridge body / interior
    c.rrect(56, 36, 912, 952, 42, (52, 66, 96))
    for y in range(64, 960):
        c.rect(84, y, 856, 1, lerp(WALL_TOP, WALL_BOT, (y - 64) / 896))
    c.rrect(84, 64, 856, 896, 30, (0, 0, 0), 0)  # no-op keeps edges clean
    # side walls shading
    c.rect(84, 64, 26, 896, (70, 105, 140), 90)
    c.rect(914, 64, 26, 896, (70, 105, 140), 90)
    # door shelves hinted at the right edge
    for yy in (210, 470, 730):
        c.rrect(884, yy, 44, 12, 6, SHELF_EDGE, 160)

    # bulb + glow + light cone
    for r, a in ((330, 26), (250, 34), (175, 44), (115, 56)):
        c.ellipse(512, 150, r, r * 0.82, GLOW, a)
    c.poly([(430, 150), (594, 150), (860, 720), (164, 720)], GLOW, 30)
    c.rrect(478, 84, 68, 26, 8, (90, 100, 120))
    c.circle(512, 142, 40, (255, 236, 170))
    c.circle(512, 142, 27, (255, 248, 205))

    # clock on the back wall: 3:00
    c.circle(828, 168, 56, INK)
    c.circle(828, 168, 48, WHITE)
    for k in range(12):
        a = k * math.pi / 6
        c.circle(828 + 39 * math.sin(a), 168 - 39 * math.cos(a), 3.4, INK)
    c.line(828, 168, 828, 132, 8, INK)          # minute hand up
    c.line(828, 168, 860, 168, 10, RED)         # hour hand at 3
    c.circle(828, 168, 7, INK)

    # top shelf with sleeping jars
    c.rrect(110, 300, 804, 16, 8, SHELF)
    c.rrect(110, 312, 804, 7, 3, SHELF_EDGE)
    for jx, jc in ((150, (232, 120, 90)), (238, (150, 200, 120)),
                   (742, (240, 190, 90))):
        c.rrect(jx, 216, 72, 84, 14, jc)
        c.rrect(jx + 6, 202, 60, 20, 8, INK)
        c.arc(jx + 26, 258, 9, math.pi * 1.1, math.pi * 1.9, 5, INK)
        c.arc(jx + 48, 258, 9, math.pi * 1.1, math.pi * 1.9, 5, INK)
    # a small "zzz" of sleepy peas on the top shelf
    for i, (zx, zy, zr) in enumerate(((356, 250, 10), (384, 224, 13), (418, 194, 16))):
        c.circle(zx, zy, zr, GREEN)
        c.circle(zx - zr * 0.3, zy - zr * 0.3, zr * 0.32, (190, 235, 170))

    # wedding bunting strung under the top shelf
    for seg in range(28):
        t0, t1 = seg / 28, (seg + 1) / 28
        x0, x1 = 120 + 784 * t0, 120 + 784 * t1
        y0 = 330 + 46 * math.sin(math.pi * t0)
        y1 = 330 + 46 * math.sin(math.pi * t1)
        c.line(x0, y0, x1, y1, 4, INK, 170)
    for k in range(13):
        t = (k + 0.5) / 13
        fx = 120 + 784 * t
        fy = 330 + 46 * math.sin(math.pi * t)
        col = (PINK, (255, 210, 90), BLUE, GREEN)[k % 4]
        c.poly([(fx - 21, fy), (fx + 21, fy), (fx, fy + 42)], col)

    # main shelf (the stage)
    c.rrect(96, 712, 832, 20, 9, SHELF)
    c.rrect(96, 728, 832, 9, 4, SHELF_EDGE)
    c.ellipse(512, 726, 330, 20, (255, 240, 200), 90)

    # ---- officiant: ketchup bottle behind the couple ----
    c.rrect(468, 452, 88, 196, 26, INK)
    c.rrect(474, 458, 76, 190, 22, RED)
    c.poly([(486, 458), (538, 458), (524, 404), (500, 404)], RED)
    c.rrect(498, 372, 28, 38, 8, (255, 210, 90))
    c.ellipse(512, 540, 30, 40, CREAM)          # label
    c.heart(512, 532, 15, RED)
    c.eyes(512, 478, 17, look=0)
    c.smile(512, 492, 13, 5)
    # the little book he is reading from
    c.poly([(452, 596), (512, 580), (512, 648), (452, 662)], WHITE)
    c.poly([(572, 596), (512, 580), (512, 648), (572, 662)], (238, 240, 244))
    c.line(512, 580, 512, 648, 5, INK)
    for i in range(3):
        c.line(466, 606 + i * 16, 498, 600 + i * 16, 4, (150, 160, 180))
        c.line(526, 600 + i * 16, 558, 606 + i * 16, 4, (150, 160, 180))

    # ---- bride: cheese wedge in a veil ----
    # veil flowing behind her
    c.poly([(342, 348), (226, 452), (186, 716), (342, 716)], WHITE, 165)
    c.poly([(342, 348), (420, 452), (438, 716), (342, 716)], WHITE, 80)
    c.line(342, 348, 226, 452, 6, WHITE, 200)
    c.line(226, 452, 186, 716, 6, WHITE, 160)
    # wedge body (dress)
    c.poly([(342, 372), (196, 712), (470, 712)], INK)
    c.poly([(342, 384), (210, 704), (456, 704)], CHEESE)
    c.poly([(342, 384), (456, 704), (396, 704)], CHEESE_D, 130)
    # cheese holes
    for hx, hy, hr in ((318, 560, 26), (386, 640, 20), (272, 652, 17),
                       (300, 500, 13)):
        c.circle(hx, hy, hr, CHEESE_D)
        c.circle(hx - hr * 0.25, hy - hr * 0.25, hr * 0.55, (246, 178, 46))
    # tiara band + flower
    c.arc(342, 400, 44, math.pi * 1.08, math.pi * 1.92, 9, (255, 220, 90))
    for k in range(5):
        a = k * 2 * math.pi / 5
        c.circle(296 + 15 * math.cos(a), 352 + 15 * math.sin(a), 11, PINK)
    c.circle(296, 352, 8, (255, 220, 90))
    # face, looking right at the groom
    c.eyes(348, 448, 24, look=5)
    for sgn in (-1, 1):  # lashes
        for k in range(2):
            ex = 348 + sgn * 24 + sgn * (6 + k * 8)
            c.line(ex, 436, ex + sgn * 7, 427, 4.5, INK)
    c.smile(352, 472, 17)
    c.ellipse(352, 490, 9, 6, RED, 170)         # lips
    c.blush(348, 478, 46)
    # bouquet of peas and leaves held in front of her dress
    c.line(292, 588, 262, 642, 16, CHEESE_D)
    for lx, ly in ((228, 632), (262, 612), (292, 636)):
        c.ellipse(lx, ly, 24, 13, GREEN_D)
    for px, py in ((238, 610), (268, 594), (296, 614), (252, 640), (284, 646)):
        c.circle(px, py, 16, GREEN)
        c.circle(px - 5, py - 5, 5.5, (196, 240, 176))
    c.circle(266, 620, 12, PINK)
    c.circle(266, 620, 5, (255, 220, 90))
    # her right arm reaching to hold his hand
    c.line(408, 580, 486, 626, 16, CHEESE_D)
    c.circle(490, 628, 13, CHEESE)

    # ---- groom: sausage in a tuxedo and top hat ----
    c.rrect(596, 392, 128, 320, 62, INK)
    c.rrect(604, 400, 112, 312, 56, SAUSAGE)
    c.ellipse(640, 500, 17, 105, (206, 116, 92), 150)   # sheen
    # tuxedo jacket + shirt
    c.poly([(604, 560), (660, 640), (660, 712), (604, 712)], INK)
    c.poly([(716, 560), (660, 640), (660, 712), (716, 712)], INK)
    c.poly([(632, 548), (688, 548), (660, 648)], WHITE)
    c.circle(660, 596, 5.5, INK)
    c.circle(660, 622, 5.5, INK)
    # bow tie
    c.poly([(660, 540), (622, 522), (622, 558)], RED)
    c.poly([(660, 540), (698, 522), (698, 558)], RED)
    c.circle(660, 540, 9, (170, 30, 44))
    # top hat
    c.rrect(596, 392, 128, 20, 9, INK)
    c.rrect(618, 300, 84, 98, 10, INK)
    c.rrect(618, 366, 84, 24, 6, RED)
    # face, looking left at the bride
    c.eyes(660, 462, 25, look=-5)
    c.smile(656, 488, 18)
    c.blush(660, 492, 48)
    # his left arm holding her hand; ring sparkle where hands meet
    c.line(612, 586, 522, 628, 17, SAUSAGE_D)
    c.circle(516, 630, 13, SAUSAGE)
    for dx, dy in ((0, -22), (16, -14), (-16, -14), (0, 20)):
        c.line(503, 628, 503 + dx, 628 + dy, 5, (255, 226, 110))
    c.circle(503, 628, 7, (255, 240, 170))
    # his right arm raised in a wave
    c.line(712, 570, 782, 486, 17, SAUSAGE_D)
    c.circle(786, 480, 14, SAUSAGE)

    # big heart above the couple
    c.heart(512, 292, 58, INK)
    c.heart(512, 290, 52, RED)
    c.ellipse(484, 262, 15, 9, (255, 170, 180), 200)
    c.heart(404, 330, 20, PINK)
    c.heart(626, 322, 16, PINK)

    # ---- witnesses ----
    # milk carton, left, clapping
    c.rrect(100, 524, 96, 188, 12, INK)
    c.rrect(106, 530, 84, 182, 10, WHITE)
    c.poly([(106, 530), (148, 478), (190, 530)], BLUE)
    c.rrect(106, 602, 84, 50, 6, BLUE)
    c.circle(148, 627, 16, WHITE)
    c.heart(148, 623, 10, BLUE)
    c.eyes(148, 566, 19, happy=True)
    c.smile(148, 580, 13, 5)
    c.line(108, 626, 78, 582, 13, BLUE)
    c.line(188, 626, 218, 582, 13, BLUE)
    c.circle(76, 576, 11, WHITE)
    c.circle(220, 576, 11, WHITE)
    # pickle jar, right
    c.rrect(786, 500, 122, 212, 18, INK)
    c.rrect(792, 506, 110, 206, 15, (168, 216, 226), 210)
    c.rrect(806, 474, 82, 34, 9, RED)
    for px, py, ph in ((822, 596, 150), (862, 586, 170)):
        c.rrect(px, py - ph // 2, 34, ph, 17, GREEN_D)
        c.rrect(px + 4, py - ph // 2 + 4, 26, ph - 8, 13, GREEN)
        c.eyes(px + 17, py - 26, 9, happy=True)
        c.smile(px + 17, py - 12, 8, 4)
    c.rrect(792, 506, 26, 206, 12, WHITE, 70)   # glass shine

    # confetti peas and petals falling
    confetti = [(150, 380), (250, 330), (470, 210), (580, 240), (700, 360),
                (790, 300), (880, 420), (120, 470), (920, 560), (330, 250),
                (660, 180), (760, 460), (200, 430), (860, 640)]
    for i, (fx, fy) in enumerate(confetti):
        col = (GREEN, PINK, (255, 210, 90), BLUE)[i % 4]
        c.circle(fx, fy, 8 if i % 2 else 6, col, 220)

    # ---- bottom shelf: leftovers peeking up at the ceremony ----
    c.rrect(96, 916, 832, 18, 8, SHELF)
    c.rrect(96, 930, 832, 8, 4, SHELF_EDGE)
    # leftover container with eyes over the rim
    c.rrect(150, 806, 190, 110, 16, (120, 170, 205))
    c.rrect(140, 786, 210, 30, 12, BLUE)
    c.eyes(245, 772, 30)
    c.smile(245, 782, 15, 6)
    # egg carton with three eggs watching
    c.rrect(420, 862, 210, 54, 12, (196, 164, 120))
    for ex in (462, 525, 588):
        c.ellipse(ex, 838, 30, 38, INK)
        c.ellipse(ex, 838, 26, 34, CREAM)
        c.eyes(ex, 832, 10, happy=True)
        c.smile(ex, 844, 8, 4)
    # carrot lying down, smiling in its sleep
    c.poly([(700, 880), (880, 846), (884, 884), (706, 912)], (240, 130, 50))
    for k in range(3):
        c.line(884, 862, 924 + k * 8, 826 + k * 20, 9, GREEN_D)
    c.arc(752, 884, 10, math.pi * 1.1, math.pi * 1.9, 5, INK)
    c.smile(786, 892, 10, 5)

    # vignette: darkness closing in at the corners
    for r, a in ((760, 60), (860, 46), (960, 34)):
        c.ellipse(512, 512, r, r, NIGHT, 0)
    for yy in range(H):
        edge = int(70 * (abs(yy - 512) / 512) ** 3)
        if edge:
            c.rect(0, yy, W, 1, NIGHT, edge)


def write_png(path, pixels):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += pixels[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    os.chmod(path, 0o644)


def main():
    canvas = Canvas()
    draw(canvas)
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"), canvas.downsample())


if __name__ == "__main__":
    main()
