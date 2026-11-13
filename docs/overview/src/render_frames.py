"""Render the animation frames, one OpenSCAD process per frame, several at a time.

    python render_frames.py binstl <enclosure/v3 dir>   convert the case meshes to binary STL (loads faster)
    python render_frames.py frames <count> [size] [workers] [first] [last]
"""
import os
import struct
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
OPENSCAD = "C:/Program Files/OpenSCAD/openscad.com"


def binstl(src_dir):
    sys.path.insert(0, src_dir)
    import export as E
    out = os.path.join(HERE, "stl")
    os.makedirs(out, exist_ok=True)
    for name in ("box", "lid", "mount_pole"):
        tris = E.read_stl(os.path.join(src_dir, name + ".stl"))
        with open(os.path.join(out, name + ".stl"), "wb") as fh:
            fh.write(b"binary".ljust(80, b" "))
            fh.write(struct.pack("<I", len(tris)))
            for a, b, c in tris:
                fh.write(struct.pack("<12fH", 0, 0, 0, *a, *b, *c, 0))
        print(name, len(tris))


def frame(args):
    i, n, size = args
    out = os.path.join(HERE, os.environ.get("FRAMES_DIR", "frames"), "f_%04d.png" % i)
    if os.path.exists(out) and os.path.getsize(out) > 0:
        return i, 0.0
    t = time.time()
    subprocess.run([OPENSCAD, "-D", "t0=%.6f" % (i / (n - 1)), "-D", "tspan=0",
                    "--colorscheme=Metallic", "--imgsize=%d,%d" % (size, size),
                    "--camera=0,0,0,0,0,0,900", "--projection=p", "-o", out,
                    os.path.join(HERE, "anim.scad")], capture_output=True)
    return i, time.time() - t


if __name__ == "__main__":
    if sys.argv[1] == "binstl":
        binstl(sys.argv[2])
    else:
        n = int(sys.argv[2])
        size = int(sys.argv[3]) if len(sys.argv) > 3 else 1440
        workers = int(sys.argv[4]) if len(sys.argv) > 4 else 6
        first = int(sys.argv[5]) if len(sys.argv) > 5 else 0
        last = int(sys.argv[6]) if len(sys.argv) > 6 else n - 1
        os.makedirs(os.path.join(HERE, os.environ.get("FRAMES_DIR", "frames")), exist_ok=True)
        t = time.time()
        with ThreadPoolExecutor(workers) as pool:
            done = list(pool.map(frame, [(i, n, size) for i in range(first, last + 1)]))
        print("frames %d..%d in %.0f s" % (first, last, time.time() - t))
