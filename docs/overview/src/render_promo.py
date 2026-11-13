"""Render the promo frames: one OpenSCAD process per frame, several at a time.

    python render_promo.py <width> <height> <workers> [test]
"test" renders five evenly spaced frames per shot into promo_test/ instead of everything.
"""
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
OPENSCAD = "C:/Program Files/OpenSCAD/openscad.com"
FPS = 24
SHOTS = [(1, 3.5), (2, 5.5), (3, 3.5), (4, 7.5), (5, 4.0)]     # shot number, seconds
# PROMO_ONLY=1,2 renders only those shots and overwrites their frames
ONLY = [int(x) for x in os.environ.get("PROMO_ONLY", "").split(",") if x]


def job(args):
    shot, i, n, w, h, out = args
    path = os.path.join(out, "s%d_%04d.png" % (shot, i))
    if os.path.exists(path) and os.path.getsize(path) > 0 and not ONLY:
        return
    subprocess.run([OPENSCAD, "-D", "shot=%d" % shot, "-D", "u=%.6f" % (i / (n - 1)),
                    "--colorscheme=Metallic", "--imgsize=%d,%d" % (w, h),
                    "--camera=0,0,0,0,0,0,900", "--projection=p", "-o", path,
                    os.path.join(HERE, "promo.scad")], capture_output=True)


if __name__ == "__main__":
    w, h, workers = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
    test = len(sys.argv) > 4
    out = os.path.join(HERE, "promo_test" if test else "promo_frames")
    os.makedirs(out, exist_ok=True)
    jobs = []
    for shot, secs in SHOTS:
        if ONLY and shot not in ONLY:
            continue
        n = int(round(secs * FPS))
        idx = [0, n // 4, n // 2, 3 * n // 4, n - 1] if test else range(n)
        jobs += [(shot, i, n, w, h, out) for i in idx]
    t = time.time()
    with ThreadPoolExecutor(workers) as pool:
        list(pool.map(job, jobs))
    print("%d frames in %.0f s" % (len(jobs), time.time() - t))
