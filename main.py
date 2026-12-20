#!/usr/bin/env python3
"""Wordless comedy image: a proud guard dog helps a raccoon raid snacks.

Draws one original 1024x1024 PNG to /output/entry.png with a tiny
standard-library rasterizer (supersampled 2x, then box-downscaled) and a
hand-written PNG encoder: no third-party packages at all. No text anywhere
in the picture. Deterministic: fixed coordinates, no randomness, no clock,
no network.
"""
import math
import os
import struct
import zlib

S = 2  # supersample factor
W = 1024 * S
OUT = "/output/entry.png"

INK = (58, 36, 28)
WALL_TOP = (38, 74, 92)
WALL_BOT = (24, 52, 70)
FLOOR_A = (238, 222, 190)
FLOOR_B = (196, 120, 92)
WOOD = (146, 92, 58)
WOOD_D = (110, 66, 40)
COUNTER = (245, 231, 205)
CABINET = (64, 116, 118)
CABINET_D = (46, 90, 94)
DOG = (240, 178, 92)
DOG_D = (205, 132, 60)
DOG_CREAM = (255, 238, 205)
EAR = (160, 94, 48)
CAP = (44, 82, 150)
CAP_D = (32, 62, 118)
GOLD = (255, 199, 64)
PINK = (244, 130, 140)
TONGUE = (240, 110, 130)
RAC = (150, 158, 170)
RAC_D = (96, 104, 118)
RAC_CREAM = (238, 240, 244)
MASK = (52, 56, 68)
COOKIE = (222, 160, 92)
COOKIE_D = (176, 116, 60)
CHOC = (96, 56, 34)
RED = (214, 72, 72)
GREEN = (96, 178, 110)
CREAM = (255, 246, 224)


def sc(v):
    return v * S


def box(x0, y0, x1, y1):
    return [sc(x0), sc(y0), sc(x1), sc(y1)]


def pts(seq):
    return [(sc(x), sc(y)) for x, y in seq]


