#!/usr/bin/env python3
"""Wordless scene: Santa's reindeer caught napping on Christmas Eve.

Pure stdlib (no PIL in the program/v1 sandbox): a tiny supersampled
rasterizer (scanline polygons, ellipses-as-polygons, thick strokes)
draws the picture, then zlib+struct write the PNG by hand.
Output: /output/entry.png, exactly 1024x1024.
"""
import math
import os
import struct
import sys
import zlib

W = H = 1024
SS = 2                      # supersampling factor for anti-aliasing
SW, SH = W * SS, H * SS
buf = bytearray(SW * SH * 3)


def _blend(x, y, col, a):
    if a >= 255:
        i = (y * SW + x) * 3
        buf[i], buf[i + 1], buf[i + 2] = col
    elif a > 0:
        i = (y * SW + x) * 3
        ia = 255 - a
        buf[i] = (col[0] * a + buf[i] * ia) // 255
        buf[i + 1] = (col[1] * a + buf[i + 1] * ia) // 255
        buf[i + 2] = (col[2] * a + buf[i + 2] * ia) // 255


def _span(y, x0, x1, col, a):
    if y < 0 or y >= SH:
        return
    x0 = max(0, x0)
    x1 = min(SW - 1, x1)
    if x1 < x0:
        return
    if a >= 255:
        i = (y * SW + x0) * 3
        n = x1 - x0 + 1
        buf[i:i + n * 3] = bytes(col) * n
    else:
        for x in range(x0, x1 + 1):
            _blend(x, y, col, a)


