"""Trace the RecyKOOL bee into SVG line art for the enclosure engraving.

Source: PythonPrograms/recyKOOLAnimation/RecyKOOLBee(1).png (4096 px logo).
Outputs bee_lines.svg (dark outlines = engraved) and bee_silhouette.svg.

    uv pip install potracer pillow numpy
    python trace_bee.py
"""
from pathlib import Path

import numpy as np
import potrace
from PIL import Image

SRC = Path.home() / "PythonPrograms/recyKOOLAnimation/RecyKOOLBee(1).png"
OUT = Path(__file__).parent

im = np.array(Image.open(SRC).convert("RGBA")).astype(int)
c = im[680:3120, 2330:3880]                      # crop to the bee
r, g, b, al = c[..., 0], c[..., 1], c[..., 2], c[..., 3]
lum = 0.299 * r + 0.587 * g + 0.114 * b
solid = al > 128
dark = solid & (lum < 75)

# cut away the "KOOL" lettering that overlaps the bee's lower-left
yy, xx = np.mgrid[0 : dark.shape[0], 0 : dark.shape[1]]
cut = ((xx < 262) & (yy > 1125)) | ((xx < 445) & (yy > 1925))
dark &= ~cut
solid &= ~cut


def shrink(m, f=3):
    h, w = m.shape[0] // f * f, m.shape[1] // f * f
    return m[:h, :w].reshape(h // f, f, w // f, f).mean(axis=(1, 3)) > 0.5


def to_svg(mask, path):
    # potracer traces dark (False) pixels, so invert: True in mask = filled
    plist = potrace.Bitmap(~mask).trace(turdsize=6, alphamax=1.0, opticurve=True, opttolerance=0.3)
    h, w = mask.shape
    d = []
    for curve in plist:
        p = curve.start_point
        d.append(f"M{p.x:.2f},{p.y:.2f}")
        for seg in curve.segments:
            if seg.is_corner:
                d.append(f"L{seg.c.x:.2f},{seg.c.y:.2f}L{seg.end_point.x:.2f},{seg.end_point.y:.2f}")
            else:
                d.append(
                    f"C{seg.c1.x:.2f},{seg.c1.y:.2f} {seg.c2.x:.2f},{seg.c2.y:.2f} "
                    f"{seg.end_point.x:.2f},{seg.end_point.y:.2f}"
                )
        d.append("Z")
    path.write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
        f'<path fill-rule="evenodd" d="{"".join(d)}"/></svg>'
    )


to_svg(shrink(dark), OUT / "bee_lines.svg")
to_svg(shrink(solid), OUT / "bee_silhouette.svg")
