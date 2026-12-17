#!/usr/bin/env python3
"""Sofa Fluff Denial: Pairwise Image Judge entry.

Draws, with pure stdlib Python (no external libraries, no network, no
external files), one original 1024x1024 cartoon picture: a golden
retriever sitting proudly amid exploded sofa cushion fluff, pretending
it never touched the cushion. Writes /output/entry.png.

Everything is drawn from scratch with scanline shapes: the living room,
the torn sofa, the fluff explosion, the dog, and a speech bubble that
says the joke out loud.
"""

import math
import os
import random
import struct
import zlib

W = H = 1024

# ---------------------------------------------------------------- canvas
buf = bytearray(W * H * 3)


def px(x, y, c):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        buf[i] = c[0]
        buf[i + 1] = c[1]
        buf[i + 2] = c[2]


def fill_rect(x0, y0, x1, y1, c):
    x0 = max(0, int(x0))
    y0 = max(0, int(y0))
    x1 = min(W, int(x1))
    y1 = min(H, int(y1))
    for y in range(y0, y1):
        base = y * W * 3
        for x in range(x0, x1):
            i = base + x * 3
            buf[i] = c[0]
            buf[i + 1] = c[1]
            buf[i + 2] = c[2]


def hline(x0, x1, y, c):
    if y < 0 or y >= H:
        return
    x0 = max(0, int(x0))
    x1 = min(W - 1, int(x1))
    if x1 < x0:
        return
    base = y * W * 3
    for x in range(x0, x1 + 1):
        i = base + x * 3
        buf[i] = c[0]
        buf[i + 1] = c[1]
        buf[i + 2] = c[2]


def ellipse(cx, cy, rx, ry, c, outline=None, ow=3):
    """Filled ellipse, optionally with an outline of width ow."""
    if outline is not None:
        ellipse(cx, cy, rx + ow, ry + ow, outline)
    rx = float(rx)
    ry = float(ry)
    y0 = max(0, int(math.ceil(cy - ry)))
    y1 = min(H - 1, int(math.floor(cy + ry)))
    for y in range(y0, y1 + 1):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1.0 - t * t)
        hline(cx - dx, cx + dx, y, c)


def circle(cx, cy, r, c, outline=None, ow=3):
    ellipse(cx, cy, r, r, c, outline=outline, ow=ow)


def polygon(pts, c):
    """Scanline fill of a polygon (even-odd)."""
    if len(pts) < 3:
        return
    ys = [p[1] for p in pts]
    y0 = max(0, int(math.ceil(min(ys))))
    y1 = min(H - 1, int(math.floor(max(ys))))
    n = len(pts)
    for y in range(y0, y1 + 1):
        xs = []
        for i in range(n):
            x1, y1p = pts[i]
            x2, y2p = pts[(i + 1) % n]
            if (y1p <= y < y2p) or (y2p <= y < y1p):
                t = (y - y1p) / (y2p - y1p)
                xs.append(x1 + t * (x2 - x1))
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            hline(xs[k], xs[k + 1], y, c)