def poly(pts, col, a=255):
    """Scanline-fill a polygon given in 1024-space coordinates."""
    p = [(x * SS, y * SS) for x, y in pts]
    ys = [q[1] for q in p]
    y0, y1 = max(0, int(min(ys))), min(SH - 1, int(max(ys)) + 1)
    n = len(p)
    for y in range(y0, y1 + 1):
        yc = y + 0.5
        xs = []
        for i in range(n):
            x1, yy1 = p[i]
            x2, yy2 = p[(i + 1) % n]
            if (yy1 <= yc < yy2) or (yy2 <= yc < yy1):
                xs.append(x1 + (yc - yy1) * (x2 - x1) / (yy2 - yy1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(y, int(xs[i]), int(xs[i + 1]), col, a)


def ellipse(cx, cy, rx, ry, col, a=255, rot=0.0, outline=None, ow=6):
    if outline is not None:
        ellipse(cx, cy, rx + ow, ry + ow, outline, a, rot)
    cr, sr = math.cos(rot), math.sin(rot)
    pts = []
    for i in range(72):
        t = 2 * math.pi * i / 72
        ex, ey = rx * math.cos(t), ry * math.sin(t)
        pts.append((cx + ex * cr - ey * sr, cy + ex * sr + ey * cr))
    poly(pts, col, a)


def circle(cx, cy, r, col, a=255, outline=None, ow=6):
    ellipse(cx, cy, r, r, col, a, 0.0, outline, ow)


def line(p1, p2, w, col, a=255):
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    ln = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / ln * w / 2, dx / ln * w / 2
    poly([(p1[0] + nx, p1[1] + ny), (p2[0] + nx, p2[1] + ny),
          (p2[0] - nx, p2[1] - ny), (p1[0] - nx, p1[1] - ny)], col, a)
    circle(p1[0], p1[1], w / 2, col, a)
    circle(p2[0], p2[1], w / 2, col, a)


def stroke(pts, w, col, a=255):
    for i in range(len(pts) - 1):
        line(pts[i], pts[i + 1], w, col, a)


def bez(p0, p1, p2, p3, w, col, a=255, steps=40):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        u = 1 - t
        pts.append((u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]))
    stroke(pts, w, col, a)
    return pts


def arc(cx, cy, r, a0, a1, w, col, alpha=255, ry=None):
    pts = []
    steps = 36
    for i in range(steps + 1):
        t = a0 + (a1 - a0) * i / steps
        pts.append((cx + r * math.cos(t), cy + (ry or r) * math.sin(t)))
    stroke(pts, w, col, alpha)


def sparkle(cx, cy, r, col, a=255):
    poly([(cx, cy - r), (cx + r * 0.22, cy - r * 0.22), (cx + r, cy),
          (cx + r * 0.22, cy + r * 0.22), (cx, cy + r),
          (cx - r * 0.22, cy + r * 0.22), (cx - r, cy),
          (cx - r * 0.22, cy - r * 0.22)], col, a)


# palette
NAVY_T, NAVY_B = (10, 24, 64), (34, 64, 122)
SNOW, SNOW_SH = (238, 245, 255), (178, 200, 235)
INK = (26, 22, 44)
BROWN, BROWN_D, CREAM = (150, 92, 52), (104, 60, 34), (246, 222, 182)
RED, RED_D = (205, 34, 44), (150, 20, 34)
GOLD, GOLD_L = (240, 178, 54), (255, 216, 110)
GREEN, GREEN_D = (28, 116, 74), (16, 74, 54)
PINE = (14, 58, 62)


def background():
    for y in range(SH):
        t = y / SH
        col = tuple(int(NAVY_T[i] + (NAVY_B[i] - NAVY_T[i]) * t) for i in range(3))
        _span(y, 0, SW - 1, col, 255)
    # stars (deterministic pseudo-random)
    seed = 1234567
    for _ in range(150):
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        x = seed % 1024
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        y = seed % 560
        r = 1.6 + (seed % 3)
        circle(x, y, r, (255, 250, 220), 200)
    for x, y, r in [(330, 90, 13), (620, 150, 11), (905, 80, 14), (520, 60, 9), (80, 330, 10)]:
        sparkle(x, y, r, (255, 244, 190), 235)
    # moon + glow, top-left
    for r, a in [(170, 10), (148, 14), (128, 18), (110, 24), (94, 34)]:
        circle(140, 132, r, (255, 240, 190), a)
    circle(140, 132, 72, (253, 240, 196), 255, outline=(214, 190, 130), ow=4)
    circle(112, 110, 13, (238, 220, 168))
    circle(168, 158, 10, (238, 220, 168))
    circle(150, 96, 7, (238, 220, 168))
    # distant hills + snowfield
    ellipse(180, 800, 520, 190, (196, 216, 248))
    ellipse(880, 820, 520, 200, (206, 224, 250))
    poly([(0, 700), (220, 668), (480, 692), (740, 664), (1024, 696),
          (1024, 1024), (0, 1024)], SNOW)
    ellipse(512, 1010, 640, 90, (255, 255, 255), 120)


def pine(cx, base, h, lights=True):
    w = h * 0.34
    poly([(cx - 12, base), (cx + 12, base), (cx + 8, base - h * 0.16),
          (cx - 8, base - h * 0.16)], (90, 56, 36))
    for i, (fy, fw) in enumerate([(0.10, 1.0), (0.38, 0.78), (0.64, 0.54)]):
        yb = base - h * fy
        poly([(cx - w * fw, yb), (cx + w * fw, yb), (cx, yb - h * 0.42)], PINE)
        poly([(cx - w * fw * 0.7, yb - h * 0.10), (cx + w * fw * 0.7, yb - h * 0.10),
              (cx, yb - h * 0.42)], (22, 82, 80))
    # snow caps
    for fy, fw in [(0.10, 0.34), (0.38, 0.26), (0.64, 0.18)]:
        yb = base - h * fy - h * 0.13
        ellipse(cx, yb, w * fw, h * 0.022, SNOW, 190)
    if lights:
        cols = [(255, 90, 90), GOLD_L, (110, 220, 255), (140, 255, 160), (255, 160, 220)]
        for i in range(14):
            t = i / 13
            y = base - h * (0.16 + 0.62 * t)
            x = cx + math.sin(t * 9.0) * w * (0.82 - 0.45 * t)
            circle(x, y, 9, cols[i % 5], 70)
            circle(x, y, 4.5, cols[i % 5])


def sleigh():
    # shadow + drag trail in the snow
    ellipse(800, 812, 215, 34, SNOW_SH, 170)
    for x, y, rx in [(640, 806, 34), (585, 822, 30), (532, 836, 26)]:
        ellipse(x, y, rx, 10, SNOW_SH, 150)
    # gift sack behind the seat
    ellipse(905, 468, 96, 118, (122, 84, 48), 255, rot=0.18, outline=INK, ow=6)
    ellipse(880, 420, 62, 66, (146, 104, 60), 255, rot=0.3)
    # gifts poking out of the sack
    poly([(846, 392), (902, 372), (916, 420), (860, 440)], (44, 140, 200), 255)
    stroke([(846, 392), (902, 372), (916, 420), (860, 440), (846, 392)], 6, INK)
    line((874, 382), (888, 430), 10, GOLD_L)
    poly([(918, 356), (968, 380), (950, 428), (902, 404)], GREEN, 255)
    stroke([(918, 356), (968, 380), (950, 428), (902, 404), (918, 356)], 6, INK)
    line((943, 368), (926, 416), 10, (255, 110, 130))
    circle(888, 352, 26, RED, 255, outline=INK, ow=5)
    line((888, 328), (888, 376), 9, GOLD_L)
    line((864, 352), (912, 352), 9, GOLD_L)
    # Santa, waiting: torso, beard, face, hat, arm scratching his head
    ellipse(758, 520, 74, 92, RED, 255, rot=-0.1, outline=INK, ow=6)
    line((758, 462), (752, 596), 16, (255, 250, 240))          # fur trim
    ellipse(758, 466, 58, 68, (252, 250, 246), 255, outline=INK, ow=5)  # beard
    circle(758, 400, 42, (250, 196, 156), 255, outline=INK, ow=5)        # face
    ellipse(758, 444, 36, 20, (252, 250, 246))                  # moustache
    circle(758, 430, 11, (240, 140, 120))                       # nose
    circle(740, 404, 6, INK)                                    # eyes glancing
    circle(774, 404, 6, INK)                                    #   at the deer
    arc(740, 390, 14, math.pi * 1.12, math.pi * 1.82, 9, (252, 250, 246))  # brows,
    arc(776, 390, 14, math.pi * 1.18, math.pi * 1.88, 9, (252, 250, 246))  #   one raised
    poly([(716, 378), (800, 378), (786, 322), (742, 306), (720, 340)], RED, 255)
    stroke([(716, 378), (800, 378), (786, 322), (742, 306), (720, 340), (716, 378)], 6, INK)
    bez((742, 310), (700, 300), (676, 330), (684, 362), 26, RED)  # floppy hat tip
    circle(686, 368, 19, (252, 250, 246), 255, outline=INK, ow=4)  # pompom
    ellipse(758, 366, 52, 15, (252, 250, 246), 255, outline=INK, ow=4)  # hat brim
    # arm raised, scratching head (hand clear of the face)
    bez((806, 510), (868, 472), (868, 404), (824, 366), 34, RED)
    circle(820, 362, 17, (250, 196, 156), 255, outline=INK, ow=4)   # hand
    # other arm drumming on the sleigh edge
    bez((706, 540), (664, 566), (648, 596), (656, 622), 32, RED)
    circle(658, 628, 16, (250, 196, 156), 255, outline=INK, ow=4)
    # sleigh body: big red hull with curled front (front faces left, toward deer)
    hull = [(648, 612), (668, 700), (720, 752), (850, 762), (946, 724),
            (972, 640), (958, 586), (900, 612), (760, 626), (690, 624)]
    poly(hull, RED, 255)
    stroke(hull + [hull[0]], 8, INK)
    bez((664, 660), (760, 700), (880, 700), (956, 648), 12, GOLD)     # gold swoosh
    bez((690, 624), (800, 646), (900, 634), (958, 586), 20, RED_D)    # top rim shade
    bez((690, 618), (800, 640), (900, 628), (958, 580), 9, GOLD_L)    # rim highlight
    # curled prow scroll at the front
    arc(646, 596, 34, math.pi * 0.4, math.pi * 2.15, 20, RED)
    arc(646, 596, 34, math.pi * 0.4, math.pi * 2.15, 7, GOLD)
    circle(646, 596, 12, GOLD, 255, outline=INK, ow=4)
    # bells along the hull
    for x, y in [(716, 700), (792, 724), (868, 716), (928, 676)]:
        circle(x, y, 17, GOLD, 255, outline=INK, ow=4)
        line((x - 12, y + 6), (x + 12, y + 6), 5, INK)
        circle(x, y + 11, 4, INK)
    # runners
    bez((622, 786), (700, 822), (900, 822), (978, 772), 13, GOLD)
    bez((622, 786), (700, 822), (900, 822), (978, 772), 5, GOLD_L)
    line((716, 748), (706, 806), 13, GOLD)
    line((906, 736), (916, 800), 13, GOLD)
    # lantern hanging off the back corner, warm glow
    for r, a in [(84, 26), (56, 40)]:
        circle(962, 664, r, (255, 196, 90), a)
    line((956, 592), (962, 632), 7, INK)
    poly([(944, 634), (980, 634), (974, 692), (950, 692)], GOLD, 255)
    stroke([(944, 634), (980, 634), (974, 692), (950, 692), (944, 634)], 6, INK)
    ellipse(962, 664, 11, 17, (255, 226, 140))


def leg(x, y, ang, ln, bend, col=BROWN, w=44):
    """A leg sticking up in the air, bent at the knee, dark hoof on top."""
    kx, ky = x + ln * 0.55 * math.cos(ang), y + ln * 0.55 * math.sin(ang)
    hx, hy = kx + ln * 0.5 * math.cos(ang + bend), ky + ln * 0.5 * math.sin(ang + bend)
    line((x, y), (kx, ky), w + 12, INK)
    line((kx, ky), (hx, hy), w - 4, INK)
    line((x, y), (kx, ky), w, col)
    line((kx, ky), (hx, hy), w - 14, col)
    ellipse(hx, hy, 30, 22, (52, 40, 48), 255, rot=ang + bend, outline=INK, ow=5)
    line((hx - 4, hy - 14), (hx - 2, hy + 14), 6, (120, 104, 112))


def reindeer():
    # ground shadow + snow pillow under the head
    ellipse(372, 838, 320, 44, SNOW_SH, 180)
    ellipse(196, 742, 150, 52, (255, 255, 255), 255, outline=SNOW_SH, ow=5)
    ellipse(196, 726, 118, 38, (255, 255, 255))
    # far-side legs first (darker), flopped up in the air
    leg(300, 640, -1.95, 235, 0.85, BROWN_D, 40)
    leg(520, 630, -1.25, 240, -0.8, BROWN_D, 40)
    # tail
    ellipse(640, 700, 42, 30, CREAM, 255, rot=-0.6, outline=INK, ow=6)
    # body on its back, belly up
    ellipse(400, 712, 268, 158, BROWN, 255, rot=-0.06, outline=INK, ow=8)
    ellipse(408, 690, 196, 112, CREAM, 255, rot=-0.06, outline=(214, 178, 132), ow=5)
    ellipse(360, 646, 120, 58, (252, 238, 206), 160, rot=-0.1)  # belly sheen
    # near legs, also skyward and bent, one tangled in the harness loop
    leg(262, 668, -2.25, 250, 0.95, BROWN, 46)
    leg(566, 664, -1.02, 255, -0.95, BROWN, 46)
    # (scarf is drawn after the head, below, so it stays visible)
    # head flopped sideways on the pillow, muzzle pointing left
    ellipse(196, 646, 118, 92, BROWN, 255, rot=0.35, outline=INK, ow=8)
    ellipse(118, 694, 74, 52, CREAM, 255, rot=0.4, outline=INK, ow=6)   # muzzle
    # glowing red nose at the muzzle tip
    for r, a in [(74, 34), (52, 52), (38, 70)]:
        circle(66, 716, r, (255, 70, 60), a)
    circle(66, 716, 30, (232, 30, 42), 255, outline=INK, ow=6)
    circle(56, 704, 10, (255, 170, 160))
    # contented closed eye, raised brow, smiling mouth, tongue lolling out
    arc(196, 622, 30, math.pi * 0.08, math.pi * 0.92, 11, INK)
    arc(198, 588, 34, math.pi * 1.12, math.pi * 1.88, 10, BROWN_D)
    bez((104, 730), (140, 758), (182, 756), (208, 728), 9, INK)
    ellipse(196, 770, 32, 18, (244, 130, 150), 255, rot=0.45, outline=INK, ow=5)
    circle(258, 676, 26, (240, 150, 130), 130)                  # rosy cheek
    # scarf wrapped round the neck, tail flopped onto the snow in front
    bez((286, 618), (262, 690), (252, 752), (268, 806), 42, INK)
    bez((286, 618), (262, 690), (252, 752), (268, 806), 32, GREEN)
    for x, y in [(272, 664), (260, 722), (262, 778)]:
        line((x - 17, y - 8), (x + 17, y + 8), 13, (255, 214, 90))
    for i in range(5):  # fringe
        line((268, 812), (244 + i * 13, 848), 7, GREEN_D)
    # ear flopped flat
    ellipse(292, 596, 52, 24, BROWN_D, 255, rot=0.7, outline=INK, ow=6)
    ellipse(292, 596, 34, 13, (240, 170, 150), 255, rot=0.7)
    # antlers sprawled, tangled with a string of Christmas lights + baubles
    for pts in [[(238, 566), (196, 470), (150, 396)],
                [(196, 470), (128, 452), (84, 404)],
                [(172, 428), (150, 356), (166, 300)],
                [(300, 560), (330, 452), (392, 386)],
                [(330, 452), (410, 436), (462, 392)],
                [(356, 418), (380, 340), (356, 282)]]:
        stroke(pts, 24, INK)
        stroke(pts, 15, (196, 156, 104))
    cols = [(255, 90, 90), GOLD_L, (110, 220, 255), (140, 255, 160), (255, 160, 220)]
    wire = [(120, 430), (196, 492), (268, 452), (338, 486), (420, 428), (392, 356), (300, 330), (196, 368), (140, 330)]
    stroke(wire, 6, (30, 70, 50))
    for i, (x, y) in enumerate(wire):
        circle(x, y + 14, 15, cols[i % 5], 80)
        circle(x, y + 14, 8, cols[i % 5], 255, outline=INK, ow=3)
    for x, y, c in [(150, 396, RED), (392, 386, (44, 140, 200)), (462, 392, GOLD),
                    (166, 300, (160, 90, 220)), (356, 282, RED)]:
        circle(x, y + 22, 17, c, 255, outline=INK, ow=4)
        circle(x - 6, y + 15, 5, (255, 255, 255), 200)
    # harness: red strap half-slipped off the belly, bells, one leg through the loop
    bez((300, 596), (420, 560), (540, 596), (612, 700), 40, INK)
    bez((300, 596), (420, 560), (540, 596), (612, 700), 28, RED)
    bez((330, 800), (470, 838), (580, 796), (612, 700), 34, INK)
    bez((330, 800), (470, 838), (580, 796), (612, 700), 23, RED_D)
    for x, y in [(378, 580), (472, 578), (556, 626)]:
        circle(x, y, 19, GOLD, 255, outline=INK, ow=4)
        line((x - 13, y + 7), (x + 13, y + 7), 5, INK)
        circle(x, y + 12, 4, INK)
    arc(612, 700, 46, 0, math.pi * 2, 15, INK)                  # loose harness ring
    arc(612, 700, 46, 0, math.pi * 2, 8, GOLD)
    # slack reins sagging from the harness, pooling on the snow, up to the sleigh
    bez((612, 700), (648, 806), (700, 830), (700, 742), 15, INK)
    bez((612, 700), (648, 806), (700, 830), (700, 742), 9, (140, 88, 48))
    bez((700, 742), (690, 668), (664, 640), (646, 612), 15, INK)
    bez((700, 742), (690, 668), (664, 640), (646, 612), 9, (140, 88, 48))
    ellipse(672, 824, 58, 16, SNOW_SH, 140)                     # where reins pool


def dream_bubble():
    # thought bubbles rising from the head (no letters: a carrot dream)
    circle(158, 522, 12, (255, 255, 255), 235, outline=(150, 180, 225), ow=4)
    circle(204, 474, 18, (255, 255, 255), 240, outline=(150, 180, 225), ow=4)
    circle(266, 412, 26, (255, 255, 255), 245, outline=(150, 180, 225), ow=5)
    ellipse(420, 268, 168, 122, (255, 255, 255), 248, outline=(150, 180, 225), ow=7)
    ellipse(330, 330, 74, 56, (255, 255, 255), 248)
    ellipse(512, 322, 80, 60, (255, 255, 255), 248)
    # a big juicy carrot, the whole dream (kept inside the bubble)
    poly([(360, 222), (450, 254), (396, 368)], (244, 120, 32), 255)
    stroke([(360, 222), (450, 254), (396, 368), (360, 222)], 8, INK)
    for x0, y0 in [(384, 272), (406, 308), (398, 340)]:
        line((x0 - 15, y0), (x0 + 17, y0 + 8), 8, (196, 82, 20))
    for ang in (-1.95, -1.5, -1.05):
        ex = 404 + 66 * math.cos(ang)
        ey = 236 + 66 * math.sin(ang)
        bez((404, 236), (404 + 36 * math.cos(ang), 236 + 44 * math.sin(ang)),
            (ex, ey + 12), (ex + 10 * math.cos(ang), ey - 4), 16, GREEN)
    sparkle(500, 214, 20, GOLD)
    sparkle(330, 300, 14, GOLD)
    circle(492, 318, 9, (255, 110, 130))


def alarm_clock():
    # tipped-over alarm clock in the snow: snoozed right through it
    ellipse(120, 884, 86, 18, SNOW_SH, 170)
    line((88, 908), (74, 940), 12, INK)
    line((162, 908), (178, 940), 12, INK)
    circle(126, 848, 66, RED, 255, outline=INK, ow=7)
    circle(126, 848, 52, (255, 252, 240), 255, outline=INK, ow=5)
    for i in range(12):
        t = i * math.pi / 6
        line((126 + 40 * math.cos(t), 848 + 40 * math.sin(t)),
             (126 + 47 * math.cos(t), 848 + 47 * math.sin(t)), 6, INK)
    line((126, 848), (126, 812), 9, INK)                        # hands: midnight-ish
    line((126, 848), (152, 862), 9, INK)
    circle(126, 848, 8, RED, 255, outline=INK, ow=3)
    ellipse(66, 786, 30, 20, GOLD, 255, rot=-0.7, outline=INK, ow=5)   # bells
    ellipse(188, 786, 30, 20, GOLD, 255, rot=0.7, outline=INK, ow=5)
    line((88, 806), (70, 792), 9, INK)
    line((164, 806), (182, 792), 9, INK)
    circle(126, 778, 12, GOLD, 255, outline=INK, ow=4)
    # little motion arcs: it rang, and rang, and gave up
    arc(126, 848, 92, math.pi * 1.15, math.pi * 1.5, 8, (255, 240, 200), 200)
    arc(126, 848, 92, math.pi * 1.5, math.pi * 1.85, 8, (255, 240, 200), 200)


def foreground():
    # hoofprint trail wandering in from the sleigh, ending at the nap spot
    for x, y, r in [(880, 892, 0.5), (806, 916, -0.4), (726, 898, 0.5),
                    (652, 926, -0.4), (574, 906, 0.5), (500, 934, -0.4)]:
        ellipse(x, y, 22, 13, SNOW_SH, 165, rot=r)
        ellipse(x + 26, y + 22, 22, 13, SNOW_SH, 140, rot=r)
    # a dropped candy cane in the snow
    bez((420, 972), (420, 916), (452, 892), (486, 906), 30, INK)
    bez((420, 972), (420, 916), (452, 892), (486, 906), 21, (252, 250, 246))
    for x, y, dx, dy in [(420, 952, 1, 0.25), (424, 922, 1, -0.1),
                         (446, 900, 0.8, -0.6), (478, 902, 0.5, -0.85)]:
        line((x - 10 * dx, y - 10 * dy), (x + 10 * dx, y + 10 * dy), 13, RED)
    ellipse(452, 986, 84, 14, SNOW_SH, 130)


def falling_snow():
    seed = 987654
    for _ in range(110):
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        x = seed % 1024
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        y = seed % 1024
        r = 2.5 + (seed % 5)
        circle(x, y, r, (255, 255, 255), 120 + seed % 110)


def render():
    background()
    pine(52, 742, 430)
    pine(972, 726, 470)
    pine(892, 700, 300)
    sleigh()
    reindeer()
    dream_bubble()
    alarm_clock()
    foreground()
    falling_snow()
    # downsample 2x2 -> 1024x1024
    out = bytearray(W * H * 3)
    for y in range(H):
        r0 = (2 * y) * SW * 3
        r1 = r0 + SW * 3
        o = y * W * 3
        for x in range(W):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            j = o + 3 * x
            out[j] = (buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3]) >> 2
            out[j + 1] = (buf[i0 + 1] + buf[i0 + 4] + buf[i1 + 1] + buf[i1 + 4]) >> 2
            out[j + 2] = (buf[i0 + 2] + buf[i0 + 5] + buf[i1 + 2] + buf[i1 + 5]) >> 2
    return bytes(out)


def write_png(path, rgb):
    raw = b"".join(b"\x00" + rgb[y * W * 3:(y + 1) * W * 3] for y in range(H))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


if __name__ == "__main__":
    out_path = sys.argv[1] if len(sys.argv) > 1 else "/output/entry.png"
    size = write_png(out_path, render())
    print(f"wrote {out_path}: {W}x{H}, {size} bytes")
