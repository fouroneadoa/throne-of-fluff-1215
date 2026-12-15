#!/usr/bin/env python3
"""Throne of Fluff - editorial cartoon, stdlib-only rasterizer.

A golden retriever sits proudly in the middle of an exploded sofa
cushion, white fluff everywhere, denying everything.  Morning living
room, window light from the left, deep teal sofa, warm golden dog.
No text anywhere: the gag is the burst seam, the fluff drift, the
fluff ball balanced on the nose, one paw planted possessively on the
biggest mound, and the smug-innocent sideways glance.
"""
import math
import os
import random
import struct
import zlib

SS = 2                      # supersample factor, downsampled to 1024
W = 1024 * SS
H = 1024 * SS
BUF = bytearray(W * H * 3)
RNG = random.Random(1215)   # deterministic


def C(hexs):
    return (int(hexs[1:3], 16), int(hexs[3:5], 16), int(hexs[5:7], 16))


# palette: warm cream wall / deep teal sofa / golden dog / white fluff
WALL_T, WALL_B = C("#f9e7c8"), C("#eec99b")
FLOOR_T, FLOOR_B = C("#b97e4e"), C("#8f5a33")
TEAL, TEAL_D, TEAL_L, TEAL_XD = C("#16697a"), C("#0e4f5e"), C("#2a8a9c"), C("#093845")
GOLD, GOLD_D, GOLD_L, CREAM = C("#e8a83e"), C("#c47f22"), C("#f7c65c"), C("#fff0d2")
FLUFF, FLUFF_S, FLUFF_D = C("#ffffff"), C("#e8eef4"), C("#c9d6e2")
INK = C("#3a2415")
RUST, RUST_D = C("#d96c3f"), C("#b04e28")
LEAF, LEAF_D = C("#4d8a4a"), C("#356636")


def _row(y, x0, x1, col):
    if y < 0 or y >= H:
        return
    x0 = max(0, x0); x1 = min(W - 1, x1)
    if x1 < x0:
        return
    i = (y * W + x0) * 3
    BUF[i:i + (x1 - x0 + 1) * 3] = bytes(col) * (x1 - x0 + 1)


def rect(x, y, w, h, col):
    x, y, w, h = int(x * SS), int(y * SS), int(w * SS), int(h * SS)
    for yy in range(y, y + h):
        _row(yy, x, x + w - 1, col)


def ellipse(cx, cy, rx, ry, col):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    for yy in range(int(cy - ry), int(cy + ry) + 1):
        t = (yy - cy) / ry
        if abs(t) >= 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        _row(yy, int(cx - dx), int(cx + dx), col)


def circle(cx, cy, r, col):
    ellipse(cx, cy, r, r, col)


def poly(pts, col):
    p = [(x * SS, y * SS) for x, y in pts]
    ys = [q[1] for q in p]
    for yy in range(int(min(ys)), int(max(ys)) + 1):
        xs = []
        for i in range(len(p)):
            x1, y1 = p[i]; x2, y2 = p[(i + 1) % len(p)]
            if (y1 <= yy < y2) or (y2 <= yy < y1):
                xs.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _row(yy, int(xs[i]), int(xs[i + 1]), col)


def blend_poly(pts, col, alpha):
    p = [(x * SS, y * SS) for x, y in pts]
    ys = [q[1] for q in p]
    for yy in range(int(min(ys)), int(max(ys)) + 1):
        if yy < 0 or yy >= H:
            continue
        xs = []
        for i in range(len(p)):
            x1, y1 = p[i]; x2, y2 = p[(i + 1) % len(p)]
            if (y1 <= yy < y2) or (y2 <= yy < y1):
                xs.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            x0 = max(0, int(xs[i])); x1 = min(W - 1, int(xs[i + 1]))
            base = (yy * W + x0) * 3
            for xx in range(x0, x1 + 1):
                j = base + (xx - x0) * 3
                BUF[j] = int(BUF[j] * (1 - alpha) + col[0] * alpha)
                BUF[j + 1] = int(BUF[j + 1] * (1 - alpha) + col[1] * alpha)
                BUF[j + 2] = int(BUF[j + 2] * (1 - alpha) + col[2] * alpha)


def blend_ellipse(cx, cy, rx, ry, col, alpha):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    for yy in range(int(cy - ry), int(cy + ry) + 1):
        if yy < 0 or yy >= H:
            continue
        t = (yy - cy) / ry
        if abs(t) >= 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        x0 = max(0, int(cx - dx)); x1 = min(W - 1, int(cx + dx))
        base = (yy * W + x0) * 3
        for xx in range(x0, x1 + 1):
            j = base + (xx - x0) * 3
            BUF[j] = int(BUF[j] * (1 - alpha) + col[0] * alpha)
            BUF[j + 1] = int(BUF[j + 1] * (1 - alpha) + col[1] * alpha)
            BUF[j + 2] = int(BUF[j + 2] * (1 - alpha) + col[2] * alpha)


