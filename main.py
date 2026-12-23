#!/usr/bin/env python3
"""Shiba Barista Latte Art Sprint.

Draws one original square illustration with a small scanline rasterizer:
a focused Shiba Inu barista pours steamed milk into a ceramic cup,
finishing a clear rosetta-and-heart latte art pattern.  The scene is
rendered at twice the output size and box-downscaled for anti-aliasing,
then encoded as PNG with only the Python standard library.
"""

import math
import os
import struct
import sys
import zlib

W = 2048
H = 2048
OUT = 1024

# Warm cafe palette.
INK = (74, 44, 30)
WALL_TOP = (250, 231, 199)
WALL_BOT = (238, 199, 154)
WOOD = (154, 96, 58)
WOOD_DARK = (112, 64, 38)
WOOD_LIGHT = (190, 128, 78)
CREAM = (255, 246, 226)
PAPER = (255, 251, 240)
SHIBA = (216, 118, 52)
SHIBA_DARK = (184, 88, 38)
SHIBA_LIGHT = (238, 152, 78)
FUR_CREAM = (255, 238, 210)
TEAL = (24, 105, 102)
TEAL_DARK = (16, 78, 78)
TEAL_LIGHT = (52, 138, 130)
RUST = (184, 74, 57)
PINK = (244, 145, 150)
BLUSH = (246, 164, 138)
METAL = (176, 186, 194)
METAL_DARK = (112, 126, 138)
METAL_LIGHT = (226, 233, 238)
COFFEE = (92, 48, 26)
CREMA = (176, 108, 58)
MILK = (255, 248, 232)
SKY = (252, 205, 150)
LEAF = (86, 142, 82)
LEAF_DARK = (58, 108, 62)


