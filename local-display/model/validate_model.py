"""Check exported STL topology without external Python dependencies."""
from collections import Counter
from pathlib import Path
import json
import math
import struct

ROOT = Path(__file__).resolve().parent

def triangles(path):
    data = path.read_bytes()
    count = struct.unpack_from('<I', data, 80)[0] if len(data) >= 84 else 0
    if len(data) == 84 + count * 50:
        for i in range(count):
            vals = struct.unpack_from('<12fH', data, 84 + 50 * i)
            yield tuple(tuple(vals[j:j + 3]) for j in (3, 6, 9))
    else:
        points = []
        for line in data.decode('ascii').splitlines():
            fields = line.split()
            if fields and fields[0] == 'vertex':
                points.append(tuple(float(v) for v in fields[1:]))
                if len(points) == 3:
                    yield tuple(points)
                    points = []

def inspect(name, expected):
    ts = list(triangles(ROOT / name))
    edges, oriented = Counter(), Counter()
    parent = {}
    def find(v):
        parent.setdefault(v, v)
        if parent[v] != v:
            parent[v] = find(parent[v])
        return parent[v]
    def union(a, b):
        parent[find(a)] = find(b)
    volume = 0.0
    degenerate = 0
    for tri in ts:
        a, b, c = (tuple(round(x, 5) for x in p) for p in tri)
        for u, v in ((a, b), (b, c), (c, a)):
            edges[tuple(sorted((u, v)))] += 1
            oriented[(u, v)] += 1
            union(u, v)
        ab = tuple(b[i] - a[i] for i in range(3))
        ac = tuple(c[i] - a[i] for i in range(3))
        cross = (ab[1]*ac[2]-ab[2]*ac[1], ab[2]*ac[0]-ab[0]*ac[2], ab[0]*ac[1]-ab[1]*ac[0])
        degenerate += math.sqrt(sum(x*x for x in cross)) < 1e-9
        volume += (a[0]*(b[1]*c[2]-b[2]*c[1]) + a[1]*(b[2]*c[0]-b[0]*c[2]) + a[2]*(b[0]*c[1]-b[1]*c[0])) / 6
    vertices = list(parent)
    bounds = [[min(v[i] for v in vertices), max(v[i] for v in vertices)] for i in range(3)]
    size = [round(b-a, 4) for a, b in bounds]
    components = len({find(v) for v in vertices})
    bad_edges = sum(n != 2 for n in edges.values())
    orientation_errors = sum(oriented[(a,b)] != oriented[(b,a)] for a,b in edges)
    ok = (components == 1 and bad_edges == 0 and orientation_errors == 0 and
          degenerate == 0 and volume > 0 and all(abs(a-b) < 0.01 for a,b in zip(size,expected)))
    return {'file':name, 'triangles':len(ts), 'dimensions_mm':size,
            'connected_components':components, 'nonmanifold_edges':bad_edges,
            'orientation_errors':orientation_errors, 'degenerate_triangles':degenerate,
            'signed_volume_mm3':round(volume,3), 'passed':ok}

# Expected lid openings at the SCAD defaults, in lid.stl coordinates (outside
# face at z=0, so Y is mirrored from the SCAD's case coordinates). Kept separate
# from the SCAD on purpose: update both when a default changes.
LID_THICKNESS = 2.4
WINDOW = {'center': (-2.6, -18.0), 'size': (28.0, 16.0)}
PANE = {'size': (33.0, 21.0), 'thickness': 2.0, 'ledge_z': 1.2, 'rim_top_z': 4.4}
BUTTON_SLOT = {'center': (-30.1, -31.53), 'size': (3.0, 5.5)}

def solid_spans(ts, x, y):
    """Z intervals of material on the vertical line through (x, y)."""
    hits = []
    for a, b, c in ts:
        det = (b[0]-a[0])*(c[1]-a[1]) - (c[0]-a[0])*(b[1]-a[1])
        if abs(det) < 1e-9:
            continue  # vertical facet
        u = ((x-a[0])*(c[1]-a[1]) - (c[0]-a[0])*(y-a[1])) / det
        v = ((b[0]-a[0])*(y-a[1]) - (x-a[0])*(b[1]-a[1])) / det
        if u >= 0 and v >= 0 and u + v <= 1:
            hits.append(round(a[2] + u*(b[2]-a[2]) + v*(c[2]-a[2]), 4))
    # A ray through a shared edge hits both facets at one height: keep one.
    hits = sorted(set(hits))
    if len(hits) % 2:
        raise ValueError(f'Odd crossing count at {x}, {y}: {hits}')
    return list(zip(hits[::2], hits[1::2]))