def stroke(pts, width, col):
    """Thick polyline: stamp circles along each segment."""
    r = width / 2
    for i in range(len(pts) - 1):
        x1, y1 = pts[i]; x2, y2 = pts[i + 1]
        steps = max(2, int(math.hypot(x2 - x1, y2 - y1) / max(1.5, r * 0.7)))
        for s in range(steps + 1):
            t = s / steps
            circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, col)


def arc(cx, cy, rx, ry, a0, a1, width, col, n=40):
    pts = [(cx + rx * math.cos(a0 + (a1 - a0) * i / n),
            cy + ry * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]
    stroke(pts, width, col)


def rrect(x, y, w, h, r, col):
    rect(x + r, y, w - 2 * r, h, col)
    rect(x, y + r, w, h - 2 * r, col)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        circle(cx, cy, r, col)


def cloud(cx, cy, r, seed, shadow=True):
    """One fluff cluster: overlapping lobes, grey-blue shade underneath."""
    rng = random.Random(seed)
    lobes = [(0, 0, 1.0)]
    for _ in range(6):
        a = rng.uniform(0, 6.283); d = rng.uniform(0.45, 0.95)
        lobes.append((math.cos(a) * d, math.sin(a) * d * 0.72,
                      rng.uniform(0.42, 0.68)))
    if shadow:
        for dx, dy, s in lobes:
            circle(cx + dx * r + r * 0.10, cy + dy * r + r * 0.22,
                   r * s, FLUFF_D)
    for dx, dy, s in lobes:
        circle(cx + dx * r, cy + dy * r, r * s, FLUFF_S)
    for dx, dy, s in lobes:
        circle(cx + dx * r - r * 0.08, cy + dy * r - r * 0.14,
               r * s * 0.82, FLUFF)
    # hand-drawn fibre ticks
    for _ in range(max(3, int(r / 9))):
        a = rng.uniform(0, 6.283); d = rng.uniform(0.1, 0.8)
        x, y = cx + math.cos(a) * d * r, cy + math.sin(a) * d * r * 0.7
        stroke([(x, y), (x + rng.uniform(-9, 9), y + rng.uniform(-5, 5))],
               2.2, FLUFF_D)


def gradient(y0, y1, top, bot):
    for y in range(int(y0 * SS), int(y1 * SS)):
        t = (y / SS - y0) / max(1, y1 - y0)
        col = tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3))
        _row(y, 0, W - 1, col)


# ---------------------------------------------------------------- room
def room():
    gradient(0, 800, WALL_T, WALL_B)
    gradient(800, 1024, FLOOR_T, FLOOR_B)
    # floor boards, perspective-ish
    for i, y in enumerate(range(812, 1024, 34)):
        rect(0, y, 1024, 3, C("#7c4c28"))
    for x in range(-200, 1200, 190):
        stroke([(x, 800), (x - 90, 1024)], 3, C("#7c4c28"))
    # window, far left: the one light source
    rrect(38, 66, 196, 330, 14, C("#8a5a34"))
    rrect(52, 80, 168, 302, 10, C("#fff3cf"))
    rect(52, 80, 168, 120, C("#ffe9ad"))
    circle(105, 140, 34, C("#ffd76e"))
    rect(130, 80, 10, 302, C("#8a5a34"))
    rect(52, 222, 168, 10, C("#8a5a34"))
    # picture frame, far right background (a very innocent landscape)
    rrect(806, 84, 172, 138, 8, C("#8a5a34"))
    rrect(818, 96, 148, 114, 6, C("#bfe0e8"))
    circle(852, 126, 16, C("#ffd76e"))
    poly([(818, 210), (880, 148), (930, 210)], LEAF)
    poly([(880, 210), (936, 162), (966, 210)], LEAF_D)
    # plant right, mid-background
    poly([(936, 560), (992, 560), (980, 640), (948, 640)], RUST_D)
    rrect(930, 544, 68, 24, 8, RUST)
    for a, ln in ((-1.2, 120), (-0.7, 150), (-0.2, 165), (0.35, 140), (0.8, 110)):
        x2 = 964 + math.sin(a) * ln; y2 = 548 - math.cos(a) * ln
        stroke([(964, 548), ((964 + x2) / 2 + 8, (548 + y2) / 2), (x2, y2)],
               9, LEAF_D)
        ellipse(x2, y2, 26, 13, LEAF)
    # rug, foreground layer
    ellipse(512, 928, 470, 96, C("#a83e32"))
    ellipse(512, 928, 408, 76, C("#c0503f"))
    ellipse(512, 928, 330, 56, C("#a83e32"))
    # morning light shaft from the window, one direction only
    blend_poly([(60, 90), (230, 90), (760, 830), (330, 880)],
               C("#fff2c4"), 0.20)
    blend_poly([(60, 300), (230, 380), (880, 900), (560, 940)],
               C("#fff2c4"), 0.12)