def mix(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    def __init__(self, width, height):
        self.w = width
        self.h = height
        self.px = bytearray(width * height * 3)

    def span(self, y, x0, x1, color):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(math.ceil(x0)))
        x1 = min(self.w - 1, int(math.floor(x1)))
        if x1 < x0:
            return
        start = (y * self.w + x0) * 3
        self.px[start:start + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def fill(self, color):
        self.px[:] = bytes(color) * (self.w * self.h)

    def rect(self, x, y, w, h, color):
        for yy in range(max(0, int(y)), min(self.h, int(y + h))):
            self.span(yy, x, x + w - 1, color)

    def gradient(self, y0, y1, top, bottom):
        steps = max(1, int(y1 - y0))
        for i in range(steps):
            color = mix(top, bottom, i / steps)
            self.span(int(y0) + i, 0, self.w - 1, color)

    def ellipse(self, cx, cy, rx, ry, color):
        y_lo = max(0, int(math.floor(cy - ry)))
        y_hi = min(self.h - 1, int(math.ceil(cy + ry)))
        for y in range(y_lo, y_hi + 1):
            t = (y - cy) / ry
            if abs(t) >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - t * t)
            self.span(y, cx - dx, cx + dx, color)

    def ellipse_alpha(self, cx, cy, rx, ry, color, alpha):
        y_lo = max(0, int(math.floor(cy - ry)))
        y_hi = min(self.h - 1, int(math.ceil(cy + ry)))
        keep = 1.0 - alpha
        for y in range(y_lo, y_hi + 1):
            t = (y - cy) / ry
            if abs(t) >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - t * t)
            x_lo = max(0, int(math.ceil(cx - dx)))
            x_hi = min(self.w - 1, int(math.floor(cx + dx)))
            base = y * self.w * 3
            for x in range(x_lo, x_hi + 1):
                i = base + x * 3
                self.px[i] = round(self.px[i] * keep + color[0] * alpha)
                self.px[i + 1] = round(self.px[i + 1] * keep + color[1] * alpha)
                self.px[i + 2] = round(self.px[i + 2] * keep + color[2] * alpha)

    def rot_ellipse(self, cx, cy, rx, ry, degrees, color):
        ang = math.radians(degrees)
        ca = math.cos(ang)
        sa = math.sin(ang)
        reach = math.hypot(rx, ry) + 2
        y_lo = max(0, int(cy - reach))
        y_hi = min(self.h - 1, int(cy + reach))
        x_lo = max(0, int(cx - reach))
        x_hi = min(self.w - 1, int(cx + reach))
        for y in range(y_lo, y_hi + 1):
            dy = y - cy
            run_start = None
            for x in range(x_lo, x_hi + 2):
                inside = False
                if x <= x_hi:
                    dx = x - cx
                    u = (dx * ca + dy * sa) / rx
                    v = (-dx * sa + dy * ca) / ry
                    inside = u * u + v * v <= 1.0
                if inside and run_start is None:
                    run_start = x
                elif not inside and run_start is not None:
                    self.span(y, run_start, x - 1, color)
                    run_start = None

    def poly(self, points, color):
        ys = [p[1] for p in points]
        y_lo = max(0, int(math.floor(min(ys))))
        y_hi = min(self.h - 1, int(math.ceil(max(ys))))
        count = len(points)
        for y in range(y_lo, y_hi + 1):
            nodes = []
            for i in range(count):
                x1, y1 = points[i]
                x2, y2 = points[(i + 1) % count]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(y, nodes[i], nodes[i + 1], color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def line(self, x1, y1, x2, y2, width, color):
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(1, int(dist / max(2.0, width * 0.22)))
        r = width / 2.0
        for i in range(steps + 1):
            t = i / steps
            self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, color)

    def polyline(self, points, width, color, closed=False):
        pts = list(points)
        if closed and pts:
            pts.append(pts[0])
        for i in range(len(pts) - 1):
            self.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                      width, color)

    def curve(self, p0, p1, p2, p3, width, color, taper=0.0):
        steps = 90
        prev = None
        for i in range(steps + 1):
            t = i / steps
            mt = 1.0 - t
            x = (mt ** 3 * p0[0] + 3 * mt * mt * t * p1[0]
                 + 3 * mt * t * t * p2[0] + t ** 3 * p3[0])
            y = (mt ** 3 * p0[1] + 3 * mt * mt * t * p1[1]
                 + 3 * mt * t * t * p2[1] + t ** 3 * p3[1])
            w = width * (1.0 - taper * t)
            if prev is not None:
                self.line(prev[0], prev[1], x, y, w, color)
            prev = (x, y)

    def rrect(self, x, y, w, h, r, color):
        r = min(r, w / 2.0, h / 2.0)
        self.rect(x + r, y, w - 2 * r, h, color)
        self.rect(x, y + r, w, h - 2 * r, color)
        for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                       (x + r, y + h - r), (x + w - r, y + h - r)):
            self.circle(cx, cy, r, color)

    def rrect_outline(self, x, y, w, h, r, width, color):
        pts = []
        corners = ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0),
                   (x + r, y + h - r, 90), (x + r, y + r, 180))
        for cx, cy, start in corners:
            for a in range(start, start + 91, 15):
                rad = math.radians(a)
                pts.append((cx + r * math.cos(rad), cy + r * math.sin(rad)))
        self.polyline(pts, width, color, closed=True)

    def arc(self, cx, cy, rx, ry, start, end, width, color):
        steps = max(8, int(abs(end - start) / 4))
        prev = None
        for i in range(steps + 1):
            ang = math.radians(start + (end - start) * i / steps)
            pt = (cx + rx * math.cos(ang), cy + ry * math.sin(ang))
            if prev is not None:
                self.line(prev[0], prev[1], pt[0], pt[1], width, color)
            prev = pt

    def heart(self, cx, cy, size, color):
        pts = []
        for i in range(72):
            t = 2.0 * math.pi * i / 72.0
            x = 16.0 * math.sin(t) ** 3
            y = (13.0 * math.cos(t) - 5.0 * math.cos(2 * t)
                 - 2.0 * math.cos(3 * t) - math.cos(4 * t))
            pts.append((cx + x * size / 16.0, cy - y * size / 16.0))
        self.poly(pts, color)

    def bean(self, cx, cy, size, degrees):
        self.rot_ellipse(cx, cy, size, size * 0.68, degrees, (104, 58, 34))
        ang = math.radians(degrees)
        dx = math.cos(ang) * size * 0.72
        dy = math.sin(ang) * size * 0.72
        mx = -math.sin(ang) * size * 0.22
        my = math.cos(ang) * size * 0.22
        self.curve((cx - dx, cy - dy), (cx - dx * 0.3 + mx, cy - dy * 0.3 + my),
                   (cx + dx * 0.3 - mx, cy + dy * 0.3 - my),
                   (cx + dx, cy + dy), max(5.0, size * 0.16), (66, 36, 22))

    def paw(self, cx, cy, size, color):
        self.ellipse(cx, cy + size * 0.22, size * 0.62, size * 0.48, color)
        for ox, oy in ((-0.72, -0.34), (-0.26, -0.58),
                       (0.26, -0.58), (0.72, -0.34)):
            self.ellipse(cx + ox * size, cy + oy * size,
                         size * 0.24, size * 0.31, color)


