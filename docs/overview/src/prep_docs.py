"""Prepare the repo copies of the overview pictures and report the printed volume.

    python prep_docs.py <scratch overview dir> <repo dir>
"""
import os
import re
import shutil
import subprocess
import sys

O, REPO = sys.argv[1], sys.argv[2]
PAPER = "#ebe8e2"
DOCS = os.path.join(REPO, "docs", "overview")
os.makedirs(DOCS, exist_ok=True)

# 1. a standalone copy of the page for the screenshot, forced to the light theme
page = open(os.path.join(O, "page", "index.html"), encoding="utf8").read()
head = ('<!doctype html><html data-theme="light"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<style>body{margin:0;font:14px system-ui}img{max-width:100%}</style></head><body>')
open(os.path.join(O, "page", "shot.html"), "w", encoding="utf8").write(head + page + "</body></html>")

# 2. pictures: flatten the transparent ones onto the page colour so they read on any background
for name in ("case", "exploded", "finished"):
    subprocess.run(["magick", os.path.join(O, "page", "img", name + ".png"), "-background", PAPER,
                    "-alpha", "remove", "-alpha", "off", "-bordercolor", PAPER, "-border", "24",
                    os.path.join(DOCS, name + ".png")], check=True)
svg = open(os.path.join(O, "page", "img", "layout.svg"), encoding="utf8").read()
svg = re.sub(r"(<svg\b[^>]*>)", r'\1\n<rect x="-1" y="-1" width="68" height="42" fill="#f0ead8"/>', svg, count=1)
open(os.path.join(DOCS, "board-layout.svg"), "w", encoding="utf8", newline="\n").write(svg)
for name in ("assembly.mp4", "assembly.gif"):
    shutil.copyfile(os.path.join(O, "video", name), os.path.join(DOCS, name))

# 3. printed volume of each part (signed tetrahedra), for a filament estimate
sys.path.insert(0, os.path.join(REPO, "enclosure", "v3"))
import export as E

total = 0.0
for part in ("box", "lid", "mount_pole", "mount_wall"):
    v = 0.0
    for a, b, c in E.read_stl(os.path.join(REPO, "enclosure", "v3", part + ".stl")):
        v += (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0])
              + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6.0
    print("%-11s %6.1f cm3 solid" % (part, abs(v) / 1000))
    if part != "mount_wall":
        total += abs(v) / 1000
print("box + lid + pole mount: %.1f cm3 solid, %.0f g of ASA if printed solid (1.07 g/cm3)" % (total, total * 1.07))
print(sorted(os.listdir(DOCS)))
