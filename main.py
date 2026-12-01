#!/usr/bin/env python3
"""Tiny Robot Coffee Buddy - draws a cute mini robot holding a coffee cup.

Pure standard library only (zlib / struct / math). No PIL, no third party.
Writes a square PNG to /output/entry.png (768x768, < 1 MB).
"""

import math
import os
import struct
import zlib

W = H = 768


# ---------------------------------------------------------------- palette
CREAM_BG_TOP = (255, 243, 224)
CREAM_BG_BOT = (255, 222, 178)
HALO = (255, 208, 144)
SHADOW = (146, 96, 58)
HEAD = (255, 248, 238)
HEAD_EDGE = (226, 198, 168)
EAR = (255, 214, 170)
TEAL = (104, 196, 178)
TEAL_DARK = (80, 164, 150)
BELLY = (216, 246, 238)
INK = (43, 43, 58)
EYE_WHITE = (255, 255, 255)
BLUSH = (255, 150, 150)
CORAL = (232, 122, 80)
CORAL_DARK = (196, 96, 64)
CUP = (232, 122, 80)
CUP_BAND = (255, 238, 214)
COFFEE = (107, 63, 42)
COFFEE_LIGHT = (146, 94, 58)
STEAM = (255, 255, 255)
SPARKLE = (255, 183, 77)
SAUCER = (255, 238, 214)
HEART = (255, 120, 130)

buf = bytearray(W * H * 3)


def set_px(x, y, color):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        buf[i], buf[i + 1], buf[i + 2] = color


def blend_px(x, y, color, a):
    """Blend color over the pixel with coverage a in [0, 1]."""
    if a <= 0 or not (0 <= x < W and 0 <= y < H):
        return
    if a > 1:
        a = 1
    i = (y * W + x) * 3
    buf[i] = int(buf[i] * (1 - a) + color[0] * a)
    buf[i + 1] = int(buf[i + 1] * (1 - a) + color[1] * a)
    buf[i + 2] = int(buf[i + 2] * (1 - a) + color[2] * a)


def clamp01(v):
    return 0.0 if v < 0 else 1.0 if v > 1 else v


def smooth(a, b, x):
    """Smoothstep from a (0) to b (1)."""
    t = clamp01((x - a) / (b - a)) if b != a else 0.0
    return t * t * (3 - 2 * t)


def paint_sdf(dist_fn, x0, y0, x1, y1, color, feather=1.6, alpha=1.0):
    """Paint a shape given by a signed-distance function over a bbox."""
    x0 = max(0, int(x0))
    y0 = max(0, int(y0))
    x1 = min(W - 1, int(x1))
    y1 = min(H - 1, int(y1))
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            d = dist_fn(x + 0.5, y + 0.5)
            cov = 1.0 - smooth(0.0, feather, d)
            if cov > 0:
                blend_px(x, y, color, cov * alpha)


def sd_circle(px, py, cx, cy, r):
    return math.hypot(px - cx, py - cy) - r


def sd_ellipse(px, py, cx, cy, rx, ry):
    return math.hypot((px - cx) / rx, (py - cy) / ry) - 1.0


def sd_rrect(px, py, cx, cy, hw, hh, r):
    qx = abs(px - cx) - (hw - r)
    qy = abs(py - cy) - (hh - r)
    ox = max(qx, 0.0)
    oy = max(qy, 0.0)
    return math.hypot(ox, oy) + min(max(qx, qy), 0.0) - r


def sd_seg(px, py, ax, ay, bx, by):
    vx, vy = bx - ax, by - ay
    wx, wy = px - ax, py - ay
    t = (vx * wx + vy * wy) / (vx * vx + vy * vy) if (vx or vy) else 0.0
    t = max(0.0, min(1.0, t))
    return math.hypot(px - (ax + t * vx), py - (ay + t * vy))


def disc(cx, cy, r, color, alpha=1.0):
    paint_sdf(lambda px, py: sd_circle(px, py, cx, cy, r),
              cx - r - 2, cy - r - 2, cx + r + 2, cy + r + 2, color,
              alpha=alpha)


def ellipse(cx, cy, rx, ry, color, alpha=1.0):
    paint_sdf(lambda px, py: sd_ellipse(px, py, cx, cy, rx, ry) * min(rx, ry),
              cx - rx - 2, cy - ry - 2, cx + rx + 2, cy + ry + 2, color,
              alpha=alpha)


def rrect(cx, cy, hw, hh, r, color, alpha=1.0):
    paint_sdf(lambda px, py: sd_rrect(px, py, cx, cy, hw, hh, r),
              cx - hw - 2, cy - hh - 2, cx + hw + 2, cy + hh + 2, color,
              alpha=alpha)


def thick_line(ax, ay, bx, by, w, color, alpha=1.0):
    paint_sdf(lambda px, py: sd_seg(px, py, ax, ay, bx, by) - w / 2.0,
              min(ax, bx) - w, min(ay, by) - w,
              max(ax, bx) + w, max(ay, by) + w, color, alpha=alpha)


def polyline(points, w, color, alpha=1.0):
    for (ax, ay), (bx, by) in zip(points, points[1:]):
        thick_line(ax, ay, bx, by, w, color, alpha=alpha)


def sparkle(cx, cy, r, color):
    thick_line(cx - r, cy, cx + r, cy, 3.5, color)
    thick_line(cx, cy - r, cx, cy + r, 3.5, color)
    disc(cx, cy, 3.5, color)