def draw_background(c):
    c.gradient(0, 1660, WALL_TOP, WALL_BOT)
    c.rect(0, 1660, W, H - 1660, WOOD)

    # Arched window with late-afternoon light, back right.
    c.rrect(1406, 132, 548, 900, 274, INK)
    c.rrect(1432, 158, 496, 848, 248, WOOD_DARK)
    c.rrect(1462, 188, 436, 788, 218, SKY)
    c.circle(1760, 430, 104, (255, 226, 158))
    c.circle(1760, 430, 78, (255, 240, 190))
    c.ellipse(1588, 392, 118, 42, (255, 240, 214))
    c.ellipse(1670, 368, 96, 38, (255, 240, 214))
    c.poly([(1462, 976), (1462, 820), (1620, 724), (1780, 812),
            (1898, 760), (1898, 976)], (196, 150, 104))
    c.poly([(1462, 976), (1462, 892), (1660, 806), (1898, 900),
            (1898, 976)], (150, 118, 82))
    c.line(1680, 196, 1680, 976, 22, WOOD_DARK)
    c.line(1466, 600, 1894, 600, 22, WOOD_DARK)
    c.rrect(1380, 1006, 600, 44, 18, WOOD)
    c.rrect(1380, 1006, 600, 16, 8, WOOD_LIGHT)
    # Little plant on the sill.
    c.poly([(1518, 1006), (1540, 928), (1648, 928), (1670, 1006)], RUST)
    for cx, cy, rx, ry, ang in ((1552, 888, 66, 30, -42),
                                (1600, 862, 74, 32, -8),
                                (1648, 892, 62, 28, 38)):
        c.rot_ellipse(cx, cy, rx, ry, ang, LEAF)
    c.rot_ellipse(1600, 884, 58, 24, -18, LEAF_DARK)

    # Menu board, top left: chalk lines only, no readable text.
    c.rrect(72, 96, 590, 392, 34, INK)
    c.rrect(92, 116, 550, 352, 26, (43, 74, 70))
    c.line(150, 184, 430, 184, 17, CREAM)
    c.circle(548, 184, 34, CREAM)
    c.paw(548, 190, 26, (43, 74, 70))
    for row, lengths in enumerate(((300, 150), (240, 190), (330, 120))):
        y = 268 + row * 72
        c.line(150, y, 150 + lengths[0], y, 13, (226, 218, 190))
        c.line(590 - lengths[1], y, 590, y, 13, (226, 218, 190))

    # Shelf of cups and jars under the menu board.
    c.rrect(72, 612, 540, 34, 14, WOOD_DARK)
    c.rrect(72, 612, 540, 13, 6, WOOD_LIGHT)
    for x, col in ((120, TEAL_LIGHT), (238, RUST), (356, (222, 164, 84))):
        c.rrect(x, 522, 92, 92, 16, INK)
        c.rrect(x + 8, 530, 76, 76, 12, col)
        c.arc(x + 96, 568, 30, 34, -80, 80, 13, INK)
        c.rect(x + 8, 530, 76, 15, CREAM)
    c.rrect(492, 472, 96, 142, 18, INK)
    c.rrect(502, 482, 76, 122, 13, (238, 220, 188))
    c.rect(502, 540, 76, 64, (122, 72, 40))
    c.rrect(486, 448, 108, 34, 14, WOOD)

    # Pendant lamp in the gap between the barista and the window.
    c.line(1292, 0, 1292, 218, 12, INK)
    c.ellipse_alpha(1292, 392, 230, 210, (255, 214, 140), 0.28)
    c.poly([(1178, 352), (1232, 220), (1352, 220), (1406, 352)], TEAL_DARK)
    c.poly([(1178, 352), (1406, 352), (1386, 382), (1198, 382)], TEAL)
    c.circle(1292, 396, 42, (255, 226, 150))
    c.circle(1278, 384, 14, (255, 248, 220))

    # Wall trim and soft floor of the counter scene.
    c.rect(0, 1628, W, 34, WOOD_DARK)
    c.rect(0, 1628, W, 10, WOOD_LIGHT)