# ---------------------------------------------------------------- sofa
def sofa():
    # long cast shadow to the right, away from the window
    blend_ellipse(560, 862, 440, 52, C("#5e3a1e"), 0.45)
    # backrest
    rrect(118, 318, 788, 330, 64, TEAL_XD)
    rrect(128, 326, 768, 318, 58, TEAL)
    rrect(150, 344, 724, 200, 48, TEAL_L)
    rrect(162, 356, 700, 176, 42, TEAL)
    # back cushions seams + buttons
    stroke([(512, 356), (512, 540)], 5, TEAL_D)
    for bx in (300, 724):
        for by in (420, 486):
            circle(bx, by, 9, TEAL_D); circle(bx - 2, by - 2, 4, TEAL_L)
    # seat base
    rrect(104, 620, 816, 216, 44, TEAL_XD)
    rrect(116, 626, 792, 196, 40, TEAL_D)
    rect(116, 626, 792, 26, TEAL)
    # arms
    for x in (66, 820):
        rrect(x, 470, 138, 340, 58, TEAL_XD)
        rrect(x + 9, 478, 120, 322, 52, TEAL)
        ellipse(x + 69, 512, 52, 34, TEAL_L)
        stroke([(x + 26, 560), (x + 22, 760)], 5, TEAL_D)
    # wooden feet
    for x in (150, 838):
        poly([(x, 828), (x + 36, 828), (x + 30, 876), (x + 6, 876)],
             C("#6e4525"))
    # intact cushion, leaning on the left arm: the survivor, for contrast
    poly([(196, 470), (330, 448), (356, 612), (214, 640)], RUST_D)
    poly([(206, 480), (322, 460), (346, 602), (222, 628)], RUST)
    poly([(206, 480), (322, 460), (330, 520), (214, 542)], C("#e8845a"))
    circle(278, 544, 10, RUST_D)
    stroke([(222, 496), (240, 606)], 4, RUST_D)
    stroke([(322, 478), (338, 590)], 4, RUST_D)


# ------------------------------------------------------- exploded cushion
def torn_cushion():
    # burst seam flaps either side of where the dog will sit
    left_flap = [(342, 572), (268, 494), (252, 550), (198, 524),
                 (210, 608), (176, 650), (232, 672), (218, 738),
                 (320, 744), (356, 658)]
    left_lining = [(268, 494), (252, 550), (198, 524), (210, 608),
                   (238, 592), (228, 552), (262, 570), (282, 524)]
    for side in (-1, 1):
        def mx(pts):
            return pts if side < 0 else [(1024 - x, y) for x, y in pts]
        flap = mx(left_flap)
        poly(flap, TEAL_D)
        stroke(flap + [flap[0]], 6, INK)
        poly(mx(left_lining), C("#f3e2bc"))  # pale lining turned inside out
        # stitch dashes along the torn inner seam
        for i in range(6):
            t = i / 5
            x = 330 - 44 * t; y = 592 + 128 * t
            if side > 0:
                x = 1024 - x
            stroke([(x, y), (x - side * 18, y + 12)], 4, C("#ffe9b8"))
    # stuffing erupting from the seam, behind the dog
    erupt = [(330, 620, 52), (378, 560, 44), (646, 556, 46), (700, 624, 54),
             (286, 700, 52), (748, 704, 54), (420, 524, 36), (606, 520, 38),
             (348, 740, 56), (688, 742, 58), (512, 512, 36), (438, 498, 28),
             (590, 496, 28), (252, 612, 36), (784, 616, 38)]
    for i, (x, y, r) in enumerate(erupt):
        cloud(x, y, r, 100 + i)
    # the biggest mound, front right: the paw will claim this one
    cloud(738, 782, 104, 199)


