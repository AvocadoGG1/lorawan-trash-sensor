"""A small grid router for two-layer boards.

The board is sampled on a 0.1 mm grid. For every copper object the grid
remembers which net owns the cells around it, inflated by clearance plus half
the width of the track that is about to be routed, so a cell is usable by a
net when it is free or already owned by that net. Paths are found with A*
over (layer, x, y, heading); heading is part of the state so that turns can
be priced and acute angles forbidden.

The search itself is in astar.c, built on first use when gcc is available.
Without a compiler the pure-Python version below is used: same result, but
tens of times slower.

Run inside KiCad's Python (needs numpy only).
"""
import ctypes
import heapq
import math
import os
import shutil
import subprocess

import numpy as np

PITCH = 0.1
CLR = 0.2            # routing clearance (the DRC minimum is 0.15)
W_SIG = 0.2
W_PWR = 0.3
W_WIDE = 0.5
VIA_D = 0.6
VIA_DRILL = 0.3
EDGE_CLR = 0.4
HOLE_CLR = 0.35

KINDS = {"sig": CLR + W_SIG / 2, "pwr": CLR + W_PWR / 2,
         "wide": CLR + W_WIDE / 2, "via": CLR + VIA_D / 2}
WIDTH = {"sig": W_SIG, "pwr": W_PWR, "wide": W_WIDE}
MAXINFL = max(KINDS.values())

DIRS = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]
STEP = [1.0, 1.41421356] * 4
TURN_COST = {0: 0.0, 1: 0.7, 2: 3.0}     # by 45 degree steps; sharper is forbidden

HERE = os.path.dirname(os.path.abspath(__file__))


def _load_c():
    src = os.path.join(HERE, "astar.c")
    out = os.path.join(HERE, "build", "astar.dll" if os.name == "nt" else "astar.so")
    try:
        if not os.path.exists(out) or os.path.getmtime(out) < os.path.getmtime(src):
            gcc = os.environ.get("CC") or shutil.which("gcc") or "C:/msys64/ucrt64/bin/gcc.exe"
            os.makedirs(os.path.dirname(out), exist_ok=True)
            env = dict(os.environ)
            env["PATH"] = os.path.dirname(gcc) + os.pathsep + env.get("PATH", "")
            subprocess.run([gcc, "-O2", "-shared", "-static-libgcc", "-o", out, src],
                           check=True, capture_output=True, env=env)
        lib = ctypes.CDLL(out)
        fn = lib.route_astar
        fn.restype = ctypes.c_int
        fn.argtypes = ([ctypes.c_void_p] * 4 + [ctypes.c_int] * 2 + [ctypes.c_void_p, ctypes.c_int] * 2
                       + [ctypes.c_int] * 4 + [ctypes.c_float] * 5 + [ctypes.c_int, ctypes.c_void_p, ctypes.c_int])
        return fn
    except Exception as exc:                      # no compiler: fall back to Python
        print("router: C core unavailable (%s), using the Python search" % exc)
        return None


_C = _load_c()
_OUT = np.zeros(3 * 60000, np.int32)


def sdf(shape, X, Y):
    """Signed distance (mm) from grid points to a shape.

    ("seg", x1, y1, x2, y2, half_width) or
    ("box", cx, cy, half_x, half_y, corner_radius, rotation_deg)
    """
    if shape[0] == "seg":
        _, x1, y1, x2, y2, hw = shape
        dx, dy = x2 - x1, y2 - y1
        l2 = dx * dx + dy * dy
        if l2 == 0:
            return np.hypot(X - x1, Y - y1) - hw
        t = np.clip(((X - x1) * dx + (Y - y1) * dy) / l2, 0.0, 1.0)
        return np.hypot(X - (x1 + t * dx), Y - (y1 + t * dy)) - hw
    _, cx, cy, hx, hy, r, rot = shape
    a = math.radians(rot)
    c, s = math.cos(a), math.sin(a)
    px = (X - cx) * c - (Y - cy) * s
    py = (X - cx) * s + (Y - cy) * c
    qx = np.abs(px) - (hx - r)
    qy = np.abs(py) - (hy - r)
    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r


def bbox(shape):
    if shape[0] == "seg":
        _, x1, y1, x2, y2, hw = shape
        return min(x1, x2) - hw, min(y1, y2) - hw, max(x1, x2) + hw, max(y1, y2) + hw
    _, cx, cy, hx, hy, r, rot = shape
    e = math.hypot(hx, hy)
    return cx - e, cy - e, cx + e, cy + e