def draw_table(c):
    # Counter top, then its planked front.
    c.poly([(0, 1662), (W, 1662), (W, 1808), (0, 1808)], WOOD_LIGHT)
    c.rect(0, 1808, W, H - 1808, WOOD)
    for x in range(120, W, 256):
        c.line(x, 1822, x - 34, H, 9, WOOD_DARK)
    c.line(0, 1808, W, 1808, 12, WOOD_DARK)
    for y, x0, x1 in ((1712, 90, 620), (1762, 1180, 1980), (1732, 700, 1040)):
        c.line(x0, y, x1, y, 8, (204, 146, 92))
    c.ellipse_alpha(1510, 1872, 520, 92, (70, 38, 22), 0.30)
    c.ellipse_alpha(470, 1818, 430, 70, (70, 38, 22), 0.22)


def draw_shiba(c):
    # Curled tail peeking out on the left.
    c.ellipse(306, 1306, 196, 248, INK)
    c.ellipse(306, 1306, 182, 234, SHIBA)
    c.ellipse(336, 1324, 118, 158, SHIBA_LIGHT)
    c.arc(330, 1300, 92, 122, -40, 250, 34, FUR_CREAM)
    c.arc(330, 1300, 56, 78, 30, 300, 24, SHIBA_DARK)

    # Ears behind the head.
    for pts, inner in (
            ([(408, 560), (500, 166), (792, 414)],
             [(492, 486), (538, 276), (684, 420)]),
            ([(782, 402), (1084, 154), (1146, 566)],
             [(884, 400), (1042, 268), (1066, 486)])):
        c.poly(pts, INK)
        shrunk = [(x + (770 - x) * 0.045, y + (760 - y) * 0.045)
                  for x, y in pts]
        c.poly(shrunk, SHIBA)
        c.poly(inner, FUR_CREAM)
        c.poly([(x + (770 - x) * 0.16, y + (700 - y) * 0.16)
                for x, y in inner], (244, 178, 150))

    # Torso: shirt first, then the apron over it.
    torso = [(438, 1108), (1106, 1108), (1236, 1760), (316, 1760)]
    c.poly(torso, INK)
    c.poly([(456, 1124), (1088, 1124), (1212, 1746), (340, 1746)], PAPER)
    c.poly([(612, 1108), (772, 1288), (932, 1108)], FUR_CREAM)
    c.line(612, 1112, 772, 1288, 15, INK)
    c.line(932, 1112, 772, 1288, 15, INK)
    apron = [(548, 1172), (1004, 1172), (1128, 1760), (430, 1760)]
    c.poly(apron, INK)
    c.poly([(566, 1190), (986, 1190), (1106, 1746), (452, 1746)], TEAL)
    c.poly([(566, 1190), (986, 1190), (1006, 1400), (548, 1400)], TEAL_LIGHT)
    c.line(596, 1182, 668, 1046, 34, TEAL_DARK)
    c.line(958, 1182, 886, 1046, 34, TEAL_DARK)
    # Apron pocket with stitching.
    c.rrect(640, 1436, 300, 218, 30, TEAL_DARK)
    c.rrect(658, 1454, 264, 182, 24, TEAL)
    for x in range(678, 910, 42):
        c.line(x, 1476, x + 22, 1476, 8, CREAM)
    c.bean(790, 1568, 44, -24)
    # Paw name tag on the bib, clear of the reaching arm.
    c.circle(624, 1252, 56, INK)
    c.circle(624, 1252, 46, CREAM)
    c.paw(624, 1258, 30, TEAL)

    # Head.
    c.ellipse(772, 762, 464, 414, INK)
    c.ellipse(772, 762, 450, 400, SHIBA)
    c.ellipse(772, 700, 408, 330, SHIBA_LIGHT)
    c.ellipse(772, 650, 360, 272, SHIBA)
    # Cream cheeks and muzzle (urajiro markings).
    c.ellipse(540, 900, 220, 190, FUR_CREAM)
    c.ellipse(1004, 900, 220, 190, FUR_CREAM)
    c.ellipse(772, 946, 306, 218, FUR_CREAM)
    c.poly([(352, 820), (452, 900), (356, 982), (430, 1046), (470, 900)],
           FUR_CREAM)
    c.poly([(1192, 820), (1092, 900), (1188, 982), (1114, 1046),
            (1074, 900)], FUR_CREAM)

    # Rust bandana across the forehead, knotted at the side.
    band = []
    for i in range(25):
        t = i / 24.0
        ang = math.radians(192 + 156 * t)
        band.append((772 + 452 * math.cos(ang), 762 + 402 * math.sin(ang)))
    for i in range(24, -1, -1):
        t = i / 24.0
        ang = math.radians(192 + 156 * t)
        band.append((772 + 452 * math.cos(ang),
                     762 + 402 * math.sin(ang) + 128))
    c.poly(band, INK)
    band_in = [(x + (772 - x) * 0.02, y + 10) for x, y in band]
    c.poly(band_in, RUST)
    for x, y in ((486, 548), (626, 462), (786, 432), (946, 462),
                 (1082, 548), (706, 512), (868, 512)):
        c.circle(x, y, 16, (250, 220, 190))
    c.circle(1206, 700, 58, INK)
    c.circle(1206, 700, 46, RUST)
    c.poly([(1228, 736), (1330, 850), (1246, 884), (1196, 786)], INK)
    c.poly([(1228, 748), (1306, 842), (1248, 864), (1206, 786)], RUST)
    # One stray coffee bean stuck to the bandana.
    c.bean(1018, 548, 40, 28)

    # Cream brow spots, then serious angled brows over them.
    c.rot_ellipse(604, 700, 92, 44, -14, FUR_CREAM)
    c.rot_ellipse(940, 700, 92, 44, 14, FUR_CREAM)
    c.line(516, 676, 688, 724, 30, INK)
    c.line(1028, 676, 856, 724, 30, INK)

    # Eyes locked onto the pour, pupils pulled right and down.
    for cx in (604, 940):
        c.ellipse(cx, 792, 58, 70, (255, 255, 255))
        c.ellipse(cx + 16, 806, 44, 56, INK)
        c.circle(cx + 32, 828, 15, (255, 255, 255))
        c.circle(cx + 2, 778, 8, (255, 255, 255))
    # Upper lids squeezed in concentration.
    c.arc(604, 786, 62, 70, 190, 340, 20, SHIBA_DARK)
    c.arc(940, 786, 62, 70, 200, 350, 20, SHIBA_DARK)

    # Nose, mouth, and the little tongue of concentration.
    c.ellipse(772, 902, 76, 54, INK)
    c.ellipse(744, 884, 24, 14, (150, 120, 110))
    c.line(772, 952, 772, 992, 13, INK)
    c.curve((772, 992), (716, 1036), (660, 1030), (632, 992),
            15, INK)
    c.curve((772, 992), (828, 1040), (896, 1036), (924, 996),
            15, INK)
    c.rot_ellipse(884, 1052, 52, 84, 24, INK)
    c.rot_ellipse(884, 1050, 42, 74, 24, PINK)
    c.line(868, 1006, 896, 1088, 9, (216, 104, 118))

    # Blush and one bead of effort.
    c.ellipse_alpha(500, 966, 92, 52, BLUSH, 0.55)
    c.ellipse_alpha(1044, 966, 92, 52, BLUSH, 0.55)
    c.poly([(1286, 540), (1332, 630), (1244, 630)], INK)
    c.ellipse(1288, 642, 46, 52, INK)
    c.poly([(1286, 566), (1318, 630), (1258, 630)], (158, 214, 238))
    c.ellipse(1288, 640, 36, 42, (158, 214, 238))
    c.circle(1274, 630, 10, (240, 252, 255))