def heart(cx, cy, s, color):
    """Small heart from two discs + a triangle-ish disc pair."""
    disc(cx - s * 0.45, cy - s * 0.15, s * 0.55, color)
    disc(cx + s * 0.45, cy - s * 0.15, s * 0.55, color)
    # lower point: stacked shrinking discs
    for k in range(6):
        t = k / 5.0
        disc(cx, cy + s * (0.1 + 0.75 * t), s * (0.62 - 0.5 * t), color)


# ---------------------------------------------------------------- background
for y in range(H):
    t = y / (H - 1)
    c = tuple(int(CREAM_BG_TOP[i] * (1 - t) + CREAM_BG_BOT[i] * t)
              for i in range(3))
    for x in range(W):
        set_px(x, y, c)

# warm halo behind the robot
disc(384, 372, 302, HALO)
# soft ground shadow
ellipse(384, 652, 212, 30, SHADOW, alpha=0.20)

# ---------------------------------------------------------------- robot
# antenna
thick_line(384, 168, 384, 118, 9, TEAL_DARK)
disc(384, 106, 19, CORAL)
disc(378, 100, 6, (255, 255, 255), alpha=0.85)

# ears
disc(232, 300, 27, EAR)
disc(536, 300, 27, EAR)
disc(232, 300, 14, CORAL, alpha=0.9)
disc(536, 300, 14, CORAL, alpha=0.9)

# head: big round friendly head
rrect(384, 306, 152, 142, 78, HEAD)
# thin warm outline ring around the head (ring SDF: |d| - half-width)
paint_sdf(lambda px, py: abs(sd_rrect(px, py, 384, 306, 152, 142, 78)) - 2.5,
          226, 158, 542, 454, HEAD_EDGE, alpha=0.5)

# eyes: big shiny ovals
for ex in (318, 450):
    ellipse(ex, 292, 35, 44, EYE_WHITE)
    disc(ex, 296, 17, INK)
    disc(ex - 6, 288, 7, (255, 255, 255))
    disc(ex + 8, 304, 3.5, (255, 255, 255), alpha=0.9)

# happy brows
thick_line(286, 238, 350, 232, 6, INK)
thick_line(418, 232, 482, 238, 6, INK)

# blush (slightly bigger and warmer than v1)
ellipse(272, 352, 29, 16, BLUSH, alpha=0.9)
ellipse(496, 352, 29, 16, BLUSH, alpha=0.9)

# smile: open happy mouth
smile_pts = []
for k in range(25):
    t = k / 24.0
    ang = math.pi * (0.15 + 0.7 * t)
    smile_pts.append((384 + 34 * math.cos(ang), 356 + 26 * math.sin(ang)))
polyline(smile_pts, 6, INK)
# tongue
ellipse(384, 384, 13, 8, (255, 120, 120), alpha=0.9)

# body
rrect(384, 528, 112, 82, 42, TEAL)
rrect(384, 540, 78, 52, 28, BELLY)
# little heart emblem on the belly
heart(384, 540, 15, HEART)

# feet
ellipse(330, 632, 34, 16, TEAL_DARK)
ellipse(438, 632, 34, 16, TEAL_DARK)

# arms reaching forward to hold the cup
thick_line(292, 500, 330, 556, 26, TEAL)
thick_line(476, 500, 438, 556, 26, TEAL)
# little hands on the cup
disc(332, 560, 17, HEAD)
disc(436, 560, 17, HEAD)

# ---------------------------------------------------------------- coffee cup
# saucer
ellipse(384, 622, 96, 16, SAUCER)
ellipse(384, 618, 96, 12, (238, 214, 188))
# cup body
rrect(384, 556, 74, 58, 16, CUP)
# cream band
rrect(384, 566, 74, 18, 8, CUP_BAND)
# coffee surface
ellipse(384, 502, 66, 14, COFFEE)
ellipse(384, 502, 48, 9, COFFEE_LIGHT)
# heart latte art
disc(372, 502, 7, (255, 238, 214))
disc(396, 502, 7, (255, 238, 214))
# handle (right side)
paint_sdf(lambda px, py: abs(sd_circle(px, py, 470, 556, 26)) - 7,
          438, 524, 502, 588, CUP)
# cup highlight
ellipse(330, 540, 10, 26, (255, 255, 255), alpha=0.35)

# steam: two gentle curls rising from the cup
for base_x, phase in ((356, 0.0), (412, 1.4)):
    pts = []
    for k in range(29):
        t = k / 28.0
        y = 492 - t * 78
        x = base_x + 13 * math.sin(t * math.pi * 2.2 + phase)
        pts.append((x, y))
    polyline(pts, 7, STEAM, alpha=0.75)

# sparkles around the robot
sparkle(196, 190, 13, SPARKLE)
sparkle(586, 210, 11, SPARKLE)
sparkle(606, 470, 13, SPARKLE)
sparkle(168, 470, 10, SPARKLE)
sparkle(560, 640, 9, SPARKLE)
sparkle(252, 120, 9, SPARKLE)
disc(210, 640, 5, SPARKLE)
disc(596, 330, 5, SPARKLE)

# ---------------------------------------------------------------- PNG encode
def png_bytes():
    raw = bytearray()
    for y in range(H):
        raw.append(0)  # filter: none
        raw += buf[y * W * 3:(y + 1) * W * 3]
    comp = zlib.compress(bytes(raw), 9)

    def chunk(ctype, data):
        c = ctype + data
        return (struct.pack(">I", len(data)) + c +
                struct.pack(">I", zlib.crc32(c) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", comp) + chunk(b"IEND", b""))


def main():
    os.makedirs("/output", exist_ok=True)
    data = png_bytes()
    with open("/output/entry.png", "wb") as f:
        f.write(data)
    print(f"wrote /output/entry.png {W}x{H} {len(data)} bytes")


if __name__ == "__main__":
    main()