class Grid:
    def __init__(self, width, height, corner_r):
        self.w, self.h = width, height
        self.nx = int(round(width / PITCH)) + 1
        self.ny = int(round(height / PITCH)) + 1
        self.m = {k: np.zeros((2, self.nx, self.ny), np.int32) for k in KINDS}
        self.novia = np.zeros((self.nx, self.ny), bool)
        self.cost = np.zeros((2, self.nx, self.ny), np.float32)   # extra cost to enter a cell
        self.xs = np.arange(self.nx) * PITCH
        self.ys = np.arange(self.ny) * PITCH
        # keep copper away from the board edge
        X, Y = self.xs[:, None], self.ys[None, :]
        inside = -sdf(("box", width / 2, height / 2, width / 2, height / 2, corner_r, 0), X, Y)
        for k, infl in KINDS.items():
            self.m[k][:, inside < EDGE_CLR + (infl - CLR) - 1e-6] = -1
        self.novia |= inside < EDGE_CLR + VIA_D / 2

    def cell(self, x, y):
        return int(round(x / PITCH)), int(round(y / PITCH))

    def _window(self, shape, margin):
        x0, y0, x1, y1 = bbox(shape)
        i0 = max(0, int(math.floor((x0 - margin) / PITCH)))
        i1 = min(self.nx - 1, int(math.ceil((x1 + margin) / PITCH)))
        j0 = max(0, int(math.floor((y0 - margin) / PITCH)))
        j1 = min(self.ny - 1, int(math.ceil((y1 + margin) / PITCH)))
        if i0 > i1 or j0 > j1:
            return None
        return i0, i1 + 1, j0, j1 + 1

    def stamp(self, layers, net, shape, extra=0.0):
        """Record copper of `net` (or an obstacle when net < 0) on the layers."""
        win = self._window(shape, MAXINFL + max(extra, 0) + PITCH)
        if win is None:
            return
        i0, i1, j0, j1 = win
        d = sdf(shape, self.xs[i0:i1, None], self.ys[None, j0:j1])
        for k, infl in KINDS.items():
            sel = d < infl + extra - 1e-6
            for layer in layers:
                sub = self.m[k][layer, i0:i1, j0:j1]
                if net < 0:
                    sub[sel] = -1
                else:
                    clash = sel & (sub != 0) & (sub != net)
                    sub[sel & (sub == 0)] = net
                    sub[clash] = -1

    def forbid_vias(self, shape, margin):
        win = self._window(shape, margin + PITCH)
        if win is None:
            return
        i0, i1, j0, j1 = win
        d = sdf(shape, self.xs[i0:i1, None], self.ys[None, j0:j1])
        self.novia[i0:i1, j0:j1] |= d < margin - 1e-6

    def add_cost(self, layers, shape, cost):
        win = self._window(shape, PITCH)
        if win is None:
            return
        i0, i1, j0, j1 = win
        d = sdf(shape, self.xs[i0:i1, None], self.ys[None, j0:j1])
        for layer in layers:
            self.cost[layer, i0:i1, j0:j1][d < 0] += cost

    def passable(self, kind, net):
        m = self.m[kind]
        return (m == 0) | (m == net)

    def via_ok(self, net):
        p = self.passable("via", net)
        return p[0] & p[1] & ~self.novia

    def free_along(self, kind, net, layer, x1, y1, x2, y2):
        """True when a track of this kind fits on the whole segment."""
        n = max(1, int(math.ceil(math.hypot(x2 - x1, y2 - y1) / (PITCH / 2))))
        m = self.m[kind][layer]
        for s in range(n + 1):
            t = s / n
            i, j = self.cell(x1 + t * (x2 - x1), y1 + t * (y2 - y1))
            v = m[i, j]
            if v != 0 and v != net:
                return False
        return True