def draw_pitcher_and_cup(c):
    # Arms reaching from the apron to the pitcher.
    c.line(520, 1336, 1032, 1196, 152, INK)
    c.line(520, 1336, 1032, 1196, 128, SHIBA)
    c.line(1010, 1406, 1226, 1336, 152, INK)
    c.line(1010, 1406, 1226, 1336, 128, SHIBA)

    # Saucer first, so the cup sits on it rather than behind it.
    c.ellipse(1500, 1836, 452, 78, INK)
    c.ellipse(1500, 1830, 438, 70, PAPER)
    c.ellipse(1500, 1830, 306, 44, (226, 232, 228))

    # Cup handle behind the cup body.
    c.arc(1846, 1596, 124, 168, -72, 76, 72, INK)
    c.arc(1846, 1596, 124, 168, -72, 76, 48, PAPER)

    # Ceramic cup body with a teal band and paw motif.
    body = [(1176, 1428), (1824, 1428), (1782, 1716), (1692, 1812),
            (1308, 1812), (1218, 1716)]
    c.poly(body, INK)
    c.poly([(1198, 1444), (1802, 1444), (1762, 1708), (1678, 1792),
            (1322, 1792), (1238, 1708)], PAPER)
    c.poly([(1232, 1588), (1768, 1588), (1752, 1684), (1248, 1684)],
           TEAL_LIGHT)
    c.poly([(1232, 1588), (1768, 1588), (1762, 1624), (1238, 1624)], TEAL)
    c.paw(1500, 1648, 52, CREAM)
    c.ellipse_alpha(1340, 1560, 50, 112, (214, 226, 224), 0.65)

    # Rim, crema ring, and the espresso surface seen from above.
    c.ellipse(1500, 1428, 356, 156, INK)
    c.ellipse(1500, 1428, 342, 144, PAPER)
    c.ellipse(1500, 1428, 312, 126, CREMA)
    c.ellipse(1500, 1428, 294, 116, COFFEE)

    # Latte art: separated rosetta leaves and one heart, right of the
    # milk stream so the pour never covers the pattern.
    art_x = 1592
    c.curve((art_x, 1346), (art_x - 7, 1402), (art_x + 7, 1454),
            (art_x, 1496), 18, MILK)
    rows = ((1368, 92), (1408, 114), (1448, 102))
    for y, reach in rows:
        c.rot_ellipse(art_x - reach * 0.56, y, reach * 0.52, 23, 34, MILK)
        c.rot_ellipse(art_x + reach * 0.56, y, reach * 0.52, 23, -34, MILK)
    c.heart(art_x, 1344, 54, MILK)
    c.heart(art_x, 1510, 68, MILK)
    c.circle(1348, 1372, 14, MILK)
    c.circle(1746, 1492, 13, MILK)

    # Stainless milk pitcher, tilted toward the cup.
    c.arc(1058, 1150, 104, 128, 96, 268, 58, INK)
    c.arc(1058, 1150, 104, 128, 96, 268, 34, METAL_DARK)
    jug = [(1052, 1006), (1328, 1052), (1442, 1178), (1352, 1252),
           (1304, 1352), (1096, 1326), (1036, 1150)]
    c.poly(jug, INK)
    c.poly([(1070, 1024), (1322, 1068), (1412, 1174), (1338, 1236),
            (1292, 1332), (1112, 1308), (1056, 1150)], METAL)
    c.poly([(1070, 1024), (1180, 1042), (1160, 1318), (1112, 1308),
            (1056, 1150)], METAL_LIGHT)
    c.poly([(1268, 1060), (1322, 1068), (1412, 1174), (1338, 1236),
            (1292, 1332), (1236, 1326)], METAL_DARK)
    c.poly([(1130, 1060), (1172, 1068), (1152, 1260), (1118, 1252)],
           (244, 248, 250))
    # Open rim with milk inside.
    c.rot_ellipse(1196, 1042, 148, 52, 10, INK)
    c.rot_ellipse(1196, 1040, 134, 42, 10, METAL_DARK)
    c.rot_ellipse(1202, 1044, 116, 32, 10, MILK)
    c.line(1052, 1006, 1328, 1052, 14, METAL_LIGHT)

    # Thin stream of milk arcing from the spout to the crema's edge.
    c.curve((1408, 1172), (1446, 1284), (1428, 1352), (1388, 1404),
            34, (196, 214, 220), taper=0.35)
    c.curve((1408, 1172), (1446, 1284), (1428, 1352), (1388, 1404),
            22, MILK, taper=0.35)
    c.ellipse(1388, 1408, 44, 17, MILK)
    c.circle(1362, 1384, 10, MILK)
    c.circle(1418, 1380, 8, MILK)

    # Cream paws gripping the pitcher: one on the side, one beneath.
    c.rot_ellipse(1046, 1196, 92, 116, -18, INK)
    c.rot_ellipse(1046, 1196, 80, 104, -18, FUR_CREAM)
    for x, y in ((1002, 1128), (1046, 1112), (1090, 1128)):
        c.line(x, y, x + 6, y + 44, 11, INK)
    c.rot_ellipse(1240, 1346, 118, 72, -12, INK)
    c.rot_ellipse(1240, 1346, 106, 60, -12, FUR_CREAM)
    for x in (1176, 1224, 1272):
        c.line(x, 1304, x + 10, 1346, 11, INK)

    # Curling steam on the far side of the cup.
    for x, top in ((1728, 1088), (1852, 1140)):
        c.curve((x, 1330), (x - 62, 1246), (x + 62, 1176), (x - 18, top),
                30, (255, 252, 244), taper=0.45)


