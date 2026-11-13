"""Compose the promo video: dark background, soft shadow, the rendered frames and the titles.

    python compose_promo.py              all frames -> promo_out/, then encode ../promo.mp4
    python compose_promo.py 40 150 300   only these final frame numbers, for a look

Needs the frames from render_promo.py in promo_frames/ (2880 x 1620), Pillow, numpy and ffmpeg.
The shot lengths and the shot 4 camera path below must match promo.scad.
"""
import math
import os
import subprocess
import sys
from functools import lru_cache
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "promo_frames")
OUT = os.path.join(HERE, "promo_out")
W, H, FPS = 1920, 1080, 24
SHOTS = [(1, 3.5), (2, 5.5), (3, 3.5), (4, 7.5), (5, 4.0)]      # shot, seconds
NX = 10                                                        # crossfade, frames
N = [int(round(s * FPS)) for _, s in SHOTS]
START = [sum(N[:i]) - i * NX for i in range(len(N))]
TOTAL = START[-1] + N[-1]
KEY = (170, 170, 255)                                          # OpenSCAD "Metallic" background
WHITE, MUTED, YELLOW = (244, 245, 246), (166, 175, 185), (246, 195, 36)
FONT = "C:/Windows/Fonts/bahnschrift.ttf"


def clamp(x):
    return 0.0 if x < 0 else 1.0 if x > 1 else x