def thick_line(x1, y1, x2, y2, w, c):
    dx = x2 - x1
    dy = y2 - y1
    L = math.hypot(dx, dy)
    if L == 0:
        circle(x1, y1, w / 2.0, c)
        return
    nx = -dy / L * w / 2.0
    ny = dx / L * w / 2.0
    polygon([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
             (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], c)
    circle(x1, y1, w / 2.0, c)
    circle(x2, y2, w / 2.0, c)


def polyline(pts, w, c, closed=False):
    seq = list(pts) + ([pts[0]] if closed else [])
    for a, b in zip(seq, seq[1:]):
        thick_line(a[0], a[1], b[0], b[1], w, c)


def arc_pts(cx, cy, rx, ry, a0, a1, n=24):
    return [(cx + rx * math.cos(a0 + (a1 - a0) * i / n),
             cy + ry * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]


def rrect(x, y, w, h, r, c, outline=None, ow=3):
    if outline is not None:
        rrect(x - ow, y - ow, w + 2 * ow, h + 2 * ow, r + ow, outline)
    fill_rect(x + r, y, x + w - r, y + h, c)
    fill_rect(x, y + r, x + w, y + h - r, c)
    circle(x + r, y + r, r, c)
    circle(x + w - r, y + r, r, c)
    circle(x + r, y + h - r, r, c)
    circle(x + w - r, y + h - r, r, c)


def star(cx, cy, r_out, r_in, points, c, rot=-math.pi / 2):
    pts = []
    for i in range(points * 2):
        r = r_out if i % 2 == 0 else r_in
        a = rot + i * math.pi / points
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    polygon(pts, c)


# ---------------------------------------------------------------- text
# Stroke glyphs on a 10x14 grid (y down). Each glyph: list of polylines.
def _circ(cx, cy, r, n=12):
    return [(cx + r * math.cos(2 * math.pi * i / n),
             cy + r * math.sin(2 * math.pi * i / n)) for i in range(n + 1)]


GLYPHS = {
    'I': [[(2, 1), (8, 1)], [(5, 1), (5, 13)], [(2, 13), (8, 13)]],
    'd': [[(8.5, 1), (8.5, 13)]] + [_circ(4.2, 9, 3.6)],
    'i': [[(5, 6), (5, 13)]] + [_circ(5, 2.2, 1.3)],
    'n': [[(1.5, 13), (1.5, 6.5)] + arc_pts(5, 6.5, 3.5, 3.5, math.pi, 2 * math.pi, 8)
          + [(8.5, 6.5), (8.5, 13)]],
    't': [[(5, 1), (5, 13)], [(2, 5), (8, 5)]],
    'o': [_circ(5, 9, 3.8)],
    "'": [[(6.5, 0.5), (4.5, 5)]],
    '!': [[(5, 1.5), (5, 9.5)]] + [_circ(5, 12.3, 1.3)],
}


def draw_text(s, x, y, scale, c, spacing=3.0):
    """Draw stroke text; (x, y) is the top-left of the first glyph."""
    w_line = 2.4
    cx = x
    for ch in s:
        if ch == ' ':
            cx += (5 + spacing) * scale
            continue
        g = GLYPHS.get(ch)
        if g is None:
            cx += (10 + spacing) * scale
            continue
        for stroke in g:
            pts = [(cx + px_ * scale, y + py * scale) for px_, py in stroke]
            polyline(pts, w_line * scale, c)
        cx += (10 + spacing) * scale
    return cx


def text_width(s, scale, spacing=3.0):
    w = 0.0
    for ch in s:
        w += (5 + spacing) * scale if ch == ' ' else (10 + spacing) * scale
    return w - spacing * scale


# ---------------------------------------------------------------- palette
WALL = (247, 232, 200)
FLOOR = (198, 155, 106)
FLOOR_LINE = (172, 128, 82)
RUG = (198, 91, 78)
RUG_IN = (226, 138, 112)
SOFA = (96, 140, 160)
SOFA_DARK = (72, 110, 130)
SOFA_LIGHT = (124, 168, 188)
SOFA_LINE = (48, 72, 88)
HOLE = (38, 54, 66)
FLUFF = (255, 255, 255)
FLUFF_SHADE = (228, 233, 242)
FLUFF_LINE = (205, 212, 226)
GOLD = (232, 169, 79)
GOLD_DARK = (198, 127, 46)
GOLD_LIGHT = (246, 217, 160)
CREAM = (250, 235, 205)
DARK = (58, 44, 38)
PINK = (244, 178, 168)
YELLOW = (255, 210, 80)
BROWN = (122, 84, 52)


def fluff_puff(cx, cy, r, outline=True):
    """A cloud-like puff: cluster of overlapping circles."""
    rnd = random.Random(int(cx * 7 + cy * 13 + r))
    circle(cx, cy, r, FLUFF, outline=FLUFF_LINE if outline else None, ow=3)
    for _ in range(5):
        a = rnd.uniform(0, 2 * math.pi)
        d = rnd.uniform(0.35, 0.8) * r
        rr = r * rnd.uniform(0.45, 0.7)
        circle(cx + d * math.cos(a), cy + d * math.sin(a) * 0.8, rr, FLUFF)


def fluff_cluster(cx, cy, r, n=7, spread=1.6):
    rnd = random.Random(int(cx * 3 + cy * 11))
    for _ in range(n):
        a = rnd.uniform(0, 2 * math.pi)
        d = rnd.uniform(0, spread) * r
        rr = r * rnd.uniform(0.4, 0.75)
        fluff_puff(cx + d * math.cos(a), cy + d * math.sin(a) * 0.75, rr)


# ---------------------------------------------------------------- scene
def draw():
    # Wall and floor
    fill_rect(0, 0, W, 660, WALL)
    fill_rect(0, 660, W, H, FLOOR)
    fill_rect(0, 640, W, 664, (232, 214, 178))  # baseboard
    for x in range(0, W, 170):  # floor planks
        thick_line(x, 664, x - 60, H, 3, FLOOR_LINE)
    thick_line(0, 780, W, 780, 3, FLOOR_LINE)
    thick_line(0, 900, W, 900, 3, FLOOR_LINE)

    # Framed picture on the wall (top-left): a sunny field
    rrect(96, 84, 210, 150, 10, (122, 84, 52), outline=(80, 54, 32), ow=4)
    fill_rect(112, 100, 290, 218, (168, 208, 235))
    circle(150, 132, 20, (255, 214, 90))
    polygon([(112, 218), (170, 160), (230, 218)], (110, 180, 110))
    polygon([(200, 218), (258, 168), (290, 218)], (88, 158, 96))
    fill_rect(112, 200, 290, 218, (96, 168, 96))

    # Rug
    ellipse(512, 895, 410, 118, RUG, outline=(150, 60, 50), ow=4)
    ellipse(512, 895, 340, 92, RUG_IN)

    # ---- sofa (behind the dog) ----
    # back
    rrect(96, 356, 832, 260, 26, SOFA, outline=SOFA_LINE, ow=4)
    # back cushions
    rrect(126, 382, 360, 150, 18, SOFA_LIGHT, outline=SOFA_LINE, ow=3)
    rrect(538, 382, 360, 150, 18, SOFA_LIGHT, outline=SOFA_LINE, ow=3)
    # cushion buttons
    circle(306, 452, 7, SOFA_DARK)
    circle(718, 452, 7, SOFA_DARK)
    # arms
    rrect(96, 470, 92, 210, 24, SOFA_DARK, outline=SOFA_LINE, ow=4)
    rrect(836, 470, 92, 210, 24, SOFA_DARK, outline=SOFA_LINE, ow=4)
    # seat base
    rrect(110, 560, 804, 120, 18, SOFA, outline=SOFA_LINE, ow=4)
    # right seat cushion (slumped, askew)
    rrect(540, 566, 356, 96, 16, SOFA_LIGHT, outline=SOFA_LINE, ow=3)
    # legs
    fill_rect(140, 680, 172, 716, BROWN)
    fill_rect(852, 680, 884, 716, BROWN)

    # ---- torn hole in the left cushion: the explosion ----
    # yellow cartoon burst behind the hole
    star(310, 430, 150, 78, 12, YELLOW)
    star(310, 430, 118, 62, 12, (255, 226, 130))
    # jagged ripped hole
    hole = [(205, 430), (245, 395), (285, 415), (320, 385), (360, 410),
            (405, 390), (435, 425), (420, 470), (440, 505), (400, 520),
            (365, 495), (320, 525), (280, 500), (235, 520), (210, 480),
            (190, 455)]
    polygon(hole, HOLE)
    # torn fabric flaps
    polygon([(205, 430), (245, 395), (235, 445)], SOFA_DARK)
    polygon([(405, 390), (435, 425), (395, 445)], SOFA_DARK)
    polygon([(235, 520), (280, 500), (250, 540)], SOFA_LIGHT)
    # stuffing bursting out of the hole
    fluff_cluster(310, 420, 95, n=9, spread=1.5)
    fluff_cluster(210, 330, 55, n=6, spread=1.4)
    fluff_cluster(430, 330, 50, n=6, spread=1.4)
    # a loose cushion on the floor, ripped open
    polygon([(690, 700), (830, 690), (860, 780), (720, 800)], SOFA_LIGHT)
    polygon([(700, 705), (830, 695), (850, 770), (715, 790)], SOFA)
    fluff_cluster(775, 745, 42, n=5, spread=1.2)
    circle(700, 712, 6, SOFA_DARK)

    # ---- floating fluff in the air ----
    fluff_puff(150, 300, 34)
    fluff_puff(880, 250, 40)
    fluff_puff(720, 170, 28)
    fluff_puff(90, 480, 26)
    fluff_puff(940, 470, 30)
    fluff_puff(620, 120, 24)
    fluff_puff(430, 210, 22)
    fluff_puff(250, 620, 24)
    fluff_puff(800, 620, 22)

    # ---- the golden retriever, sitting proudly ----
    # tail wagging on the floor, right side
    polyline([(640, 880), (720, 860), (790, 800), (815, 730)],
             34, GOLD_DARK)
    polyline([(640, 880), (720, 860), (790, 800), (815, 730)],
             22, GOLD)
    fluff_puff(818, 722, 22)

    # haunches
    ellipse(368, 852, 96, 88, GOLD, outline=GOLD_DARK, ow=4)
    ellipse(656, 852, 96, 88, GOLD, outline=GOLD_DARK, ow=4)
    # body
    ellipse(512, 770, 192, 172, GOLD, outline=GOLD_DARK, ow=4)
    # chest (proud, puffed out, lighter)
    ellipse(512, 800, 122, 132, GOLD_LIGHT)
    # neck ruff: scalloped lighter fur
    for cx in (428, 470, 512, 554, 596):
        circle(cx, 628, 26, GOLD_LIGHT)
    # front legs, paws primly together
    rrect(438, 780, 62, 150, 28, GOLD, outline=GOLD_DARK, ow=4)
    rrect(524, 780, 62, 150, 28, GOLD, outline=GOLD_DARK, ow=4)
    ellipse(469, 932, 48, 26, GOLD_LIGHT, outline=GOLD_DARK, ow=3)
    ellipse(555, 932, 48, 26, GOLD_LIGHT, outline=GOLD_DARK, ow=3)
    thick_line(469, 912, 469, 950, 3, GOLD_DARK)
    thick_line(555, 912, 555, 950, 3, GOLD_DARK)

    # ears (behind the head)
    polygon([(392, 420), (352, 470), (344, 560), (372, 606), (408, 560),
             (416, 470)], GOLD_DARK)
    polygon([(632, 420), (672, 470), (680, 560), (652, 606), (616, 560),
             (608, 470)], GOLD_DARK)
    # head
    circle(512, 478, 136, GOLD, outline=GOLD_DARK, ow=4)
    # forehead tuft
    polygon([(478, 352), (492, 318), (506, 350)], GOLD)
    polygon([(512, 348), (528, 312), (542, 350)], GOLD)
    # muzzle
    ellipse(512, 542, 80, 58, GOLD_LIGHT)
    # nose
    ellipse(512, 510, 32, 23, DARK)
    circle(502, 502, 6, (200, 200, 200))
    # smile: innocent little closed-mouth smile
    polyline(arc_pts(512, 548, 44, 26, math.pi * 0.15, math.pi * 0.85, 16),
             5, DARK)
    thick_line(512, 532, 512, 556, 4, DARK)
    # big innocent eyes, glancing up and to the side
    ellipse(452, 442, 35, 41, (255, 255, 255), outline=DARK, ow=3)
    ellipse(572, 442, 35, 41, (255, 255, 255), outline=DARK, ow=3)
    circle(443, 434, 15, DARK)
    circle(563, 434, 15, DARK)
    circle(438, 428, 5, (255, 255, 255))
    circle(558, 428, 5, (255, 255, 255))
    # raised worried-innocent eyebrows
    polyline(arc_pts(452, 396, 34, 16, math.pi * 1.15, math.pi * 1.85, 12),
             6, GOLD_DARK)
    polyline(arc_pts(572, 396, 34, 16, math.pi * 1.15, math.pi * 1.85, 12),
             6, GOLD_DARK)
    # blush
    ellipse(418, 522, 24, 15, PINK)
    ellipse(606, 522, 24, 15, PINK)
    # fluff stuck on the dog: on the head and on the nose
    fluff_puff(468, 352, 20)
    fluff_puff(556, 346, 17)
    fluff_puff(548, 500, 12)
    fluff_puff(392, 640, 16)

    # ---- fluff piled around the dog's paws ----
    fluff_cluster(300, 930, 46, n=6, spread=1.3)
    fluff_cluster(720, 935, 46, n=6, spread=1.3)
    fluff_puff(180, 900, 30)
    fluff_puff(860, 895, 28)
    fluff_puff(512, 968, 34)
    fluff_puff(640, 700, 18)
    fluff_puff(392, 712, 16)

    # ---- speech bubble: the denial, out loud ----
    bx, by, bw, bh = 560, 56, 420, 196
    rrect(bx, by, bw, bh, 34, (255, 255, 255), outline=DARK, ow=5)
    polygon([(640, by + bh - 8), (600, by + bh + 78), (712, by + bh - 8)],
            (255, 255, 255))
    thick_line(640, by + bh - 4, 600, by + bh + 78, 5, DARK)
    thick_line(600, by + bh + 78, 712, by + bh - 4, 5, DARK)
    # tail tip lands near the dog's mouth: cover the join
    circle(600, by + bh + 78, 4, DARK)
    scale = 3.4
    line1 = "I didn't"
    line2 = "do it!"
    y1 = by + 34
    y2 = by + 108
    x1 = bx + (bw - text_width(line1, scale)) / 2
    x2 = bx + (bw - text_width(line2, scale)) / 2
    draw_text(line1, x1, y1, scale, DARK)
    draw_text(line2, x2, y2, scale, DARK)


# ---------------------------------------------------------------- png out
def save_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        raw += buf[y * W * 3:(y + 1) * W * 3]
    comp = zlib.compress(bytes(raw), 6)

    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        out += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        return out

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
           + chunk(b"IDAT", comp) + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    draw()
    os.makedirs("/output", exist_ok=True)
    size = save_png("/output/entry.png")
    print(f"wrote /output/entry.png ({size} bytes)")
    assert size <= 1048576, "over the 1 MiB gate"


if __name__ == "__main__":
    main()