def draw_foreground(c):
    # Scattered beans and a spoon on the counter.
    for x, y, s, a in ((226, 1886, 46, 24), (330, 1948, 40, -32),
                       (880, 1906, 42, 12), (1968, 1902, 44, -18),
                       (1886, 1972, 38, 40), (104, 1976, 38, -8)):
        c.bean(x, y, s, a)
    c.line(742, 1968, 986, 1906, 30, INK)
    c.line(742, 1968, 986, 1906, 18, METAL)
    c.rot_ellipse(1032, 1896, 72, 40, -16, INK)
    c.rot_ellipse(1032, 1896, 60, 30, -16, METAL_LIGHT)
    # Small potted herb at the left edge of the counter.
    c.poly([(96, 1808), (122, 1696), (262, 1696), (288, 1808)], INK)
    c.poly([(112, 1796), (134, 1710), (250, 1710), (272, 1796)], RUST)
    for cx, cy, rx, ry, ang in ((138, 1648, 70, 30, -48),
                                (192, 1618, 78, 32, -6),
                                (248, 1652, 66, 28, 42)):
        c.rot_ellipse(cx, cy, rx, ry, ang, LEAF)
    c.rot_ellipse(192, 1644, 58, 24, -16, LEAF_DARK)
    # A slim warm frame line only; the scene itself fills the picture.
    c.rrect_outline(14, 14, W - 28, H - 28, 44, 10, WOOD_DARK)


