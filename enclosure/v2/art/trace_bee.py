"""Trace the RecyKOOL bee into SVG line art for the enclosure engraving.

Source: the standalone bee (no lettering, both hands visible) from the
Ambassadors site: PythonPrograms/Webpage for Ambassadors/public/images/
recykool-bee-wave-transparent.png. It's mirrored to match the logo pose.
Outputs bee_lines.svg (dark outlines = engraved) and bee_silhouette.svg.

    uv pip install potracer pillow numpy
    python trace_bee.py
"""
from pathlib import Path

import numpy as np
import potrace
from PIL import Image, ImageOps

SRC = Path.home() / "PythonPrograms/Webpage for Ambassadors/public/images/recykool-bee-wave-transparent.png"
OUT = Path(__file__).parent

img = ImageOps.mirror(Image.open(SRC).convert("RGBA"))
img = img.crop(img.getchannel("A").point(lambda a: 255 if a > 128 else 0).getbbox())
c = np.array(img).astype(int)
r, g, b, al = c[..., 0], c[..., 1], c[..., 2], c[..., 3]
lum = 0.299 * r + 0.587 * g + 0.114 * b
solid = al > 128
dark = solid & (lum < 75)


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
    print(path.name, len(plist), "curves", w, "x", h)


to_svg(dark, OUT / "bee_lines.svg")
to_svg(solid, OUT / "bee_silhouette.svg")