def ss(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def ease(p):
    return 1 - (1 - clamp(p)) ** 3


def mix(a, b, k):
    return a + (b - a) * k


@lru_cache(None)
def font(size, weight):
    f = ImageFont.truetype(FONT, size)
    try:
        f.set_variation_by_name(weight)
    except Exception:
        pass
    return f


@lru_cache(None)
def sprite(text, size, weight, color, tracking=0):
    f = font(size, weight)
    asc, desc = f.getmetrics()
    if tracking == 0:
        w = int(f.getlength(text)) + 10
    else:
        widths = [f.getlength(ch) for ch in text]
        w = int(sum(widths) + tracking * (len(text) - 1)) + 10
    img = Image.new("RGBA", (w, asc + desc + 10), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if tracking == 0:
        d.text((4, 4), text, font=f, fill=color + (255,))
    else:
        x = 4.0
        for ch, cw in zip(text, widths):
            d.text((x, 4), ch, font=f, fill=color + (255,))
            x += cw + tracking
    return img


def put(layer, img, x, y, alpha=1.0):
    if alpha <= 0.004:
        return
    if alpha < 0.996:
        img = img.copy()
        img.putalpha(img.getchannel("A").point(lambda v: int(v * alpha)))
    layer.alpha_composite(img, (max(0, int(round(x))), max(0, int(round(y)))))


def text(layer, tau, t0, s, x, y, size, weight="Regular", color=WHITE, tracking=0, out=None, slide=26):
    p = (tau - t0) / 0.5
    a = clamp(p)
    if out is not None:
        a *= 1 - clamp((tau - out) / 0.35)
    put(layer, sprite(s, size, weight, color, tracking), x + (1 - ease(p)) * slide, y, a)


def block(w, h, color, alpha=255):
    return Image.new("RGBA", (max(1, int(w)), max(1, int(h))), color + (alpha,))


# ---------------------------------------------------------------- overlays
def ov1(L, tau, u):
    x = 150
    put(L, block(96 * ease((tau - 0.3) / 0.6), 8, YELLOW), x + 4, 360, clamp((tau - 0.3) / 0.3))
    text(L, tau, 0.45, "RecyKOOL", x, 384, 140, "Bold")
    text(L, tau, 0.8, "FILL SENSOR", x + 6, 548, 42, "SemiBold", YELLOW, 14)
    text(L, tau, 1.4, "Knows when the bins are full.", x + 4, 626, 42, "SemiLight", (214, 219, 224))


ITEMS = [("LoRaWAN radio", "RAK3172 module, US915"),
         ("4400 mAh battery", "charges over USB-C or a small solar panel"),
         ("Waterproof ultrasonic probe", "measures from 3 cm to 4.5 m"),
         ("Gasketed case with a sun shade", "printed in ASA or PETG")]


def ov2(L, tau, u):
    x = 985
    text(L, tau, 0.6, "WHAT'S INSIDE", x, 236, 30, "SemiBold", YELLOW, 8)
    for i, (head, sub) in enumerate(ITEMS):
        t0, y = 1.3 + 0.8 * i, 318 + i * 132
        put(L, block(14, 14, YELLOW), x + 2, y + 28, clamp((tau - t0) / 0.3))
        text(L, tau, t0, head, x + 40, y, 50, "SemiBold")
        text(L, tau, t0 + 0.12, sub, x + 42, y + 66, 31, "Regular", MUTED)


def ov3(L, tau, u):
    x = 150
    text(L, tau, 0.4, "THE BOARD", x + 4, 318, 30, "SemiBold", YELLOW, 8)
    text(L, tau, 0.55, "Custom rev A board", x, 370, 84, "Bold")
    for i, s in enumerate(["66 \u00d7 40 mm, two layers", "Radio, charger and sensor power switch on board",
                           "Sleeps between readings"]):
        text(L, tau, 1.0 + 0.25 * i, s, x + 4, 496 + i * 54, 35, "Regular", MUTED)


def project4(u, p):
    """Screen position of scene point p in shot 4 (same camera path as promo.scad)."""
    k = ss((u - 0.02) / 0.48)
    rx, rz = math.radians(mix(99, 77, k)), math.radians(mix(30, 36, k) + 5 * u)
    dist = mix(700, 9200, k)
    tgt = [mix(70, -150, k), mix(60, -320, k), mix(-40, -1250, k)]
    x, y, z = p[0] - tgt[0], p[1] - tgt[1], p[2] - tgt[2]
    x, y = x * math.cos(rz) + y * math.sin(rz), -x * math.sin(rz) + y * math.cos(rz)
    y, z = y * math.cos(rx) + z * math.sin(rx), -y * math.sin(rx) + z * math.cos(rx)
    x, y = x + mix(0, 760, k), y + mix(0, -40, k)
    f = (H / 2) / math.tan(math.radians(22.5 / 2))
    return W / 2 + x / (dist - z) * f, H / 2 - y / (dist - z) * f


def ov4(L, tau, u):
    x = 150
    text(L, tau, 0.4, "Mounts above the bins.", x, 800, 66, "Bold", WHITE, out=2.8)
    text(L, tau, 0.75, "Nothing goes inside them.", x, 880, 66, "Bold", YELLOW, out=2.8)

    t0 = 3.3
    if tau > t0:
        a = clamp((tau - t0) / 0.5)
        pct = 30 + 55 * ss((u - 0.45) / 0.47)
        dist_mm = int(round((2376 - pct / 100 * 1140) / 10.0)) * 10
        text(L, tau, t0, "FILL LEVEL", x + 4, 262, 30, "SemiBold", YELLOW, 8)
        num = sprite("%d" % round(pct), 210, "Bold", WHITE)
        put(L, num, x, 296, a)
        put(L, sprite("%", 96, "SemiBold", MUTED), x + num.width + 6, 398, a)
        put(L, block(470, 12, (255, 255, 255), 40), x + 4, 560, a)
        put(L, block(470 * pct / 100, 12, YELLOW), x + 4, 560, a)
        put(L, block(3, 26, (255, 255, 255), 200), x + 4 + 470 * 0.8, 553, a)
        text(L, tau, t0 + 0.15, "%d mm down to the trash" % dist_mm, x + 4, 598, 34, "Regular", MUTED)
        if pct < 80:
            text(L, tau, t0 + 0.3, "Reports every 15 minutes over LoRaWAN", x + 4, 648, 34, "Regular", MUTED)
        else:
            put(L, sprite("Nearly full: now reports every 5 minutes", 34, "SemiBold", YELLOW), x + 4, 648, a)

        # label that follows the sensor
        a2 = clamp((tau - 3.7) / 0.5)
        if a2 > 0:
            px, py = project4(u, (60, 45, 12))
            ring = Image.new("RGBA", (150, 150), (0, 0, 0, 0))
            ImageDraw.Draw(ring).ellipse((6, 6, 143, 143), outline=YELLOW + (255,), width=4)
            put(L, ring, px - 75, py - 75, a2)
            lab = sprite("RecyKOOL sensor", 36, "SemiBold", WHITE)
            lx = px - 75 - 46 - lab.width
            put(L, block(40, 3, YELLOW), px - 75 - 42, py - 1, a2)
            put(L, lab, lx, py - 40, a2)
            sub = sprite("2.4 m above the ground", 27, "Regular", MUTED)
            put(L, sub, px - 75 - 46 - sub.width, py + 6, a2)


def ov5(L, tau, u):
    x = 1040
    put(L, block(96 * ease((tau - 0.3) / 0.6), 8, YELLOW), x + 4, 292, clamp((tau - 0.3) / 0.3))
    text(L, tau, 0.4, "RecyKOOL", x, 312, 156, "Bold")
    text(L, tau, 0.7, "FILL SENSOR \u00b7 REV A", x + 6, 492, 40, "SemiBold", YELLOW, 10)
    text(L, tau, 1.1, "Open design: board, case and firmware", x + 4, 590, 40, "Regular", (214, 219, 224))
    text(L, tau, 1.35, "About $95 in parts", x + 4, 646, 40, "Regular", (214, 219, 224))
    text(L, tau, 1.9, "Design preview. Not built or tested yet.", x + 4, 742, 30, "Regular", MUTED)


OVERLAYS = {1: ov1, 2: ov2, 3: ov3, 4: ov4, 5: ov5}


# ---------------------------------------------------------------- frames
@lru_cache(None)
def background():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((xx - W * 0.5) / (W * 0.64)) ** 2 + ((yy - H * 0.46) / (H * 0.8)) ** 2)
    k = np.clip(r / 1.22, 0, 1)[..., None]
    k = k * k * (3 - 2 * k)                      # eases out, so the corners show no edge
    bg = np.array([48, 56, 66], np.float32) * (1 - k) + np.array([9, 11, 14], np.float32) * k
    bg += np.random.default_rng(7).uniform(-1.3, 1.3, (H, W, 1)).astype(np.float32)   # hides banding
    return bg


def load_fg(shot, i):
    a = np.asarray(Image.open(os.path.join(SRC, "s%d_%04d.png" % (shot, i))).convert("RGB"))
    mask = ~((a[..., 0] == KEY[0]) & (a[..., 1] == KEY[1]) & (a[..., 2] == KEY[2]))
    rgb = np.asarray(Image.fromarray(a * mask[..., None].astype(np.uint8)).resize((W, H), Image.LANCZOS), np.float32)
    al = np.asarray(Image.fromarray(mask.astype(np.uint8) * 255).resize((W, H), Image.LANCZOS), np.float32) / 255
    return rgb, al


def compose(si, i):
    shot, n = SHOTS[si][0], N[si]
    u, tau = i / (n - 1), i / FPS
    rgb, al = load_fg(shot, i)
    frame = background().copy()
    shadow = 0.55 if shot != 4 else 0.55 * (1 - ss((u - 0.02) / 0.3))
    if shadow > 0.01:
        blur = np.asarray(Image.fromarray((al * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(34)),
                          np.float32) / 255
        blur = np.roll(blur, 40, axis=0)
        blur[:40] = 0
        frame *= (1 - shadow * blur)[..., None]
    frame = frame * (1 - al)[..., None] + rgb
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    OVERLAYS[shot](layer, tau, u)
    ov = np.asarray(layer, np.float32)
    oa = ov[..., 3:4] / 255
    return frame * (1 - oa) + ov[..., :3] * oa


def render(g):
    parts = [(si, g - START[si]) for si in range(len(N)) if 0 <= g - START[si] < N[si]]
    if len(parts) == 1:
        f = compose(*parts[0])
    else:
        w = ss((parts[1][1] + 0.5) / NX)
        f = compose(*parts[0]) * (1 - w) + compose(*parts[1]) * w
    f *= min(1.0, (g + 1) / (0.4 * FPS), (TOTAL - g) / (0.6 * FPS))        # fade from and to black
    Image.fromarray(np.clip(f + 0.5, 0, 255).astype(np.uint8)).save(os.path.join(OUT, "p_%04d.png" % g),
                                                                    compress_level=1)
    return g


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    picks = [int(a) for a in sys.argv[1:]]
    with Pool(6) as pool:
        pool.map(render, picks or range(TOTAL))
    print("frames:", len(picks) or TOTAL, "of", TOTAL)
    if not picks:
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-framerate", str(FPS),
                        "-i", os.path.join(OUT, "p_%04d.png"), "-c:v", "libx264", "-crf", "17",
                        "-preset", "slow", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                        os.path.join(HERE, "..", "promo.mp4")], check=True)
        print("wrote ../promo.mp4, %.1f s" % (TOTAL / FPS))