def grid(center, size, inset, steps=12):
    """Points covering a rectangle, pulled in by inset; skewed off mesh edges."""
    w, h = size[0]/2 - inset, size[1]/2 - inset
    return [(center[0] + w*(2*i/steps-1) + 0.0013, center[1] + h*(2*j/steps-1) + 0.0017)
            for i in range(steps+1) for j in range(steps+1)]

def edge_points(center, size, offset):
    """Points just outside (offset > 0) or inside (offset < 0) each side."""
    w, h = size[0]/2 + offset, size[1]/2 + offset
    out = []
    for f in (-0.8, -0.41, 0.003, 0.39, 0.8):
        out += [(center[0]+sx*w, center[1]+f*size[1]/2) for sx in (-1, 1)]
        out += [(center[0]+f*size[0]/2, center[1]+sy*h) for sy in (-1, 1)]
    return out

def inspect_openings(name='lid.stl'):
    ts = list(triangles(ROOT / name))
    def spans(points):
        return [solid_spans(ts, x, y) for x, y in points]
    def all_match(points, expected):
        return all(len(s) == len(expected) and
                   all(abs(p-q) < 0.01 for a, b in zip(s, expected) for p, q in zip(a, b))
                   for s in spans(points))
    c, size, pane = WINDOW['center'], WINDOW['size'], PANE['size']
    sc, (sw, sl) = BUTTON_SLOT['center'], BUTTON_SLOT['size']
    straight = sl - sw
    # Slot ends are round, so sample the centre line and straight sides.
    slot_sides = [(sc[0]+sx*(sw/2+d), sc[1]+f*straight/2)
                  for sx in (-1, 1) for f in (-0.9, 0.01, 0.9) for d in (0.1,)]
    slot_inside = [(sc[0]+fx*(sw/2-0.1), sc[1]+f*straight/2)
                   for fx in (-1, 0.01, 1) for f in (-0.9, 0.01, 0.9)]
    slot_ends = [(sc[0]+0.003, sc[1]+sy*(sl/2-0.1)) for sy in (-1, 1)]
    slot_past_ends = [(sc[0]+0.003, sc[1]+sy*(sl/2+0.1)) for sy in (-1, 1)]
    face = [(0, PANE['ledge_z'])]
    rim = [(0, PANE['rim_top_z'])]
    lid = [(0, LID_THICKNESS)]
    checks = {
        # 0.45 inset clears the 1.5 mm corner radius.
        'window_open_through_full_lid': all_match(grid(c, size, 0.45), []),
        'window_edges_at_expected_size': all_match(edge_points(c, size, -0.1), []) and
                                         all_match(edge_points(c, size, 0.1), face),
        'pane_ledge_continuous': all_match(edge_points(c, pane, -0.1), face),
        'nominal_pane_fits_pocket': all_match(edge_points(c, pane, 0.2), face) and
            all_match([(c[0]+sx*pane[0]/2, c[1]+sy*pane[1]/2) for sx in (-1, 1) for sy in (-1, 1)], face),
        'pane_rim_surrounds_pocket': all_match(edge_points(c, pane, 1.0), rim),
        'button_slot_open_through_full_lid': all_match(slot_inside + slot_ends, []),
        'button_slot_edges_at_expected_size': all_match(slot_sides + slot_past_ends, lid),
        'plain_lid_still_solid': all_match([(25.01, 10.02), (0.01, 20.02), (-20.03, 5.01)], lid),
    }
    return {'file': name, 'method': 'vertical ray casts through the exported mesh',
            'window_center_mm': c, 'window_size_mm': size,
            'pane_size_mm': [*pane, PANE['thickness']],
            'button_slot_center_mm': sc, 'button_slot_size_mm': [sw, sl],
            'checks': checks, 'passed': all(checks.values())}

if __name__ == '__main__':
    results = [inspect('body_usb_c.stl', [80,86,32]),
               inspect('body_micro_usb.stl', [80,86,32]),
               inspect('lid.stl', [80,86,5.4])]
    openings = inspect_openings()
    report = {'scope':'Topology, nominal exported bounds and lid openings only; not physical fit, board alignment or self-intersection testing.',
              'results':results, 'lid_openings':openings}
    (ROOT / 'mesh_validation.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,indent=2))
    raise SystemExit(0 if all(r['passed'] for r in results + [openings]) else 1)
