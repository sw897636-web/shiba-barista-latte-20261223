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
    # Small curled Shiba tail tucked at the left hip: a tight spiral
    # ring with the cream tip curling into the middle, kept well
    # clear of the sleeve so it reads as a tail, not a prop.
    arc(208, 618, 38, 46, -70, 250, 34, FUR_DARK)
    arc(208, 618, 38, 46, -70, 250, 24, FUR)
    arc(210, 614, 20, 26, -50, 235, 15, FUR_LIGHT)
    ellipse(212, 612, 13, 17, FUR_CREAM)
    # Cream tip sweeping over the top of the curl.
    bezier((244, 586), (228, 562), (194, 562), (184, 588), 17, FUR_CREAM)
    bezier((244, 586), (228, 562), (194, 562), (184, 588), 7, FUR_LIGHT, 160)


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
    # Brows pulled down toward the middle: a slight frown of
    # concentration over the pour, not a look at the viewer.
    line(274, 304, 364, 332, 15, FUR_DARK)
    line(554, 298, 464, 330, 15, FUR_DARK)
    # Eyes locked down-right on the cup: pupils pushed well into
    # the lower-right of each eye, upper lids lowered over the
    # whites so the half-squint of focus reads at thumbnail size.
    for ex, ey in [(326, 356), (502, 350)]:
        ellipse(ex, ey, 31, 35, (255, 250, 240))
        ellipse(ex + 16, ey + 15, 19, 22, (96, 54, 30))
        ellipse(ex + 18, ey + 17, 11, 14, INK)
        ellipse(ex + 23, ey + 8, 5, 7, (255, 255, 255))
        ellipse(ex + 12, ey + 24, 4, 5, (255, 255, 255), 210)
        # Lowered upper eyelid in fur colour, then its dark edge.
        ellipse(ex, ey - 30, 33, 17, FUR)
        arc(ex, ey - 6, 33, 34, 195, 345, 11, INK)
    # Nose and a small closed mouth, just a tongue tip peeking out.
    ellipse(556, 442, 40, 29, INK)
    ellipse(542, 432, 15, 9, (120, 104, 96))
    line(556, 470, 556, 490, 8, INK)
    arc(534, 484, 24, 16, 15, 150, 8, INK)
    arc(578, 484, 24, 16, 30, 165, 8, INK)
    ellipse(546, 503, 9, 11, (240, 138, 150))
    # A soft blush only; no sweat, this pour is under control.
    ellipse(286, 448, 34, 18, (240, 150, 120), 110)


def draw_neckerchief():
    # Shirt collar points peeking out either side of the scarf,
    # above the apron bib, so the uniform layers read in order.
    polygon([(288, 492), (356, 506), (322, 572), (278, 538)], SHIRT)
    polygon([(542, 492), (474, 506), (508, 572), (552, 538)], SHIRT)
    line(292, 500, 324, 562, 6, CUP_BAND, 180)
    line(538, 500, 506, 562, 6, CUP_BAND, 180)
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
    # Sleeve down to a paw pressed flat on the counter top: wide
    # and low, toes splayed along the front edge with dark seams
    # and tiny cream toe tips, so it reads as a paw from above.
    line(282, 596, 234, 700, 74, CUP_BAND)
    line(282, 596, 234, 700, 74, (30, 88, 86), 90)
    line(256, 642, 230, 716, 54, SHIRT)
    # Cream foreleg running straight into the paw, then the paw
    # itself flat on the counter with its pads facing the viewer:
    # four toe pads in an arc over one big pad.
    line(228, 700, 218, 738, 46, FUR_CREAM)
    # No orange disc under this paw: it lies flat straight on the
    # wooden counter, only a soft shadow beneath the cream pads
    # that face the viewer.
    ellipse(216, 760, 54, 18, (90, 50, 25), 90)
    for tx, ty in [(176, 738), (202, 730), (230, 730), (254, 738)]:
        ellipse(tx, ty, 13, 15, FUR_CREAM)
    ellipse(216, 760, 26, 15, FUR_CREAM)
    for tx in (189, 216, 242):
        line(tx, 724, tx, 744, 5, WOOD_DARK)