# ------------------------------------------------------------------- dog
def dog():
    # tail curling out to the right, plume up, entirely unbothered
    stroke([(640, 756), (756, 748), (834, 692), (848, 612)], 66, INK)
    stroke([(640, 756), (756, 748), (834, 692), (848, 612)], 54, GOLD)
    for i in range(7):  # feathery plume lobes, pale at the tip
        t = i / 6
        x = 676 + 172 * t; y = 752 - 128 * t * t
        circle(x, y, 30 - 8 * t, GOLD_L if i > 2 else GOLD)
    circle(850, 606, 20, GOLD_L)
    # haunches
    for cx in (368, 656):
        ellipse(cx, 692, 116, 126, INK)
        ellipse(cx, 688, 108, 118, GOLD)
        ellipse(cx - 18, 650, 66, 74, GOLD_L)
    # body, planted dead centre of the wreckage
    ellipse(512, 596, 196, 222, INK)
    ellipse(512, 592, 188, 214, GOLD)
    ellipse(462, 540, 118, 150, GOLD_L)
    # cream chest ruff with a zigzag hem
    ellipse(512, 618, 108, 156, CREAM)
    zig = []
    for i in range(9):
        x = 424 + i * 22
        zig.append((x, 742 if i % 2 else 712))
    poly(zig + [(612, 640), (412, 640)], CREAM)
    for i in range(5):  # wavy chest fur strokes
        x = 466 + i * 23
        stroke([(x, 548 + (i % 2) * 30), (x + 7, 584 + (i % 2) * 30),
                (x, 620 + (i % 2) * 30)], 4, C("#ecd3a0"))
    # straight front leg, viewer left: a pillar of innocence
    rrect(402, 606, 78, 196, 34, INK)
    rrect(409, 612, 64, 184, 30, GOLD)
    stroke([(428, 640), (426, 740)], 6, GOLD_D)
    ellipse(441, 806, 56, 30, INK)
    ellipse(441, 802, 50, 26, CREAM)
    for dx in (-24, 0, 24):
        stroke([(441 + dx, 788), (441 + dx, 806)], 5, GOLD_D)
    # possessive front leg, viewer right: paw planted on the big mound
    stroke([(592, 632), (652, 702)], 88, INK)
    stroke([(652, 702), (724, 756)], 72, INK)
    stroke([(592, 632), (652, 702)], 74, GOLD)
    stroke([(652, 702), (724, 756)], 58, GOLD)
    stroke([(606, 622), (668, 688)], 9, GOLD_L)
    ellipse(740, 772, 62, 34, INK)
    ellipse(740, 767, 56, 30, CREAM)
    for dx in (-28, 0, 28):
        stroke([(740 + dx, 750), (740 + dx, 770)], 5, GOLD_D)
    # body fur strokes, hand-drawn direction following the form
    for i in range(6):
        a = -1.15 + i * 0.46
        if abs(a) < 0.5:
            continue
        x = 512 + math.sin(a) * 160; y = 548 + math.cos(a) * 104
        stroke([(x, y), (x + math.sin(a) * 12, y + 26)], 6, GOLD_D)
    # ears: long, floppy, darker than the head
    for side in (-1, 1):
        cx = 512 + side * 148
        ellipse(cx, 338, 66, 138, INK)
        ellipse(cx, 334, 58, 130, GOLD_D)
        ellipse(cx - side * 8, 356, 36, 96, C("#a86a1c"))
        for i in range(5):
            x = cx - 26 + i * 13
            stroke([(x, 268 + (i % 2) * 22), (x + side * 6, 392)], 6,
                   C("#8f5814"))
    # head, chin up
    ellipse(512, 312, 172, 156, INK)
    ellipse(512, 308, 164, 148, GOLD)
    ellipse(512, 252, 118, 78, GOLD_L)       # sunlit crown
    ellipse(408, 372, 62, 52, CREAM)         # cheeks
    ellipse(616, 372, 62, 52, CREAM)
    blend_ellipse(402, 356, 34, 20, RUST, 0.20)
    blend_ellipse(622, 356, 34, 20, RUST, 0.20)
    for dx in (-44, 0, 44):  # three soft crown tufts
        arc(512 + dx, 196, 26, 20, 3.5, 5.9, 7, GOLD_D)
    # raised innocent brows
    arc(442, 272, 40, 26, 3.35, 5.95, 11, GOLD_D)
    arc(582, 272, 40, 26, 3.45, 6.05, 11, GOLD_D)
    # half-lidded eyes, glancing hard to viewer-left: "wasn't me"
    for cx in (442, 582):
        ellipse(cx, 306, 30, 24, INK)
        ellipse(cx, 306, 25, 19, C("#ffffff"))
        circle(cx - 11, 308, 13, INK)        # pupil shifted: the glance
        circle(cx - 15, 302, 4.5, C("#ffffff"))
        # heavy upper lid = smug calm
        poly([(cx - 30, 306), (cx - 22, 284), (cx + 22, 284),
              (cx + 30, 306), (cx + 12, 296), (cx - 12, 296)], GOLD)
        arc(cx, 304, 29, 22, 3.5, 5.9, 6, INK)
    # muzzle held high, nose up
    ellipse(512, 392, 96, 64, CREAM)
    ellipse(512, 376, 62, 40, C("#fff8e6"))
    ellipse(512, 352, 40, 27, INK)
    ellipse(496, 342, 15, 8, C("#6b4a33"))
    circle(490, 340, 5, C("#ffffff"))
    stroke([(512, 378), (512, 398)], 6, INK)
    # small smug smile, pulled to one side
    arc(528, 398, 42, 26, 0.25, 1.85, 7, INK)
    arc(486, 402, 26, 16, 1.15, 2.5, 6, INK)
    # one fluff ball balanced on the nose bridge, perfectly still
    cloud(512, 306, 27, 777, shadow=False)
    # red collar + tag, the only tidy thing left in the room
    arc(512, 428, 128, 62, 0.35, 2.79, 26, RUST_D)
    arc(512, 424, 128, 62, 0.35, 2.79, 18, RUST)
    circle(512, 492, 17, C("#c9962e"))
    circle(512, 492, 12, C("#ffd76e"))
    circle(512, 492, 5, C("#c9962e"))