def astar(grid, net, kind, sources, targets=None, goal_mask=None, layer_cost=(1.0, 2.0),
          via_cost=30.0, allow_via=True, weight=1.1, max_cost=None, max_pops=6000000):
    """Cheapest path from any source cell to any target cell.

    Cells are (layer, i, j). Give either `targets` (a list of cells) or
    `goal_mask` (a boolean [2, nx, ny] array; the search is then a plain
    Dijkstra, used to find the nearest via site). Returns the list of cells
    from source to target, or None.
    """
    nx, ny = grid.nx, grid.ny
    pas = np.ascontiguousarray(grid.passable(kind, net), dtype=np.uint8)
    viaok = np.ascontiguousarray(grid.via_ok(net), dtype=np.uint8) if allow_via else None
    if goal_mask is not None:
        tflag = np.ascontiguousarray(goal_mask, dtype=np.uint8)
        tpts = []
    else:
        tflag = np.zeros((2, nx, ny), np.uint8)
        for l, i, j in targets:
            tflag[l, i, j] = 1
        tpts = sorted({(t[1], t[2]) for t in targets})
        if len(tpts) > 24:
            tpts = tpts[::max(1, len(tpts) // 24)]
    sources = list(sources)
    if not sources:
        return None
    if _C is not None:
        src = np.ascontiguousarray(np.array(sources, np.int32).reshape(-1))
        tp = np.ascontiguousarray(np.array(tpts, np.int32).reshape(-1)) if tpts else np.zeros(2, np.int32)
        n = _C(pas.ctypes.data, viaok.ctypes.data if viaok is not None else None, tflag.ctypes.data,
               grid.cost.ctypes.data, nx, ny, src.ctypes.data, len(sources), tp.ctypes.data, len(tpts),
               0, nx - 1, 0, ny - 1, layer_cost[0], layer_cost[1], via_cost, weight,
               max_cost or 0.0, max_pops, _OUT.ctypes.data, len(_OUT) // 3)
        if n < 0:
            return None
        return [tuple(int(v) for v in _OUT[3 * q:3 * q + 3]) for q in range(n)]
    return _astar_py(grid, pas.tobytes(), viaok.tobytes() if viaok is not None else None, tflag.tobytes(),
                     sources, tpts, layer_cost, via_cost, weight, max_cost, min(max_pops, 400000))


def _astar_py(grid, pas, viaok, tflag, sources, tpts, layer_cost, via_cost, weight, max_cost, max_pops):
    nx, ny = grid.nx, grid.ny
    cost = grid.cost.reshape(-1)

    def h(i, j):
        best = 1e18
        for ti, tj in tpts:
            a, b = abs(i - ti), abs(j - tj)
            v = a + b - 0.5857864 * min(a, b)
            if v < best:
                best = v
        return best * weight if tpts else 0.0

    heap, best, parent = [], {}, {}
    for (l, i, j) in sources:
        k = ((l * nx + i) * ny + j) * 9 + 8
        if k not in best:
            best[k] = 0.0
            heap.append((h(i, j), 0.0, k))
    heapq.heapify(heap)
    push, pop = heapq.heappush, heapq.heappop
    found = None
    pops = 0
    while heap:
        f, g, k = pop(heap)
        if g > best[k]:
            continue
        pops += 1
        if pops > max_pops:
            break
        d = k % 9
        c = k // 9
        if tflag[c]:
            found = k
            break
        if max_cost and g > max_cost:
            continue
        j = c % ny
        i = (c // ny) % nx
        l = c // ny // nx
        lc = layer_cost[l]
        base = l * nx
        for nd in range(8):
            if d != 8:
                diff = abs(d - nd)
                if diff > 4:
                    diff = 8 - diff
                if diff > 2:
                    continue
                t = TURN_COST[diff]
            else:
                t = 0.0
            di, dj = DIRS[nd]
            ni, nj = i + di, j + dj
            if ni < 0 or ni >= nx or nj < 0 or nj >= ny:
                continue
            idx = (base + ni) * ny + nj
            if not pas[idx]:
                continue
            if nd & 1 and not (pas[(base + ni) * ny + j] and pas[(base + i) * ny + nj]):
                continue
            ng = g + STEP[nd] * lc + t + float(cost[idx])
            nk = idx * 9 + nd
            if ng < best.get(nk, 1e18):
                best[nk] = ng
                parent[nk] = k
                push(heap, (ng + h(ni, nj), ng, nk))
        if viaok is not None and viaok[i * ny + j]:
            idx = ((1 - l) * nx + i) * ny + j
            if pas[idx]:
                ng = g + via_cost
                nk = idx * 9 + 8
                if ng < best.get(nk, 1e18):
                    best[nk] = ng
                    parent[nk] = k
                    push(heap, (ng + h(i, j), ng, nk))
    if found is None:
        return None
    path = []
    k = found
    while True:
        c = k // 9
        path.append((c // ny // nx, (c // ny) % nx, c % ny))
        if k not in parent:
            break
        k = parent[k]
    path.reverse()
    return path


def runs(path):
    """Split a cell path into per-layer polylines and the via positions between them."""
    dedup = [path[0]]
    for p in path[1:]:
        if p != dedup[-1]:
            dedup.append(p)
    lines, vias, cur = [], [], [dedup[0]]
    for a, b in zip(dedup, dedup[1:]):
        if a[0] != b[0]:
            lines.append(cur)
            vias.append((a[1], a[2]))
            cur = [b]
        else:
            cur.append(b)
    lines.append(cur)
    out = []
    for cells in lines:
        layer = cells[0][0]
        pts = [(cells[0][1], cells[0][2])]
        for n in range(1, len(cells)):
            p = (cells[n][1], cells[n][2])
            if len(pts) >= 2:
                a, b = pts[-2], pts[-1]
                if (b[0] - a[0]) * (p[1] - b[1]) == (b[1] - a[1]) * (p[0] - b[0]) and \
                        (b[0] - a[0]) * (p[0] - b[0]) + (b[1] - a[1]) * (p[1] - b[1]) > 0:
                    pts[-1] = p
                    continue
            pts.append(p)
        out.append((layer, pts))
    return out, vias
