"""Render board layers to a PNG for a quick look (needs PyMuPDF: py -3 viewpcb.py out.png [layers])."""
import os
import subprocess
import sys
import tempfile

import fitz

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "..", "kicad", "trash-sensor-node.kicad_pcb")
CLI = "C:/Program Files/KiCad/10.0/bin/kicad-cli.exe"
out = sys.argv[1]
layers = sys.argv[2] if len(sys.argv) > 2 else "B.Cu,F.Cu,F.SilkS,Edge.Cuts"
zoom = float(sys.argv[3]) if len(sys.argv) > 3 else 6.0
with tempfile.TemporaryDirectory() as tmp:
    svg = os.path.join(tmp, "b.svg")
    subprocess.run([CLI, "pcb", "export", "svg", "--layers", layers, "--mode-single", "--page-size-mode", "2",
                    "--exclude-drawing-sheet", "-o", svg, PCB], check=True, capture_output=True)
    doc = fitz.open(svg)
    pix = doc[0].get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
    pix.save(out)
    print(out, pix.width, pix.height)