def render():
    c = Canvas(W, H)
    c.fill(WALL_TOP)
    draw_background(c)
    draw_shiba(c)
    draw_table(c)
    draw_pitcher_and_cup(c)
    draw_foreground(c)
    return c


def downscale(c):
    """Box-downscale the 2048 canvas to 1024 RGB rows."""
    rows = []
    src = c.px
    stride = W * 3
    for y in range(OUT):
        row = bytearray(OUT * 3)
        top = (2 * y) * stride
        bot = top + stride
        for x in range(OUT):
            i = top + x * 6
            j = bot + x * 6
            o = x * 3
            row[o] = (src[i] + src[i + 3] + src[j] + src[j + 3] + 2) >> 2
            row[o + 1] = (src[i + 1] + src[i + 4] + src[j + 1]
                          + src[j + 4] + 2) >> 2
            row[o + 2] = (src[i + 2] + src[i + 5] + src[j + 2]
                          + src[j + 5] + 2) >> 2
        rows.append(bytes(row))
    return rows


def chunk(tag, data):
    body = tag + data
    return (struct.pack(">I", len(data)) + body
            + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))


def write_png(path, rows):
    raw = b"".join(b"\x00" + row for row in rows)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", OUT, OUT, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 6))
           + chunk(b"IEND", b""))
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    with open(path, "wb") as handle:
        handle.write(png)


def main(argv):
    path = argv[1] if len(argv) > 1 else "/output/entry.png"
    write_png(path, downscale(render()))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