class Canvas:
    """Minimal RGB rasterizer over a bytearray, supersampled by S."""

    def __init__(self):
        self.px = bytearray(bytes(WALL_TOP) * (W * W))
        self.d = self  # scene code calls c.d.rectangle like a draw object

    def _span(self, y, x0, x1, color):
        if y < 0 or y >= W:
            return
        x0 = max(0, int(math.ceil(x0)))
        x1 = min(W - 1, int(math.floor(x1)))
        if x1 < x0:
            return
        base = (y * W + x0) * 3
        n = x1 - x0 + 1
        if len(color) == 3:
            self.px[base:base + 3 * n] = bytes(color) * n
        else:  # alpha blend
            a = color[3] / 255.0
            for i in range(base, base + 3 * n, 3):
                self.px[i] = int(color[0] * a + self.px[i] * (1 - a))
                self.px[i + 1] = int(color[1] * a + self.px[i + 1] * (1 - a))
                self.px[i + 2] = int(color[2] * a + self.px[i + 2] * (1 - a))

    def rectangle(self, b, fill):
        x0, y0, x1, y1 = b
        for y in range(int(y0), int(y1)):
            self._span(y, x0, x1 - 1, fill)

    def _fill_poly(self, seq, color):
        if color is None:
            return
        ys = [p[1] for p in seq]
        y_lo = max(0, int(math.floor(min(ys))))
        y_hi = min(W - 1, int(math.ceil(max(ys))))
        edges = list(zip(seq, seq[1:] + seq[:1]))
        for y in range(y_lo, y_hi + 1):
            yc = y + 0.5
            xs = []
            for (ax, ay), (bx, by) in edges:
                if (ay <= yc < by) or (by <= yc < ay):
                    xs.append(ax + (yc - ay) * (bx - ax) / (by - ay))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._span(y, xs[i], xs[i + 1], color)

    def _fill_ellipse(self, b, color):
        if color is None:
            return
        x0, y0, x1, y1 = b
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        rx, ry = max(0.5, (x1 - x0) / 2), max(0.5, (y1 - y0) / 2)
        for y in range(max(0, int(y0)), min(W - 1, int(y1)) + 1):
            t = (y + 0.5 - cy) / ry
            if abs(t) >= 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self._span(y, cx - dx, cx + dx, color)

    def ellipse(self, b, fill, outline=INK, width=5):
        bb = box(*b)
        if outline:
            self._fill_ellipse(bb, outline)
            w = sc(width)
            self._fill_ellipse([bb[0] + w, bb[1] + w, bb[2] - w, bb[3] - w],
                               fill)
        else:
            self._fill_ellipse(bb, fill)

    def circle(self, cx, cy, r, fill, outline=INK, width=5):
        self.ellipse((cx - r, cy - r, cx + r, cy + r), fill, outline, width)

    def poly(self, seq, fill, outline=INK, width=5):
        self._fill_poly(pts(seq), fill)
        if outline:
            self.line(seq + [seq[0]], outline, width)

    def line(self, seq, fill=INK, width=6):
        if len(seq) == 1 and len(seq[0]) == 4:  # flat (x0, y0, x1, y1)
            x0, y0, x1, y1 = seq[0]
            seq = [(x0, y0), (x1, y1)]
        hw = sc(width) / 2
        for (ax, ay), (bx, by) in zip(seq, seq[1:]):
            ax, ay, bx, by = sc(ax), sc(ay), sc(bx), sc(by)
            dx, dy = bx - ax, by - ay
            length = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / length * hw, dx / length * hw
            self._fill_poly([(ax + nx, ay + ny), (bx + nx, by + ny),
                             (bx - nx, by - ny), (ax - nx, ay - ny)], fill)
        for x, y in seq:  # round joints and caps
            r = width / 2
            self._fill_ellipse(box(x - r, y - r, x + r, y + r), fill)

    def arc(self, b, start, end, fill=INK, width=6):
        x0, y0, x1, y1 = b
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        rx, ry = (x1 - x0) / 2, (y1 - y0) / 2
        sweep = (end - start) % 360 or 360
        steps = max(8, int(sweep / 4))
        seq = [(cx + rx * math.cos(math.radians(start + sweep * i / steps)),
                cy + ry * math.sin(math.radians(start + sweep * i / steps)))
               for i in range(steps + 1)]
        self.line(seq, fill, width)

    def rrect(self, b, radius, fill, outline=INK, width=5):
        x0, y0, x1, y1 = b
        r = min(radius, (x1 - x0) / 2, (y1 - y0) / 2)
        seq = []
        for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0),
                           (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
            for i in range(7):
                a = math.radians(a0 + 90 * i / 6)
                seq.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        self.poly(seq, fill, outline, width)

    def star(self, cx, cy, r, fill=GOLD, rot=-90):
        seq = []
        for i in range(10):
            ang = math.radians(rot + i * 36)
            rad = r if i % 2 == 0 else r * 0.45
            seq.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
        self.poly(seq, fill, INK, 4)

    def heart(self, cx, cy, r, fill=PINK):
        self.circle(cx - r * 0.45, cy - r * 0.25, r * 0.55, fill, None)
        self.circle(cx + r * 0.45, cy - r * 0.25, r * 0.55, fill, None)
        self.poly([(cx - r * 0.95, cy), (cx + r * 0.95, cy),
                   (cx, cy + r * 1.15)], fill, None)
        self.arc((cx - r, cy - r * 0.8, cx, cy + r * 0.3), 90, 300, INK, 4)
        self.arc((cx, cy - r * 0.8, cx + r, cy + r * 0.3), 240, 90, INK, 4)
        self.line([(cx - r * 0.95, cy + r * 0.05), (cx, cy + r * 1.15)], INK, 4)
        self.line([(cx + r * 0.95, cy + r * 0.05), (cx, cy + r * 1.15)], INK, 4)

    def cookie(self, cx, cy, r, rot=0):
        self.circle(cx, cy, r, COOKIE, COOKIE_D, 4)
        for dx, dy in ((-0.4, -0.3), (0.35, -0.45), (0.05, 0.1),
                       (-0.45, 0.4), (0.5, 0.35)):
            a = math.radians(rot)
            x = cx + r * (dx * math.cos(a) - dy * math.sin(a))
            y = cy + r * (dx * math.sin(a) + dy * math.cos(a))
            self.circle(x, y, max(3, r * 0.14), CHOC, None)

    def sparkle(self, cx, cy, r, fill=GOLD):
        self.poly([(cx, cy - r), (cx + r * 0.28, cy - r * 0.28),
                   (cx + r, cy), (cx + r * 0.28, cy + r * 0.28),
                   (cx, cy + r), (cx - r * 0.28, cy + r * 0.28),
                   (cx - r, cy), (cx - r * 0.28, cy - r * 0.28)],
                  fill, None)


def background(c):
    # Wall gradient bands.
    for i in range(64):
        t = i / 63
        col = tuple(int(WALL_TOP[k] + (WALL_BOT[k] - WALL_TOP[k]) * t)
                    for k in range(3))
        c.d.rectangle(box(0, i * 13, 1024, i * 13 + 14), fill=col)
    # Wallpaper dots.
    for y in range(40, 800, 92):
        for x in range(36 + (y // 92 % 2) * 46, 1024, 92):
            c.circle(x, y, 5, (255, 255, 255, 36), None)
    # Window with moon and stars, top-left.
    c.rrect((52, 52, 308, 336), 18, (18, 34, 66), WOOD_D, 10)
    c.circle(238, 128, 42, (255, 240, 190), None)
    c.circle(220, 116, 38, (18, 34, 66), None)
    for x, y, r in ((96, 96, 7), (150, 160, 5), (104, 238, 6), (262, 248, 5),
                    (180, 84, 4), (128, 300, 4)):
        c.sparkle(x, y, r, (255, 246, 200))
    c.line([(180, 56, 180, 332)], WOOD_D, 9)
    c.line([(56, 194, 304, 194)], WOOD_D, 9)
    c.rrect((40, 330, 320, 356), 8, WOOD, INK, 5)
    # Upper cabinets, top-right, with jars (blank, no labels).
    c.rrect((600, 64, 992, 252), 14, CABINET, INK, 6)
    for x in (600, 731, 862):
        c.line([(x, 70, x, 246)], CABINET_D, 5)
    for cx in (665, 796, 927):
        c.circle(cx, 158, 9, GOLD, INK, 4)
    for x, col in ((648, RED), (700, GOLD), (906, GREEN)):
        c.rrect((x, 268, x + 44, 330), 9, (226, 238, 240), INK, 4)
        c.ellipse((x + 6, 292, x + 38, 326), col, None)
        c.rrect((x - 3, 258, x + 47, 274), 6, WOOD, INK, 4)
    # Hanging pan.
    c.line([(520, 60, 520, 128)], INK, 6)
    c.circle(520, 178, 52, (120, 130, 142), INK, 6)
    c.circle(520, 178, 36, (150, 160, 172), INK, 4)
    # Checkered floor.
    c.d.rectangle(box(0, 852, 1024, 1024), fill=FLOOR_A)
    for row in range(3):
        y0 = 852 + row * 58
        for col_i in range(9):
            if (row + col_i) % 2 == 0:
                x0 = col_i * 128 - row * 22
                c.poly([(x0, y0), (x0 + 128, y0), (x0 + 106, y0 + 58),
                        (x0 - 22, y0 + 58)], FLOOR_B, None)
    c.line([(0, 852, 1024, 852)], INK, 6)


def counter(c):
    # Counter body and slab on the right.
    c.rrect((452, 632, 1024, 880), 10, CABINET, INK, 6)
    for x in (452, 643, 834):
        c.line([(x, 640, x, 872)], CABINET_D, 5)
    for cx in (548, 738, 929):
        c.rrect((cx - 52, 690, cx + 52, 806), 12, None, CABINET_D, 5)
        c.circle(cx, 748, 10, GOLD, INK, 4)
    c.rrect((428, 596, 1024, 640), 12, COUNTER, INK, 6)
    c.line([(436, 618, 1016, 618)], (214, 192, 158), 4)
    # Tipped cookie jar spilling cookies on the counter.
    c.poly([(880, 596), (892, 500), (982, 484), (1002, 580)], (214, 234, 238), INK, 6)
    c.ellipse((884, 478, 990, 512), (238, 248, 250), INK, 5)
    c.ellipse((902, 492, 972, 508), (120, 84, 52), None)
    c.cookie(858, 580, 30, 20)
    c.cookie(812, 588, 24, -30)
    c.cookie(936, 586, 26, 55)
    # Cupcake and cheese wedge waiting to be stolen.
    c.poly([(492, 596), (506, 548), (562, 548), (576, 596)], RED, INK, 5)
    for x in (512, 534, 556):
        c.line([(x, 556, x - 4, 592)], (168, 44, 44), 4)
    c.circle(534, 536, 34, PINK, INK, 5)
    c.circle(534, 506, 13, RED, INK, 4)
    c.poly([(596, 596), (668, 596), (668, 540)], GOLD, INK, 5)
    for x, y, r in ((640, 578, 9), (620, 590, 6), (654, 560, 6)):
        c.circle(x, y, r, (226, 164, 40), None)


def raccoon(c):
    # Striped tail curling up behind, outlined in segments.
    tail = [(848, 572), (924, 540), (956, 452), (932, 368), (872, 332)]
    c.line(tail, INK, 70)
    c.line(tail, RAC, 58)
    for i, (x, y) in enumerate(tail[1:-1]):
        c.circle(x, y, 26, MASK if i % 2 == 0 else RAC, None)
    c.circle(872, 332, 27, MASK, None)
    # Body sitting on the counter, belly out.
    c.ellipse((690, 420, 872, 616), RAC, INK, 6)
    c.ellipse((728, 478, 834, 610), RAC_CREAM, None)
    # Feet kicked out happily.
    c.ellipse((664, 566, 748, 616), RAC_D, INK, 5)
    c.ellipse((806, 566, 892, 616), RAC_D, INK, 5)
    for x in (690, 716, 832, 858):
        c.line([(x, 584, x, 604)], INK, 4)
    # Rounded ears.
    for cx in (716, 846):
        c.circle(cx, 334, 38, RAC, INK, 5)
        c.circle(cx, 334, 20, PINK, None)
    # Head.
    c.ellipse((682, 318, 880, 502), RAC, INK, 6)
    # Bulging stuffed cheeks.
    c.circle(716, 448, 46, RAC_CREAM, INK, 5)
    c.circle(846, 448, 46, RAC_CREAM, INK, 5)
    c.ellipse((736, 420, 826, 500), RAC_CREAM, None)
    # Bandit mask.
    c.poly([(692, 384), (746, 356), (781, 378), (816, 356), (870, 384),
            (856, 432), (806, 418), (781, 436), (756, 418), (706, 432)],
           MASK, INK, 4)
    # Gleeful eyes looking down at the loot sack.
    for cx in (744, 818):
        c.circle(cx, 398, 17, (255, 255, 255), None)
        c.circle(cx - 6, 404, 9, INK, None)
        c.circle(cx - 9, 400, 3, (255, 255, 255), None)
    c.arc((716, 340, 772, 384), 200, 330, INK, 6)   # raised brows
    c.arc((790, 340, 846, 384), 210, 340, INK, 6)
    # Nose and smug grin with a cookie clamped in it.
    c.ellipse((762, 430, 800, 456), MASK, INK, 4)
    c.arc((724, 438, 838, 512), 15, 165, INK, 6)
    c.cookie(781, 486, 30, 15)
    # Left arm tossing a cookie down toward the sack.
    c.line([(712, 478), (640, 520), (596, 556)], RAC, 44)
    c.circle(592, 560, 26, RAC_D, INK, 5)
    c.cookie(556, 586, 27, -20)
    # Right arm hugging a stolen cupcake.
    c.line([(852, 480), (902, 528), (884, 574)], RAC, 44)
    c.circle(882, 578, 25, RAC_D, INK, 5)
    c.poly([(842, 548), (852, 508), (896, 508), (906, 548)], (96, 150, 220), INK, 4)
    c.circle(874, 496, 27, CREAM, INK, 4)
    c.circle(874, 472, 10, RED, INK, 3)


def dog(c):
    # Wagging tail sweeping low behind, with motion arcs.
    tail = [(226, 792), (158, 788), (104, 748), (76, 688)]
    c.line(tail, INK, 62)
    c.line(tail, DOG_D, 50)
    c.circle(76, 686, 26, DOG_D, INK, 5)
    for r in (54, 88):
        c.arc((76 - r, 686 - r, 76 + r, 686 + r), 185, 295, GOLD, 7)
    # Hind legs and big feet planted proudly.
    c.ellipse((216, 760, 330, 922), DOG, INK, 6)
    c.ellipse((360, 760, 474, 922), DOG, INK, 6)
    c.ellipse((188, 884, 348, 952), DOG_CREAM, INK, 6)
    c.ellipse((348, 884, 508, 952), DOG_CREAM, INK, 6)
    for x in (252, 292, 412, 452):
        c.line([(x, 908, x, 938)], INK, 5)
    # Puffed-out chest / belly.
    c.ellipse((196, 486, 500, 856), DOG, INK, 6)
    c.ellipse((262, 560, 438, 842), DOG_CREAM, None)
    # Spots.
    c.ellipse((222, 560, 292, 640), DOG_D, None)
    c.ellipse((420, 700, 478, 768), DOG_D, None)
    # Both front paws holding the loot sack wide open (drawn later);
    # arms reach right toward the counter.
    c.line([(452, 580), (548, 626), (612, 652)], DOG, 56)
    c.line([(440, 668), (530, 714), (596, 728)], DOG, 56)
    # Floppy ears flying with excitement.
    c.poly([(238, 300), (140, 330), (128, 500), (196, 556), (262, 470)],
           EAR, INK, 6)
    c.poly([(462, 300), (556, 322), (576, 486), (512, 548), (444, 464)],
           EAR, INK, 6)
    # Head, beaming straight at the viewer.
    c.ellipse((212, 216, 492, 528), DOG, INK, 6)
    c.ellipse((286, 392, 420, 516), DOG_CREAM, None)      # muzzle
    c.ellipse((228, 250, 318, 340), DOG_D, None)          # eye patch spot
    # Rosy cheeks.
    c.ellipse((232, 408, 306, 462), (246, 150, 140, 170), None)
    c.ellipse((404, 408, 478, 462), (246, 150, 140, 170), None)
    # Happy closed-arc eyes, raised proud brows.
    c.arc((258, 318, 330, 378), 180, 360, INK, 10)
    c.arc((382, 318, 454, 378), 180, 360, INK, 10)
    c.arc((252, 282, 336, 336), 195, 335, INK, 8)
    c.arc((376, 282, 460, 336), 205, 345, INK, 8)
    # Big nose.
    c.ellipse((316, 404, 392, 462), INK, INK, 4)
    c.ellipse((332, 412, 366, 434), (255, 255, 255, 200), None)
    # Curved collar band with star tag (tongue lolls over it).
    band = [(258 + 196 * t, 548 + 30 * math.sin(math.pi * t))
            for t in (i / 12 for i in range(13))]
    band += [(454 - 196 * t, 586 + 30 * math.sin(math.pi * t))
             for t in (i / 12 for i in range(13))]
    c.poly(band, RED, INK, 5)
    c.star(355, 640, 24)
    # Enormous open grin: curved dark mouth, buck teeth, tongue out.
    mouth = [(354 + 72 * math.cos(math.radians(a)),
              452 + 88 * math.sin(math.radians(a)))
             for a in range(0, 181, 10)]
    c.poly(mouth, (120, 48, 48), INK, 6)
    c.rrect((324, 450, 384, 484), 7, (255, 255, 255), INK, 4)
    c.line([(354, 454, 354, 480)], (200, 200, 200), 4)
    tongue = [(330, 506), (382, 506), (390, 574), (374, 600),
              (340, 600), (324, 572)]
    c.poly(tongue, TONGUE, INK, 5)
    c.line([(356, 522, 356, 584)], (204, 80, 104), 5)
    c.arc((262, 430, 330, 492), 90, 210, INK, 6)   # grin creases
    c.arc((378, 430, 446, 492), -30, 90, INK, 6)
    # Guard cap, tilted, gold star badge (no lettering).
    c.poly([(238, 262), (268, 168), (356, 132), (448, 168), (472, 262)],
           CAP, INK, 6)
    c.poly([(214, 262), (496, 262), (524, 300), (186, 300)], CAP_D, INK, 6)
    c.star(355, 206, 34)


def sack_and_loot(c):
    # Cookies arcing from raccoon paws down into the sack.
    c.cookie(540, 634, 25, 30)
    c.cookie(576, 682, 23, -45)
    c.cookie(528, 706, 21, 70)
    for x, y in ((566, 612), (512, 668), (596, 726)):
        c.circle(x, y, 6, COOKIE_D, None)
    # The loot sack the dog holds open, overflowing.
    c.poly([(548, 736), (760, 736), (800, 892), (740, 966), (566, 966),
            (512, 892)], (176, 138, 92), INK, 6)
    c.ellipse((536, 706, 772, 772), (120, 88, 54), INK, 6)
    c.ellipse((562, 718, 746, 760), (84, 60, 38), None)
    c.cookie(606, 726, 34, 10)
    c.cookie(676, 716, 38, -25)
    c.cookie(728, 734, 30, 40)
    c.poly([(640, 736), (652, 692), (700, 692), (712, 736)], RED, INK, 4)
    c.circle(676, 684, 26, PINK, INK, 4)
    c.circle(676, 660, 10, RED, INK, 3)
    # Sack patch and stitching (no lettering).
    c.rrect((604, 820, 700, 906), 10, (196, 158, 108), INK, 4)
    for x in range(616, 700, 18):
        c.line([(x, 828, x + 9, 828)], INK, 3)
        c.line([(x, 898, x + 9, 898)], INK, 3)
    # Dog paws gripping the sack rim.
    c.ellipse((578, 620, 650, 686), DOG, INK, 6)
    c.ellipse((562, 698, 632, 762), DOG, INK, 6)
    for x, y in ((600, 634), (624, 632), (586, 712), (608, 710)):
        c.line([(x, y, x + 3, y + 22)], INK, 4)
    # Spilled cookies and crumbs on the floor.
    c.cookie(486, 966, 28, 15)
    c.cookie(830, 950, 26, -35)
    for x, y in ((440, 940), (790, 986), (880, 912), (524, 990)):
        c.circle(x, y, 7, COOKIE_D, None)


def props(c):
    # Dropped guard flashlight, beam helpfully lighting the heist.
    c.poly([(120, 940), (330, 700), (470, 760), (210, 980)],
           (255, 240, 170, 70), None)
    c.poly([(96, 928), (196, 896), (224, 944), (124, 976)], CAP, INK, 5)
    c.poly([(196, 896), (238, 884), (262, 930), (224, 944)], GOLD, INK, 5)
    c.circle(252, 906, 10, (255, 250, 210), INK, 3)
    # Hearts and sparkles: pure pride, no words.
    c.heart(560, 300, 34)
    c.heart(640, 392, 24)
    c.heart(500, 420, 20)
    for x, y, r in ((596, 210, 18), (668, 300, 13), (452, 120, 14),
                    (918, 300, 15), (96, 430, 13)):
        c.sparkle(x, y, r)
    # Motion swooshes around the tossing paw.
    c.arc((520, 520, 660, 660), 120, 210, GOLD, 7)
    c.arc((496, 496, 684, 684), 125, 200, GOLD, 6)


def downscale(px):
    """Box-downscale the supersampled buffer to 1024x1024 RGB rows."""
    rows = []
    stride = W * 3
    for y in range(1024):
        top = (2 * y) * stride
        bot = top + stride
        row = bytearray(1024 * 3)
        for x in range(1024):
            i = top + 6 * x
            j = bot + 6 * x
            o = 3 * x
            row[o] = (px[i] + px[i + 3] + px[j] + px[j + 3] + 2) // 4
            row[o + 1] = (px[i + 1] + px[i + 4] + px[j + 1] + px[j + 4] + 2) // 4
            row[o + 2] = (px[i + 2] + px[i + 5] + px[j + 2] + px[j + 5] + 2) // 4
        rows.append(bytes(row))
    return rows


def write_png(path, rows):
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + row for row in rows)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    os.chmod(path, 0o644)
    return len(png)


def main():
    c = Canvas()
    background(c)
    counter(c)
    raccoon(c)
    dog(c)
    sack_and_loot(c)
    props(c)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    size = write_png(OUT, downscale(c.px))
    print(f"wrote {OUT}: 1024x1024, {size} bytes")


if __name__ == "__main__":
    main()