def draw_cup():
    # Saucer, a touch smaller than before so the dog stays the hero.
    ellipse(788, 888, 190, 36, (214, 196, 168))
    ellipse(788, 881, 176, 32, CREAM)
    ellipse(788, 881, 108, 20, (226, 210, 184))
    # Handle behind the body of the cup.
    arc(932, 790, 56, 60, -78, 82, 31, CUP)
    arc(932, 790, 56, 60, -78, 82, 18, (238, 224, 198))
    # Wide ceramic body.
    polygon([(638, 724), (938, 724), (906, 870), (670, 870)], CUP)
    ellipse(788, 870, 118, 23, CUP)
    polygon([(638, 724), (708, 724), (692, 870), (670, 870)], (255, 250, 238))
    polygon([(872, 724), (938, 724), (906, 870), (858, 870)], (232, 214, 186))
    # Teal band and a small paw emblem on the cup.
    polygon([(654, 792), (922, 792), (915, 834), (661, 834)], CUP_BAND)
    ellipse(788, 822, 20, 12, CREAM)
    for dx, dy in [(-29, -14), (-10, -18), (10, -18), (29, -14)]:
        ellipse(788 + dx, 818 + dy, 9, 8, CREAM)
    # Rim and coffee surface.
    ellipse(788, 724, 153, 43, (255, 252, 244))
    ellipse(788, 724, 140, 37, COFFEE_DARK)
    ellipse(788, 722, 133, 34, COFFEE)
    ellipse(736, 708, 62, 14, (140, 84, 44), 130)
    # Paw-print latte art taking up most of the surface: one solid
    # cream pad and four solid, round cream toes arcing over it,
    # no outlines at all, so the whole print reads as a single
    # paw stamped in milk on the dark coffee, even as a thumbnail.
    ellipse(788, 744, 56, 16, MILK)
    for dx, dy, rx, ry in [(-76, 718, 24, 14), (-28, 706, 25, 15),
                           (28, 706, 25, 15), (76, 718, 24, 14)]:
        ellipse(788 + dx, dy, rx, ry, MILK)


def draw_pitcher_and_stream():
    # Milk stream first so the spout overlaps its start: a gently
    # arcing, tapering cone from the spout tip down to a landing
    # point just above the paw print's top edge.
    bezier((842, 530), (840, 594), (820, 650), (790, 699), 27, (214, 226, 232), 150, width_end=15)
    bezier((842, 530), (840, 594), (820, 650), (790, 699), 19, MILK, 255, width_end=11)
    # One ripple ring where the stream lands, right beside the
    # topmost toes, so the paw print looks still in the making.
    ellipse_outline(790, 700, 23, 6, 5, LATTE, 170)
    # Right sleeve reaching out toward the handle.
    line(548, 606, 628, 522, 78, CUP_BAND)
    line(584, 578, 634, 514, 80, SHIRT)
    # Pitcher handle, bowed out on the left.
    bezier((678, 454), (604, 462), (598, 536), (666, 552), 24, STEEL_DARK)
    bezier((678, 454), (604, 462), (598, 536), (666, 552), 13, STEEL)
    # Steel body tipped clockwise toward the cup: the spout side
    # dips down, the handle side rides up, every edge on the slant.
    polygon([(672, 428), (806, 478), (772, 600), (660, 560)], STEEL)
    polygon([(672, 428), (724, 448), (706, 578), (660, 560)], STEEL_LIGHT)
    polygon([(756, 460), (806, 478), (772, 600), (730, 588)], STEEL_DARK, 150)
    ellipse(716, 582, 56, 14, STEEL_DARK)
    # Spout pinched out and down, its tip meeting the stream.
    polygon([(782, 460), (850, 506), (842, 540), (780, 502)], STEEL)
    polygon([(782, 460), (850, 506), (812, 502), (784, 482)], STEEL_LIGHT)
    # Opening with milk inside, drawn as a slanted ellipse so the
    # rim plane follows the tilt of the body.
    tilt = math.radians(20)
    for ocx, ocy, orx, ory, ocol in [(739, 453, 78, 19, STEEL_DARK),
                                     (742, 454, 66, 14, MILK)]:
        polygon([(ocx + orx * math.cos(a) * math.cos(tilt)
                  - ory * math.sin(a) * math.sin(tilt),
                  ocy + orx * math.cos(a) * math.sin(tilt)
                  + ory * math.sin(a) * math.cos(tilt))
                 for a in [i * math.pi / 24 for i in range(48)]], ocol)
    # Measurement ticks and a shine streak, both on the slant.
    for i in range(3):
        line(718, 502 + i * 25, 744, 511 + i * 25, 5, STEEL_DARK, 170)
    line(692, 472, 682, 548, 12, (255, 255, 255), 170)
    # Paw gripping the handle: palm behind the steel bar, three
    # toes curling over the front of it with dark seams between.
    ellipse(644, 508, 40, 42, FUR)
    ellipse(636, 498, 30, 32, FUR_LIGHT)
    for tx, ty in [(618, 474), (610, 506), (618, 538)]:
        ellipse(tx, ty, 17, 15, FUR)
        ellipse(tx - 3, ty - 3, 11, 9, FUR_LIGHT)
        line(tx + 9, ty - 12, tx + 13, ty + 10, 7, FUR_DARK)
    # Deep seams between the gripping toes so each toe separates.
    line(598, 490, 634, 492, 7, FUR_DARK)
    line(596, 522, 634, 522, 7, FUR_DARK)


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
    # One faint steam curl on the far side of the cup, well clear
    # of the milk stream so the pour stays the only white line.
    bezier((664, 702), (646, 668), (678, 648), (662, 618), 8, (255, 250, 238), 65, width_end=5)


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