# ------------------------------------------------------------- fluff field
def fluff_field():
    # airborne drift, small and far
    air = [(150, 250, 20), (262, 176, 15), (742, 168, 17), (862, 268, 22),
           (676, 96, 13), (356, 96, 12), (92, 420, 18), (936, 430, 19),
           (206, 330, 13), (824, 356, 14), (452, 120, 11), (586, 128, 12)]
    for i, (x, y, r) in enumerate(air):
        cloud(x, y, r, 300 + i)
    # on the arms and seat edges
    seat = [(128, 512, 44), (902, 506, 46), (176, 700, 52), (862, 706, 54),
            (120, 806, 58), (916, 812, 60), (300, 812, 56), (596, 826, 58)]
    for i, (x, y, r) in enumerate(seat):
        cloud(x, y, r, 400 + i)
    # foreground drift spilling off the sofa onto the rug, both edges
    fore = [(36, 902, 74), (150, 946, 86), (282, 908, 66), (398, 958, 82),
            (528, 916, 62), (648, 962, 88), (782, 910, 68), (904, 952, 84),
            (1000, 896, 70), (84, 1006, 78), (330, 1010, 84),
            (590, 1014, 80), (846, 1010, 86), (470, 862, 46), (168, 856, 48)]
    for i, (x, y, r) in enumerate(fore):
        cloud(x, y, r, 500 + i)
    return len(air) + len(seat) + len(fore)


def grain():
    for _ in range(5200):
        x = RNG.randrange(W - 2); y = RNG.randrange(H - 2)
        j = (y * W + x) * 3
        d = RNG.choice((-14, -9, 9, 14))
        for k in range(3):
            BUF[j + k] = max(0, min(255, BUF[j + k] + d))
            BUF[j + W * 3 + k] = max(0, min(255, BUF[j + W * 3 + k] + d))


# ---------------------------------------------------------------- output
def write_png(path):
    # box-downsample SS x SS -> 1024 x 1024
    out = bytearray(1024 * 1024 * 3)
    for y in range(1024):
        r0 = (2 * y) * W * 3; r1 = (2 * y + 1) * W * 3
        o = y * 1024 * 3
        for x in range(1024):
            a = r0 + 6 * x; b = r1 + 6 * x; t = o + 3 * x
            out[t] = (BUF[a] + BUF[a + 3] + BUF[b] + BUF[b + 3]) >> 2
            out[t + 1] = (BUF[a + 1] + BUF[a + 4] + BUF[b + 1] + BUF[b + 4]) >> 2
            out[t + 2] = (BUF[a + 2] + BUF[a + 5] + BUF[b + 2] + BUF[b + 5]) >> 2
    raw = bytearray()
    for y in range(1024):
        raw.append(0)
        raw += out[y * 3072:(y + 1) * 3072]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    room()
    sofa()
    torn_cushion()
    dog()
    n = fluff_field()
    grain()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or os.environ.get("OUT_DIR") or "."
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path)
    print("entry.png 1024x1024 %d bytes, fluff clusters foreground+air=%d"
          % (size, n))


if __name__ == "__main__":
    main()
