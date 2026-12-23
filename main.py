#!/usr/bin/env python3
"""Shiba Barista Latte Art Sprint.

A single original picture drawn with nothing but the Python standard
library: a focused Shiba Inu barista in an apron and neckerchief,
tilting a steel milk pitcher so a clear white stream lands in a wide
ceramic cup, where a paw-print latte-art pattern is forming.
Rendered at 2x and downsampled to a 1024x1024 PNG for clean edges.
"""

import math
import os
import struct
import zlib

SS = 2
SIZE = 1024
W = SIZE * SS
H = SIZE * SS
CANVAS = bytearray(W * H * 3)
_BLEND_TABLES = {}

# Warm cafe palette.
WALL_TOP = (38, 74, 72)
WALL_BOT = (84, 96, 70)
WOOD_TOP = (166, 106, 58)
WOOD_FRONT = (116, 70, 38)
WOOD_DARK = (84, 48, 26)
CREAM = (255, 243, 221)
PAPER = (250, 231, 199)
FUR = (219, 132, 45)
FUR_DARK = (176, 92, 28)
FUR_LIGHT = (238, 166, 76)
FUR_CREAM = (248, 227, 189)
INNER_EAR = (244, 183, 154)
INK = (43, 30, 24)
APRON = (31, 58, 77)
APRON_DARK = (22, 42, 58)
STRAP = (196, 144, 84)
SCARF = (201, 59, 50)
SCARF_DARK = (158, 40, 36)
SHIRT = (246, 238, 220)
STEEL = (183, 194, 201)
STEEL_DARK = (112, 128, 138)
STEEL_LIGHT = (232, 240, 244)
MILK = (255, 252, 244)
COFFEE = (107, 58, 31)
COFFEE_DARK = (76, 39, 20)
LATTE = (246, 220, 172)
CUP = (250, 240, 222)
CUP_BAND = (38, 110, 108)
GOLD = (244, 183, 84)
LEAF = (74, 128, 84)


def span(y, x0, x1, color, alpha=255):
    if y < 0 or y >= H:
        return
    x0 = max(0, int(x0))
    x1 = min(W - 1, int(x1))
    if x1 < x0:
        return
    base = (y * W + x0) * 3
    n = x1 - x0 + 1
    if alpha >= 255:
        CANVAS[base:base + n * 3] = bytes(color) * n
    else:
        # Blend via cached per-channel translation tables: same result
        # as per-pixel maths, but at C speed for the big soft glows.
        key = (color, alpha)
        tables = _BLEND_TABLES.get(key)
        if tables is None:
            inv = 255 - alpha
            tables = tuple(
                bytes((color[ch] * alpha + v * inv) // 255 for v in range(256))
                for ch in range(3)
            )
            _BLEND_TABLES[key] = tables
        seg = bytearray(CANVAS[base:base + n * 3])
        for ch in range(3):
            seg[ch::3] = seg[ch::3].translate(tables[ch])
        CANVAS[base:base + n * 3] = seg


def rect(x, y, w, h, color, alpha=255):
    x0, x1 = x * SS, (x + w) * SS
    for yy in range(int(y * SS), int((y + h) * SS)):
        span(yy, x0, x1, color, alpha)


def rrect(x, y, w, h, rad, color, alpha=255):
    for row in range(int(h * SS)):
        yy = y + row / SS
        dy = 0.0
        if yy < y + rad:
            dy = (y + rad) - yy
        elif yy > y + h - rad:
            dy = yy - (y + h - rad)
        inset = 0.0
        if dy > 0:
            inset = rad - math.sqrt(max(0.0, rad * rad - dy * dy))
        span(int(yy * SS), (x + inset) * SS, (x + w - inset) * SS, color, alpha)


def ellipse(cx, cy, rx, ry, color, alpha=255):
    rows = int(ry * SS)
    for i in range(-rows, rows + 1):
        t = i / (ry * SS) if ry else 0.0
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(max(0.0, 1.0 - t * t))
        span(int(cy * SS) + i, (cx - dx) * SS, (cx + dx) * SS, color, alpha)


def polygon(points, color, alpha=255):
    ys = [p[1] for p in points]
    y_start = int(min(ys) * SS)
    y_end = int(max(ys) * SS)
    n = len(points)
    for yy in range(y_start, y_end + 1):
        y = yy / SS
        nodes = []
        for i in range(n):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            span(yy, nodes[i] * SS, nodes[i + 1] * SS, color, alpha)


def stamp(cx, cy, r, color, alpha=255):
    ellipse(cx, cy, r, r, color, alpha)


def line(x1, y1, x2, y2, width, color, alpha=255):
    dist = math.hypot(x2 - x1, y2 - y1)
    steps = max(2, int(dist / max(1.0, width * 0.35)))
    for i in range(steps + 1):
        t = i / steps
        stamp(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, width / 2, color, alpha)


def bezier(p0, p1, p2, p3, width, color, alpha=255, width_end=None):
    if width_end is None:
        width_end = width
    steps = 90
    for i in range(steps + 1):
        t = i / steps
        u = 1 - t
        x = u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0]
        y = u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]
        stamp(x, y, (width + (width_end - width) * t) / 2, color, alpha)


