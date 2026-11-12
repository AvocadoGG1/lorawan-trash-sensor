"""Write the manufacturing files for the board into hardware/fab/.

Gerbers, drill, placement, STEP, 3D renders, schematic PDF and the BOM
(built from design.py). Run with any Python 3:  python export.py

KiCad is found through KICAD_HOME, then the two usual install folders.
"""
import csv
import os
import shutil
import subprocess
import sys
import zipfile

import design

HERE = os.path.dirname(os.path.abspath(__file__))
KDIR = os.path.normpath(os.path.join(HERE, "..", "kicad"))
FAB = os.path.normpath(os.path.join(HERE, "..", "fab"))
PCB = os.path.join(KDIR, design.PROJECT + ".kicad_pcb")
SCH = os.path.join(KDIR, design.PROJECT + ".kicad_sch")
NAME = "%s-rev%s" % (design.PROJECT, design.REV)


def find_cli():
    homes = [os.environ.get("KICAD_HOME"), "C:/Program Files/KiCad/10.0",
             os.path.expandvars("%LOCALAPPDATA%/Programs/KiCad/10.0")]
    for h in homes:
        if h and os.path.exists(os.path.join(h, "bin", "kicad-cli.exe")):
            return os.path.join(h, "bin", "kicad-cli.exe")
    found = shutil.which("kicad-cli")
    if found:
        return found
    sys.exit("kicad-cli not found; set KICAD_HOME")


CLI = find_cli()


def cli(*args):
    r = subprocess.run([CLI] + list(args), capture_output=True, text=True, timeout=600)
    if r.returncode != 0:
        sys.exit("kicad-cli %s failed:\n%s%s" % (" ".join(args[:3]), r.stdout, r.stderr))
    return r.stdout


def gerbers():
    out = os.path.join(FAB, "gerbers")
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    layers = "F.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts"
    cli("pcb", "export", "gerbers", "--layers", layers, "--no-protel-ext",
        "--subtract-soldermask", "-o", out + os.sep, PCB)
    cli("pcb", "export", "drill", "--format", "excellon", "--excellon-units", "mm",
        "--excellon-separate-th", "--generate-map", "--map-format", "pdf",
        "-o", out + os.sep, PCB)
    zpath = os.path.join(FAB, NAME + "-gerbers.zip")
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(os.listdir(out)):
            if not f.endswith(".pdf"):
                z.write(os.path.join(out, f), f)
    return sorted(os.listdir(out))


def placement():
    path = os.path.join(FAB, NAME + "-pos.csv")
    cli("pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "both",
        "--exclude-dnp", "-o", path, PCB)
    return path


def bom():
    groups = {}
    for p in design.PARTS:
        if not p["bom"]:
            continue
        key = (p["mpn"] or p["value"], p["fp"], p["dnp"])
        groups.setdefault(key, []).append(p)

    def refkey(r):
        head = r.rstrip("0123456789")
        return head, int(r[len(head):] or 0)

    rows = []
    for parts in groups.values():
        p = parts[0]
        refs = sorted((q["ref"] for q in parts), key=refkey)
        rows.append([" ".join(refs), len(refs), p["value"], p["fp"].split(":")[1],
                     p["mfr"], p["mpn"], p["desc"], "DNP" if p["dnp"] else ""])
    rows.sort(key=lambda r: (r[7], refkey(r[0].split()[0])))
    path = os.path.join(FAB, NAME + "-bom.csv")
    with open(path, "w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow(["Reference", "Qty", "Value", "Footprint", "Manufacturer", "MPN", "Description", "DNP"])
        w.writerows(rows)
        w.writerow([])
        w.writerow(["Off-board items (not soldered)"])
        w.writerow(["Item", "Qty", "", "", "Manufacturer", "MPN", "Description", ""])
        for item, mfr, mpn, desc, qty in design.OFF_BOARD:
            w.writerow([item, qty, "", "", mfr, mpn, desc, ""])
    return path, len(rows)


def main():
    os.makedirs(FAB, exist_ok=True)
    files = gerbers()
    print("gerbers + drill:", len(files), "files")
    print("placement:", os.path.basename(placement()))
    cli("pcb", "export", "step", "--subst-models", "--force", "-o", os.path.join(FAB, NAME + ".step"), PCB)
    print("step: ok")
    for side in ("top", "bottom"):
        cli("pcb", "render", "--side", side, "--quality", "high", "--background", "opaque",
            "-w", "1600", "--height", "1000", "-o", os.path.join(FAB, "%s-%s.png" % (NAME, side)), PCB)
    print("renders: ok")
    cli("sch", "export", "pdf", "-o", os.path.join(FAB, NAME + "-schematic.pdf"), SCH)
    print("schematic pdf: ok")
    path, n = bom()
    print("bom:", n, "lines ->", os.path.basename(path))


if __name__ == "__main__":
    main()