def arc(cx, cy, rx, ry, start_deg, end_deg, width, color, alpha=255):
    steps = max(12, int(abs(end_deg - start_deg) / 3))
    for i in range(steps + 1):
        a = math.radians(start_deg + (end_deg - start_deg) * i / steps)
        stamp(cx + rx * math.cos(a), cy + ry * math.sin(a), width / 2, color, alpha)


def ellipse_outline(cx, cy, rx, ry, width, color, alpha=255):
    arc(cx, cy, rx, ry, 0, 360, width, color, alpha)


def glow(cx, cy, r, color, alpha):
    # Many faint layers so the light falloff has no visible banding.
    for i in range(26, 0, -1):
        ellipse(cx, cy, r * i / 26, r * i / 26, color, max(2, alpha // 16))


def draw_background():
    # Wall gradient.
    for row in range(H):
        t = row / H
        color = tuple(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t) for i in range(3))
        span(row, 0, W - 1, color)
    # Warm light wash behind the dog.
    glow(430, 400, 430, (255, 205, 130), 70)
    glow(800, 260, 260, (255, 190, 110), 55)
    # Soft bokeh dots.
    for cx, cy, r, a in [(90, 150, 34, 34), (650, 110, 26, 30), (945, 430, 40, 26),
                         (120, 470, 24, 24), (700, 650, 30, 18), (60, 650, 42, 20)]:
        ellipse(cx, cy, r, r, (255, 214, 150), a)
    # Menu board, top right.
    rrect(712, 74, 252, 196, 14, (52, 44, 38))
    rrect(726, 88, 224, 168, 10, (43, 58, 54))
    for i, wline in enumerate([150, 190, 120, 175]):
        rect(748, 118 + i * 34, wline, 9, PAPER, 150)
    # Little chalk cup on the board.
    line(874, 136, 922, 136, 6, PAPER, 190)
    line(874, 136, 882, 164, 6, PAPER, 190)
    line(922, 136, 914, 164, 6, PAPER, 190)
    line(882, 164, 914, 164, 6, PAPER, 190)
    arc(930, 150, 12, 13, -80, 80, 6, PAPER, 190)
    bezier((892, 124), (884, 110), (900, 104), (894, 90), 5, PAPER, 170)
    # Shelf with jars, top left.
    rect(56, 196, 250, 14, WOOD_DARK)
    rect(56, 210, 250, 6, (60, 36, 20))
    for jx, jw, jh, jc in [(76, 44, 64, (214, 164, 96)), (136, 38, 50, (150, 190, 180)),
                           (188, 48, 72, (226, 196, 140)), (250, 36, 46, (196, 120, 92))]:
        rrect(jx, 196 - jh, jw, jh, 8, jc, 235)
        rect(jx + 4, 196 - jh - 10, jw - 8, 12, WOOD_DARK)
        ellipse(jx + jw / 2, 196 - jh / 2, jw * 0.3, jh * 0.26, (255, 244, 214), 90)
    # Hanging plant at the shelf end.
    ellipse(322, 168, 30, 24, LEAF)
    for dx, dy in [(-24, 30), (-6, 44), (14, 36), (28, 22)]:
        line(322, 182, 322 + dx, 182 + dy, 7, LEAF)
        ellipse(322 + dx, 186 + dy, 11, 8, (92, 150, 96))
    # Pendant lamps.
    for lx, ly in [(150, 300), (612, 168)]:
        line(lx, 0, lx, ly - 46, 5, (30, 28, 26))
        glow(lx, ly + 26, 105, (255, 196, 110), 80)
        polygon([(lx - 52, ly), (lx + 52, ly), (lx + 26, ly - 48), (lx - 26, ly - 48)], (35, 52, 58))
        ellipse(lx, ly + 4, 52, 12, (255, 214, 140))
        ellipse(lx, ly + 12, 20, 16, (255, 232, 180))


def draw_tail():
    # Curled Shiba tail peeking out on the left, tight and high.
    arc(162, 598, 54, 64, -80, 255, 50, FUR_DARK)
    arc(162, 598, 54, 64, -80, 255, 38, FUR)
    arc(162, 598, 32, 40, -60, 240, 24, FUR_LIGHT)
    # Cream underside filling the curl, with a spiral seam.
    ellipse(164, 592, 29, 35, FUR_CREAM)
    arc(164, 592, 29, 35, -70, 210, 7, FUR_DARK, 150)
    ellipse(184, 546, 27, 22, FUR_CREAM)


def draw_body():
    # Shirt torso behind the counter.
    polygon([(238, 540), (560, 520), (622, 800), (196, 800)], SHIRT)
    ellipse(405, 560, 190, 90, SHIRT)
    # Shirt stripes peeking at the sides.
    for sx in (232, 262, 552, 582):
        line(sx, 580, sx - 8, 790, 12, CUP_BAND, 170)
    # Apron bib and skirt.
    polygon([(302, 548), (512, 548), (560, 800), (256, 800)], APRON)
    polygon([(302, 548), (512, 548), (522, 640), (292, 640)], APRON_DARK, 120)
    # Apron neck strap and waist ties.
    line(322, 552, 368, 478, 17, STRAP)
    line(492, 552, 452, 478, 17, STRAP)
    line(268, 668, 552, 668, 15, STRAP)
    ellipse(330, 560, 11, 11, GOLD)
    ellipse(486, 560, 11, 11, GOLD)
    # Stitched pocket with a pen and a spoon, kept above the counter line.
    rrect(352, 680, 128, 56, 12, APRON_DARK)
    rrect(360, 687, 112, 42, 10, APRON)
    line(372, 696, 460, 696, 5, STRAP, 200)
    line(398, 700, 398, 726, 7, SCARF)
    ellipse(438, 706, 12, 15, STEEL_LIGHT)
    line(438, 718, 438, 730, 7, STEEL)
    # Name tag with a tiny paw print instead of text.
    rrect(452, 588, 76, 46, 9, CREAM)
    ellipse(490, 618, 13, 10, FUR_DARK)
    for dx, dy in [(-17, -12), (-6, -17), (6, -17), (17, -12)]:
        ellipse(490 + dx, 612 + dy, 6, 8, FUR_DARK)


def draw_head():
    # Pointed ears first, behind the skull.
    polygon([(228, 258), (252, 66), (398, 168)], FUR_DARK)
    polygon([(242, 238), (264, 96), (374, 172)], FUR)
    polygon([(266, 216), (282, 128), (344, 176)], INNER_EAR)
    polygon([(462, 172), (592, 58), (618, 252)], FUR_DARK)
    polygon([(480, 176), (584, 88), (598, 232)], FUR)
    polygon([(502, 182), (570, 116), (578, 214)], INNER_EAR)
    # Skull with a darker rim for definition.
    ellipse(416, 344, 216, 192, FUR_DARK)
    ellipse(412, 338, 210, 186, FUR)
    ellipse(392, 282, 168, 118, FUR_LIGHT, 150)
    # Cheek fluff spikes.
    polygon([(214, 380), (168, 452), (238, 452)], FUR)
    polygon([(232, 452), (196, 522), (282, 500)], FUR)
    polygon([(606, 372), (652, 438), (582, 452)], FUR)
    # Cream cheeks and muzzle, shifted right: a three-quarter face
    # turned toward the cup.
    ellipse(452, 446, 158, 108, FUR_CREAM)
    ellipse(344, 452, 96, 82, FUR_CREAM)
    ellipse(520, 428, 104, 78, (252, 238, 206))
    # Soft orange shading where the forehead meets the muzzle.
    ellipse(468, 372, 62, 34, FUR, 42)
    # Brow spots, the classic Shiba markings.
    ellipse(322, 286, 42, 20, FUR_CREAM)
    ellipse(508, 280, 42, 20, FUR_CREAM)
    # Determined brows slanting down toward the middle.
    line(272, 306, 364, 330, 17, FUR_DARK)
    line(556, 300, 462, 326, 17, FUR_DARK)
    # Focused eyes, pupils locked down-right on the pour.
    for ex, ey in [(326, 356), (502, 350)]:
        ellipse(ex, ey, 30, 34, INK)
        ellipse(ex + 11, ey + 9, 15, 18, (74, 44, 28))
        ellipse(ex + 13, ey - 8, 9, 11, (255, 255, 255))
        ellipse(ex - 8, ey + 14, 5, 6, (255, 255, 255), 200)
        arc(ex, ey - 4, 34, 36, 195, 345, 9, INK)
    # Nose and a small, serious mouth with a tongue tip of effort.
    ellipse(556, 442, 40, 29, INK)
    ellipse(542, 432, 15, 9, (120, 104, 96))
    line(556, 470, 556, 492, 8, INK)
    arc(532, 486, 26, 18, 15, 150, 8, INK)
    arc(580, 486, 26, 18, 30, 165, 8, INK)
    ellipse(540, 514, 16, 23, (240, 138, 150))
    line(540, 496, 540, 530, 5, (205, 96, 112))
    # Blush and one bead of concentration sweat.
    ellipse(286, 448, 34, 18, (240, 150, 120), 120)
    polygon([(648, 268), (626, 312), (670, 312)], (150, 205, 235))
    ellipse(648, 314, 22, 20, (150, 205, 235))
    ellipse(640, 306, 7, 9, (235, 248, 255))


def draw_neckerchief():
    polygon([(318, 500), (512, 500), (416, 612)], SCARF)
    polygon([(318, 500), (512, 500), (470, 556), (360, 556)], SCARF_DARK, 110)
    ellipse(416, 512, 30, 24, SCARF_DARK)
    ellipse(416, 506, 20, 15, SCARF)
    for dx, dy in [(-52, 34), (0, 58), (52, 34), (-26, 78), (28, 78)]:
        ellipse(416 + dx, 512 + dy, 7, 7, CREAM, 220)


def draw_counter():
    # Counter top plane, then the wooden front.
    polygon([(0, 742), (1024, 742), (1024, 806), (0, 806)], WOOD_TOP)
    rect(0, 742, 1024, 10, (198, 138, 82))
    rect(0, 806, 1024, 218, WOOD_FRONT)
    for px in range(64, 1024, 128):
        line(px, 812, px, 1024, 6, WOOD_DARK, 160)
    line(0, 806, 1024, 806, 8, WOOD_DARK)
    # Wood grain streaks on the top.
    for gy, gx, gl in [(764, 60, 220), (784, 380, 260), (766, 700, 200), (790, 90, 150)]:
        line(gx, gy, gx + gl, gy, 5, (140, 86, 44), 130)


def draw_left_arm():
    # Sleeve down to a paw planted on the counter.
    line(282, 596, 226, 716, 74, CUP_BAND)
    line(282, 596, 226, 716, 74, (30, 88, 86), 90)
    line(254, 646, 226, 704, 54, SHIRT)
    ellipse(214, 748, 50, 31, FUR)
    ellipse(214, 755, 42, 24, FUR_LIGHT)
    ellipse(214, 760, 24, 13, FUR_CREAM)
    for tx in (182, 210, 238):
        line(tx, 740, tx, 764, 6, FUR_DARK)


def draw_cup():
    # Saucer.
    ellipse(788, 892, 212, 40, (214, 196, 168))
    ellipse(788, 884, 196, 36, CREAM)
    ellipse(788, 884, 120, 22, (226, 210, 184))
    # Handle behind the body of the cup.
    arc(946, 792, 62, 66, -78, 82, 34, CUP)
    arc(946, 792, 62, 66, -78, 82, 20, (238, 224, 198))
    # Wide ceramic body.
    polygon([(622, 716), (954, 716), (918, 878), (658, 878)], CUP)
    ellipse(788, 878, 130, 26, CUP)
    polygon([(622, 716), (700, 716), (682, 878), (658, 878)], (255, 250, 238))
    polygon([(880, 716), (954, 716), (918, 878), (868, 878)], (232, 214, 186))
    # Teal band and a small paw emblem on the cup.
    polygon([(640, 792), (936, 792), (928, 838), (648, 838)], CUP_BAND)
    ellipse(788, 824, 22, 13, CREAM)
    for dx, dy in [(-32, -16), (-11, -20), (11, -20), (32, -16)]:
        ellipse(788 + dx, 820 + dy, 10, 9, CREAM)
    # Rim and coffee surface.
    ellipse(788, 716, 170, 48, (255, 252, 244))
    ellipse(788, 716, 156, 41, COFFEE_DARK)
    ellipse(788, 714, 148, 38, COFFEE)
    ellipse(730, 700, 74, 18, (140, 84, 44), 150)
    # Paw-print latte art, flattened by the surface perspective.
    # Toes stay separate so the print reads at thumbnail size.
    ellipse(788, 738, 40, 13, LATTE)
    ellipse(788, 736, 32, 10, (252, 236, 196))
    for dx, dy, rx, ry in [(-56, -10, 16, 9), (-20, -20, 17, 10),
                           (20, -20, 17, 10), (56, -10, 16, 9)]:
        ellipse(788 + dx, 730 + dy, rx, ry, LATTE)
        ellipse(788 + dx, 729 + dy, rx - 5, ry - 3, (252, 236, 196))


def draw_pitcher_and_stream():
    # Milk stream first so the spout overlaps its start.
    bezier((820, 486), (812, 560), (800, 630), (796, 692), 17, (214, 226, 232), 160, width_end=11)
    bezier((820, 486), (812, 560), (800, 630), (796, 692), 11, MILK, 255, width_end=7)
    # Ripple where the stream lands, just above the paw print.
    ellipse_outline(796, 694, 28, 8, 5, LATTE, 220)
    ellipse_outline(796, 694, 46, 12, 4, LATTE, 140)
    # Right sleeve reaching out, paw gripping the handle.
    line(548, 606, 640, 540, 78, CUP_BAND)
    line(584, 580, 646, 534, 80, SHIRT)
    # Pitcher handle.
    bezier((676, 470), (612, 486), (606, 566), (676, 584), 24, STEEL_DARK)
    bezier((676, 470), (612, 486), (606, 566), (676, 584), 13, STEEL)
    # Tilted steel body.
    polygon([(664, 452), (806, 424), (788, 584), (686, 602)], STEEL)
    polygon([(664, 452), (716, 442), (712, 598), (686, 602)], STEEL_LIGHT)
    polygon([(756, 432), (806, 424), (788, 584), (744, 590)], STEEL_DARK, 150)
    ellipse(736, 594, 52, 14, STEEL_DARK)
    # Spout pinched toward the cup.
    polygon([(786, 424), (838, 462), (822, 492), (788, 470)], STEEL)
    polygon([(786, 424), (838, 462), (812, 462), (788, 444)], STEEL_LIGHT)
    # Opening with milk inside.
    ellipse(736, 438, 74, 21, STEEL_DARK)
    ellipse(736, 437, 64, 16, MILK)
    ellipse(714, 433, 30, 8, (255, 255, 255))
    # Measurement ticks and a shine streak.
    for i in range(3):
        line(716, 500 + i * 26, 742, 496 + i * 26, 5, STEEL_DARK, 170)
    line(694, 478, 700, 566, 12, (255, 255, 255), 170)
    # Paw wrapped over the handle.
    ellipse(648, 536, 44, 38, FUR)
    ellipse(640, 526, 34, 28, FUR_LIGHT)
    for tx, ty in [(620, 508), (614, 538), (622, 566)]:
        ellipse(tx, ty, 16, 14, FUR)
        line(tx - 8, ty - 8, tx + 6, ty + 8, 5, FUR_DARK)


def draw_counter_props():
    # Stopwatch on the counter top: the sprint is timed, very seriously.
    ellipse(104, 782, 40, 40, STEEL_DARK)
    ellipse(104, 782, 33, 33, CREAM)
    rect(93, 732, 22, 14, STEEL_DARK)
    line(104, 782, 104, 758, 6, INK)
    line(104, 782, 122, 792, 6, SCARF)
    ellipse(104, 782, 7, 7, INK)
    for a in range(0, 360, 30):
        rad = math.radians(a)
        line(104 + 25 * math.cos(rad), 782 + 25 * math.sin(rad),
             104 + 30 * math.cos(rad), 782 + 30 * math.sin(rad), 4, INK, 170)
    # Scattered coffee beans on the counter top.
    for bx, by, ang in [(330, 772, 24), (390, 790, -18), (462, 768, 40),
                        (528, 788, 12), (300, 792, -30), (580, 766, 55)]:
        ellipse(bx, by, 21, 14, COFFEE_DARK)
        ellipse(bx - 4, by - 4, 13, 8, (122, 72, 40))
        rad = math.radians(ang)
        line(bx - 14 * math.cos(rad), by - 14 * math.sin(rad),
             bx + 14 * math.cos(rad), by + 14 * math.sin(rad), 4, (52, 30, 16))
    # Gentle steam curls clear of the milk stream.
    bezier((668, 676), (646, 632), (686, 606), (664, 560), 9, (255, 250, 238), 110, width_end=6)
    bezier((902, 672), (926, 628), (886, 600), (908, 556), 9, (255, 250, 238), 100, width_end=6)


def render():
    draw_background()
    draw_tail()
    draw_body()
    draw_head()
    draw_neckerchief()
    draw_counter()
    draw_left_arm()
    draw_cup()
    draw_pitcher_and_stream()
    draw_counter_props()


def downsample():
    out = bytearray(SIZE * SIZE * 3)
    for y in range(SIZE):
        row0 = (2 * y) * W * 3
        row1 = (2 * y + 1) * W * 3
        base = y * SIZE * 3
        for x in range(SIZE):
            i0 = row0 + 6 * x
            i1 = row1 + 6 * x
            o = base + 3 * x
            out[o] = (CANVAS[i0] + CANVAS[i0 + 3] + CANVAS[i1] + CANVAS[i1 + 3]) // 4
            out[o + 1] = (CANVAS[i0 + 1] + CANVAS[i0 + 4] + CANVAS[i1 + 1] + CANVAS[i1 + 4]) // 4
            out[o + 2] = (CANVAS[i0 + 2] + CANVAS[i0 + 5] + CANVAS[i1 + 2] + CANVAS[i1 + 5]) // 4
    return out


def chunk(tag, data):
    return (struct.pack(">I", len(data)) + tag + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))


def write_png(path, pixels):
    raw = bytearray()
    stride = SIZE * 3
    for y in range(SIZE):
        raw.append(0)
        raw += pixels[y * stride:(y + 1) * stride]
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    render()
    pixels = downsample()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"), pixels)


if __name__ == "__main__":
    main()
