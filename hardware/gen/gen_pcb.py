"""Place, route and pour the board described in design.py.

Pad nets come from the netlist that KiCad exports from the generated
schematic, so the board cannot drift from the schematic. The RF path is drawn
by hand (straight coplanar line), everything else goes through router.py, and
ground is two poured planes tied together with vias.

Run with KiCad's Python:
  "C:/Program Files/KiCad/10.0/bin/python.exe" gen_pcb.py
"""
import json
import math
import os
import subprocess
import sys
import time

import numpy as np
import pcbnew

import design as D
import gen_project
import router as R
from sexpr import parse, unq, find, find_all

HERE = os.path.dirname(os.path.abspath(__file__))
KDIR = os.path.normpath(os.path.join(HERE, "..", "kicad"))
KICAD = os.environ.get("KICAD_HOME", "C:/Program Files/KiCad/10.0")
FPLIB = KICAD + "/share/kicad/footprints"
CLI = KICAD + "/bin/kicad-cli.exe"
PCB = os.path.join(KDIR, D.PROJECT + ".kicad_pcb")
SCH = os.path.join(KDIR, D.PROJECT + ".kicad_sch")
PROJECT_FP_LIB = os.path.join(KDIR, "trashsense.pretty")

MM = pcbnew.FromMM
F, B = pcbnew.F_Cu, pcbnew.B_Cu
LAYER = {0: F, 1: B}
P = R.PITCH
RF_W = gen_project.RF_TRACK
RF_NECK = 0.7          # width of the module's RF pad
GND = "GND"
TWO_PAD = (D.R0603, D.C0603, D.C0805, D.LED0603, D.SOD123, D.DSMA, D.B3U)
# Parts whose pins get a reserved straight escape before anything is routed,
# so a neighbour's track can never close a pin in. Value: mm past the pad end.
FANOUT = {"U4": 1.1, "U1": 0.5, "U3": 0.5, "U5": 0.6, "U2": 0.5, "Q1": 0.5, "Q2": 0.5, "D5": 0.5, "J5": 0.6, "J1": 0.5}
MAX_ATTEMPTS = 8


def V(x, y):
    return pcbnew.VECTOR2I(MM(x), MM(y))


def mm(v):
    return pcbnew.ToMM(v)


def log(*a):
    print(*a)
    sys.stdout.flush()


# ------------------------------------------------------------------ netlist
def read_netlist():
    net_file = os.path.join(KDIR, "netlist.net")
    subprocess.run([CLI, "sch", "export", "netlist", "--format", "kicadsexpr", "-o", net_file, SCH],
                   check=True, capture_output=True)
    with open(net_file, encoding="utf8") as f:
        root = parse(f.read())
    padnet = {}
    for net in find_all(find(root, "nets"), "net"):
        name = unq(find(net, "name")[1])
        for node in find_all(net, "node"):
            padnet[(unq(find(node, "ref")[1]), unq(find(node, "pin")[1]))] = name
    # the schematic must say exactly what design.py says
    for p in D.PARTS:
        for pin, net in p["pins"].items():
            got = padnet.get((p["ref"], pin))
            if got != net:
                raise SystemExit("netlist mismatch at %s.%s: design %s, schematic %s" % (p["ref"], pin, net, got))
    return padnet


def make_project_footprints():
    """Charger footprint with 0.3 mm thermal vias (the stock one uses 0.2 mm)."""
    os.makedirs(PROJECT_FP_LIB, exist_ok=True)
    name = D.QFN16.split(":")[1]
    fp = pcbnew.FootprintLoad(FPLIB + "/Package_DFN_QFN.pretty",
                              "VQFN-16-1EP_3x3mm_P0.5mm_EP1.6x1.6mm_ThermalVias")
    for pad in fp.Pads():
        if pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
            pos = pad.GetPosition()
            pad.SetPosition(V(math.copysign(0.5, pos.x), math.copysign(0.5, pos.y)))
            pad.SetSize(V(0.6, 0.6))
            pad.SetDrillSize(V(0.3, 0.3))
    fp.SetFPID(pcbnew.LIB_ID("trashsense", name))
    path = os.path.join(PROJECT_FP_LIB, name + ".kicad_mod")
    if os.path.exists(path):
        os.remove(path)
    pcbnew.PCB_IO_KICAD_SEXPR().FootprintSave(PROJECT_FP_LIB, fp)


def box_of(bb, grow=0.0):
    return (mm(bb.GetLeft()) - grow, mm(bb.GetTop()) - grow, mm(bb.GetRight()) + grow, mm(bb.GetBottom()) + grow)


def hit(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


# -------------------------------------------------------------------- board
class Layout:
    def __init__(self, padnet, uuids):
        self.board = pcbnew.NewBoard(PCB)
        self.board.SetCopperLayerCount(2)
        bds = self.board.GetDesignSettings()
        bds.m_MinClearance = MM(0.15)
        bds.m_TrackMinWidth = MM(0.15)
        bds.m_ViasMinSize = MM(0.6)
        bds.m_MinThroughDrill = MM(0.3)
        bds.m_CopperEdgeClearance = MM(0.35)     # the pours are filled with these two,
        bds.m_HoleClearance = MM(0.25)           # a little inside the DRC limits
        bds.m_HoleToHoleMin = MM(0.25)
        tb = self.board.GetTitleBlock()
        tb.SetTitle(D.TITLE)
        tb.SetRevision(D.REV)
        tb.SetDate(D.DATE)
        tb.SetCompany("CSUN Citizen Science Club / RecyKOOL")
        self.padnet = padnet
        self.uuids = uuids
        self.netinfo = {}
        self.netid = {}
        self.fps = {}
        self.grid = R.Grid(D.BOARD_W, D.BOARD_H, D.CORNER_R)
        self.terms = {}          # net -> [terminal]
        self.all_terms = []      # (net, terminal) for every routed pad, ground included
        self.gnd_pads = []       # surface-mount ground pads, each gets a via
        self.owner = {}          # net -> {cell: (terminal, mm along its escape)}
        self.tree = {}           # net -> set of cells already on copper
        self.segs = {}           # net -> [(track, layer, x1, y1, x2, y2)]
        self.gnd_anchor = set()  # (i, j) of ground through-holes and vias
        self.via_pts = []
        self.failed = []
        self.outline()
        self.place()
        self.obstacles()
        self.fanout()

    # -- nets
    def net(self, name):
        if name not in self.netinfo:
            ni = pcbnew.NETINFO_ITEM(self.board, name)
            self.board.Add(ni)
            self.netinfo[name] = ni
            self.netid[name] = len(self.netid) + 1
        return self.netinfo[name]

    def outline(self):
        w, h, r = D.BOARD_W, D.BOARD_H, D.CORNER_R
        k = r * (1 - math.sqrt(0.5))

        def shape(kind):
            s = pcbnew.PCB_SHAPE(self.board)
            s.SetShape(kind)
            s.SetLayer(pcbnew.Edge_Cuts)
            s.SetWidth(MM(0.1))
            self.board.Add(s)
            return s
        for a, b in [((r, 0), (w - r, 0)), ((w, r), (w, h - r)), ((w - r, h), (r, h)), ((0, h - r), (0, r))]:
            s = shape(pcbnew.SHAPE_T_SEGMENT)
            s.SetStart(V(*a))
            s.SetEnd(V(*b))
        for a, m, b in [((w - r, 0), (w - k, k), (w, r)), ((w, h - r), (w - k, h - k), (w - r, h)),
                        ((r, h), (k, h - k), (0, h - r)), ((0, r), (k, k), (r, 0))]:
            s = shape(pcbnew.SHAPE_T_ARC)
            s.SetArcGeometry(V(*a), V(*m), V(*b))

    def place(self):
        for p in D.PARTS:
            lib, name = p["fp"].split(":")
            libdir = PROJECT_FP_LIB if lib == "trashsense" else FPLIB + "/" + lib + ".pretty"
            fp = pcbnew.FootprintLoad(libdir, name)
            if fp is None:
                raise SystemExit("footprint not found: " + p["fp"])
            fp.SetFPID(pcbnew.LIB_ID(lib, name))
            fp.SetReference(p["ref"])
            fp.SetValue(p["value"])
            fp.SetPosition(V(p["x"], p["y"]))
            self.board.Add(fp)
            if p["side"] == "B":
                fp.Flip(V(p["x"], p["y"]), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
            fp.SetOrientationDegrees(p["rot"])
            fp.SetPath(pcbnew.KIID_PATH("/" + self.uuids["symbols"][p["ref"]]))
            fp.SetSheetname("/")
            fp.SetSheetfile(D.PROJECT + ".kicad_sch")
            fp.SetField("Description", p["desc"])
            if p["mpn"]:
                fp.SetField("Manufacturer", p["mfr"])
                fp.SetField("MPN", p["mpn"])
            for fld in fp.GetFields():
                if fld.GetName() not in ("Reference", "Value"):
                    fld.SetVisible(False)
            if p["dnp"]:
                fp.SetDNP(True)
                fp.SetExcludedFromPosFiles(True)
            if not p["bom"]:
                fp.SetExcludedFromBOM(True)
            self.fps[p["ref"]] = fp
            for pad in fp.Pads():
                n = self.padnet.get((p["ref"], pad.GetNumber()))
                if n:
                    pad.SetNet(self.net(n))
        # the RF parts sit exactly on the line from the SMA pin to module pin 12
        y = D.SMA_POS[1]
        self.snap_pad("C14", "1", 10.45, y)
        self.snap_pad("R19", "1", 11.95, y)
        self.snap_pad("C13", "1", 15.10, y)
        self.snap_pad("U4", "12", self.pad_xy("U4", "12")[0], y)

    def pad(self, ref, num):
        for pad in self.fps[ref].Pads():
            if pad.GetNumber() == num:
                return pad
        raise KeyError((ref, num))

    def pad_xy(self, ref, num):
        pos = self.pad(ref, num).GetPosition()
        return mm(pos.x), mm(pos.y)

    def snap_pad(self, ref, num, x, y):
        px, py = self.pad_xy(ref, num)
        fp = self.fps[ref]
        pos = fp.GetPosition()
        fp.SetPosition(V(mm(pos.x) + x - px, mm(pos.y) + y - py))

    # -- obstacle map
    @staticmethod
    def pad_shape(pad):
        pos, sz = pad.GetPosition(), pad.GetSize()
        sx, sy = mm(sz.x), mm(sz.y)
        shape = pad.GetShape()
        if shape == pcbnew.PAD_SHAPE_CIRCLE:
            r = sx / 2
        elif shape == pcbnew.PAD_SHAPE_OVAL:
            r = min(sx, sy) / 2
        else:
            r = 0.0
        return ("box", mm(pos.x), mm(pos.y), sx / 2, sy / 2, r, pad.GetOrientationDegrees())

    def obstacles(self):
        g = self.grid
        for p in D.PARTS:
            fp = self.fps[p["ref"]]
            pads = [pad for pad in fp.Pads()]
            pth_numbers = {pad.GetNumber() for pad in pads if pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH}
            for pad in pads:
                front, back = pad.IsOnLayer(F), pad.IsOnLayer(B)
                attr = pad.GetAttribute()
                shape = self.pad_shape(pad)
                if attr == pcbnew.PAD_ATTRIB_NPTH:
                    r = mm(pad.GetDrillSize().x) / 2
                    hole = ("box", shape[1], shape[2], r, r, r, 0)
                    g.stamp((0, 1), -1, hole, R.HOLE_CLR - R.CLR)
                    # nothing but ground under the screw head or the standoff
                    land = ("box", shape[1], shape[2], 3.0, 3.0, 3.0, 0)
                    g.stamp((0, 1), -1, land, -R.CLR)
                    g.forbid_vias(land, R.VIA_D / 2 + 0.1)
                    continue
                if not (front or back):
                    continue                      # paste-only aperture
                name = pad.GetNetname()
                nid = self.netid[name] if name else -1
                layers = tuple(l for l, on in ((0, front), (1, back)) if on)
                # fiducials need bare board around them (0.6 mm in the footprint)
                g.stamp(layers, nid, shape, 0.5 if p["ref"].startswith("FID") else 0.0)
                tht = attr == pcbnew.PAD_ATTRIB_PTH
                g.forbid_vias(shape, R.VIA_D / 2 + (0.25 if tht else 0.1) + (0.5 if not name else 0.0))
                x, y = shape[1], shape[2]
                if not name or name.startswith("unconnected-") or name in D.RF_NETS:
                    continue
                i, j = g.cell(x, y)
                term = dict(ref=p["ref"], pad=pad.GetNumber(), x=x, y=y, shape=shape, stub=None,
                            used=0.0, centre_used=False, cells=[(l, i, j) for l in layers])
                own = self.owner.setdefault(name, {})
                for c in term["cells"]:
                    own.setdefault(c, (term, 0.0))
                if name == GND:
                    if tht:
                        self.gnd_anchor.add((i, j))
                    elif pad.GetNumber() not in pth_numbers:
                        self.gnd_pads.append(term)
                        self.all_terms.append((name, term))
                    continue
                self.terms.setdefault(name, []).append(term)
                self.all_terms.append((name, term))
            # keep tracks out from between the pads of two-pad parts
            if p["fp"] in TWO_PAD and len(pads) == 2:
                a, b = self.pad_shape(pads[0]), self.pad_shape(pads[1])
                dx, dy = b[1] - a[1], b[2] - a[2]
                dist = math.hypot(dx, dy)
                horiz = abs(dx) > abs(dy)
                unrotated = round(a[6]) % 180 == 0
                along = a[3] if horiz == unrotated else a[4]
                across = a[4] if horiz == unrotated else a[3]
                half = dist / 2 - along
                if half > 0.05:
                    box = ("box", (a[1] + b[1]) / 2, (a[2] + b[2]) / 2,
                           half if horiz else across, across if horiz else half, 0, 0)
                    g.stamp((0,) if p["side"] == "F" else (1,), -1, box, -R.CLR)
        # no top copper and no vias under the radio module, no tracks under the SMA body
        u4 = D.part("U4")
        body = ("box", u4["x"], u4["y"], 6.3, 6.3, 0, 0)
        g.stamp((0,), -1, body, -R.CLR)
        g.forbid_vias(body, R.VIA_D / 2 + 0.1)
        sma = ("box", D.SMA_POS[0], D.SMA_POS[1], 3.7, 3.7, 0, 0)
        g.stamp((1,), -1, sma, -R.CLR)
        g.forbid_vias(sma, R.VIA_D / 2 + 0.3)
        # keep the bottom ground plane whole under the module and the RF line
        # where possible: bottom-layer tracks there are allowed but expensive
        g.add_cost((1,), ("box", u4["x"], u4["y"], 8.6, 8.6, 0, 0), 4.0)
        g.add_cost((1,), ("box", 8.5, D.SMA_POS[1], 8.5, 4.5, 0, 0), 4.0)

    def fanout(self):
        """Reserve a straight escape on each pin of the fine-pitch parts.

        Only the part of an escape that a route ends up using becomes copper
        (see finish_terminals), so no dead-end stubs are left behind.
        """
        g = self.grid
        for name, term in self.all_terms:
            ref = term["ref"]
            if ref not in FANOUT or len(term["cells"]) != 1:
                continue
            part = D.part(ref)
            _, x, y, hx, hy, r, rot = term["shape"]
            if abs(hx - hy) < 0.05:
                continue                                  # square pad: no obvious way out
            a = math.radians(rot)
            long_half = max(hx, hy)
            ux, uy = (math.cos(a), -math.sin(a)) if hx > hy else (math.sin(a), math.cos(a))
            if ux * (x - part["x"]) + uy * (y - part["y"]) < 0:
                ux, uy = -ux, -uy
            ux, uy = round(ux), round(uy)
            kind = "pwr" if name in D.POWER_NETS or name == GND else "sig"
            layer = term["cells"][0][0]
            want = long_half + FANOUT[ref]
            length = 0.0
            while length + 0.1 <= want + 1e-9 and g.free_along(
                    kind, self.netid[name], layer, x, y, x + ux * (length + 0.1), y + uy * (length + 0.1)):
                length += 0.1
            if length < long_half + 0.2:
                continue
            term["stub"] = dict(ux=ux, uy=uy, length=length, layer=layer, kind=kind)
            g.stamp((layer,), self.netid[name],
                    ("seg", x, y, x + ux * length, y + uy * length, R.WIDTH[kind] / 2))
            own = self.owner[name]
            for s in range(1, int(round(length / P)) + 1):
                c = (layer,) + g.cell(x + ux * s * P, y + uy * s * P)
                if c not in own:
                    own[c] = (term, s * P)
                    term["cells"].append(c)

    def mark(self, name, cell):
        """Note that a route touches a pad (or its escape) at this cell."""
        hit_ = self.owner.get(name, {}).get(cell)
        if hit_ is None:
            return
        term, dist = hit_
        if dist == 0.0:
            term["centre_used"] = True
        else:
            term["used"] = max(term["used"], dist)

    def finish_terminals(self):
        for name, term in self.all_terms:
            x, y = term["x"], term["y"]
            if term["used"] > 0:
                s = term["stub"]
                self.add_track(name, s["layer"], x, y, x + s["ux"] * term["used"], y + s["uy"] * term["used"],
                               R.WIDTH[s["kind"]], record=False)
            elif term["centre_used"]:
                kind = "pwr" if name in D.POWER_NETS or name == GND else "sig"
                for l, i, j in term["cells"]:
                    if self.owner[name][(l, i, j)][1] == 0.0:
                        self.add_track(name, l, x, y, i * P, j * P, R.WIDTH[kind], record=False)

    # -- copper
    def add_track(self, name, layer, x1, y1, x2, y2, width, record=True):
        if abs(x1 - x2) < 1e-9 and abs(y1 - y2) < 1e-9:
            return None
        t = pcbnew.PCB_TRACK(self.board)
        t.SetStart(V(x1, y1))
        t.SetEnd(V(x2, y2))
        t.SetWidth(MM(width))
        t.SetLayer(LAYER[layer])
        t.SetNet(self.net(name))
        self.board.Add(t)
        self.grid.stamp((layer,), self.netid[name], ("seg", x1, y1, x2, y2, width / 2))
        if record:
            self.segs.setdefault(name, []).append((t, layer, x1, y1, x2, y2))
        return t

    def add_via(self, name, x, y):
        v = pcbnew.PCB_VIA(self.board)
        v.SetViaType(pcbnew.VIATYPE_THROUGH)
        v.SetPosition(V(x, y))
        v.SetWidth(F, MM(R.VIA_D))
        v.SetDrill(MM(R.VIA_DRILL))
        v.SetLayerPair(F, B)
        v.SetNet(self.net(name))
        self.board.Add(v)
        circle = ("box", x, y, R.VIA_D / 2, R.VIA_D / 2, R.VIA_D / 2, 0)
        self.grid.stamp((0, 1), self.netid[name], circle)
        self.grid.forbid_vias(circle, R.VIA_D / 2 + 0.3)
        self.via_pts.append((x, y, name))
        if name == GND:
            self.gnd_anchor.add(self.grid.cell(x, y))

    def emit(self, name, kind, path):
        width = R.WIDTH[kind]
        lines, vias = R.runs(path)
        for layer, pts in lines:
            for a, b in zip(pts, pts[1:]):
                self.add_track(name, layer, a[0] * P, a[1] * P, b[0] * P, b[1] * P, width)
        for i, j in vias:
            self.add_via(name, i * P, j * P)

    # -- RF: straight coplanar line, SMA pin -> pi network -> module pin 12
    def route_rf(self):
        ax, y = D.SMA_POS
        c14 = self.pad_xy("C14", "1")[0]
        r19a = self.pad_xy("R19", "1")[0]
        r19b = self.pad_xy("R19", "2")[0]
        c13 = self.pad_xy("C13", "1")[0]
        u4 = self.pad_xy("U4", "12")[0]
        self.add_track("RF_ANT", 0, ax, y, c14, y, RF_W, record=False)
        self.add_track("RF_ANT", 0, c14, y, r19a, y, RF_W, record=False)
        self.add_track("RF_MOD", 0, r19b, y, c13, y, RF_NECK, record=False)
        self.add_track("RF_MOD", 0, c13, y, u4, y, RF_NECK, record=False)

    # -- signal and power nets
    def route_net(self, name):
        kind = "pwr" if name in D.POWER_NETS else "sig"
        terms = self.terms[name]
        if len(terms) < 2:
            return True
        g = self.grid
        cx = sum(t["x"] for t in terms) / len(terms)
        cy = sum(t["y"] for t in terms) / len(terms)
        todo = sorted(terms, key=lambda t: math.hypot(t["x"] - cx, t["y"] - cy))
        done = [todo.pop(0)]
        tree = self.tree.setdefault(name, set())
        tree.update(done[0]["cells"])
        ok = True
        while todo:
            todo.sort(key=lambda t: min(math.hypot(t["x"] - d["x"], t["y"] - d["y"]) for d in done))
            t = todo.pop(0)
            path = R.astar(g, self.netid[name], kind, tree, targets=t["cells"])
            if path is None:
                log("   FAILED %s -> %s.%s" % (name, t["ref"], t["pad"]))
                self.failed.append(name)
                ok = False
                continue
            self.emit(name, kind, path)
            self.mark(name, path[0])
            self.mark(name, path[-1])
            tree.update(path)
            tree.update(t["cells"])
            done.append(t)
        return ok

    def route_all(self, first=()):
        def span(name):
            ts = self.terms[name]
            return (max(t["x"] for t in ts) - min(t["x"] for t in ts)
                    + max(t["y"] for t in ts) - min(t["y"] for t in ts))
        names = sorted(self.terms, key=span)
        names = [n for n in first if n in names] + [n for n in names if n not in first]
        t0 = time.time()
        for name in names:
            self.route_net(name)
        log("  routed %d nets in %.1f s, %d failed" % (len(names), time.time() - t0, len(set(self.failed))))

    def widen_power(self):
        n = 0
        for name in D.POWER_NETS:
            for t, layer, x1, y1, x2, y2 in self.segs.get(name, []):
                if self.grid.free_along("wide", self.netid[name], layer, x1, y1, x2, y2):
                    t.SetWidth(MM(R.W_WIDE))
                    self.grid.stamp((layer,), self.netid[name], ("seg", x1, y1, x2, y2, R.W_WIDE / 2))
                    n += 1
        log("  widened %d power segments to %.1f mm" % (n, R.W_WIDE))

    # -- ground
    def ground_stubs(self):
        """Give every surface-mount ground pad its own short track to a via."""
        g = self.grid
        nid = self.netid[GND]
        missed = []
        anchors = self.gnd_anchor
        for term in self.gnd_pads:
            goal = np.zeros((2, g.nx, g.ny), bool)
            goal[:] = g.via_ok(nid)
            for i, j in anchors:
                goal[:, i, j] = True
            path = None
            for kind, reach in (("pwr", 60.0), ("sig", 120.0)):
                path = R.astar(g, nid, kind, term["cells"], goal_mask=goal, allow_via=False,
                               max_cost=reach, layer_cost=(1.0, 1.0))
                if path is not None:
                    break
            if path is None:
                missed.append("%s.%s" % (term["ref"], term["pad"]))
                continue
            self.emit(GND, kind, path)
            self.mark(GND, path[0])
            end = path[-1]
            if (end[1], end[2]) not in anchors:
                self.add_via(GND, end[1] * P, end[2] * P)
        if missed:
            log("  no ground via found for:", " ".join(missed))

    def stitch(self, pitch=4.0, extra=()):
        g = self.grid
        nid = self.netid[GND]
        n = 0
        pts = list(extra)
        y = 2.0
        row = 0
        while y < D.BOARD_H - 1.0:
            x = 2.0 + (pitch / 2 if row % 2 else 0.0)
            while x < D.BOARD_W - 1.0:
                pts.append((x, y))
                x += pitch
            y += pitch / 2
            row += 1
        for x, y in pts:
            i, j = g.cell(x, y)
            if not g.via_ok(nid)[i, j]:
                continue
            if any(math.hypot(x - vx, y - vy) < 1.6 for vx, vy, _ in self.via_pts):
                continue
            self.add_via(GND, i * P, j * P)
            n += 1
        log("  %d stitching vias" % n)

    def zones(self):
        w, h = D.BOARD_W, D.BOARD_H
        for layer, name in ((F, "GND_top"), (B, "GND_bottom")):
            z = pcbnew.ZONE(self.board)
            z.SetLayer(layer)
            z.SetNet(self.net(GND))
            z.SetZoneName(name)
            o = z.Outline()
            o.NewOutline()
            for x, y in ((0, 0), (w, 0), (w, h), (0, h)):
                o.Append(MM(x), MM(y))
            z.SetLocalClearance(MM(0.2))
            z.SetMinThickness(MM(0.2))
            z.SetPadConnection(pcbnew.ZONE_CONNECTION_THT_THERMAL)
            z.SetThermalReliefGap(MM(0.25))
            z.SetThermalReliefSpokeWidth(MM(0.5))
            z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
            z.SetAssignedPriority(0)
            self.board.Add(z)
        # RF return path: the four SMA ground pins (J9 pad 2) join both pours
        # solidly instead of through thermal spokes. RAK3172 datasheet, pin
        # definitions: "GND traces used for RF path return must be directly
        # connected to the GND plane and not treated as thermal reliefs."
        # J9.1 (RF_ANT) is untouched.
        for pad in self.fps["J9"].Pads():
            if pad.GetNumber() == "2":
                pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
        # rule area: nothing on the top layer under the radio module
        u4 = D.part("U4")
        k = pcbnew.ZONE(self.board)
        k.SetIsRuleArea(True)
        k.SetLayer(F)
        k.SetZoneName("under_module")
        k.SetDoNotAllowZoneFills(True)
        k.SetDoNotAllowTracks(True)
        k.SetDoNotAllowVias(True)
        k.SetDoNotAllowPads(False)
        k.SetDoNotAllowFootprints(False)
        o = k.Outline()
        o.NewOutline()
        for dx, dy in ((-6.3, -6.3), (6.3, -6.3), (6.3, 6.3), (-6.3, 6.3)):
            o.Append(MM(u4["x"] + dx), MM(u4["y"] + dy))
        self.board.Add(k)

    def fill(self):
        self.board.BuildConnectivity()
        pcbnew.ZONE_FILLER(self.board).Fill(self.board.Zones())

    # -- silkscreen
    def tidy_silk(self):
        """Put each reference where it is readable, or on the fab layer if it cannot be."""
        solid = []          # things silk must not land on: pads and holes of the top side
        yards = {}
        for ref, fp in self.fps.items():
            for pad in fp.Pads():
                if pad.IsOnLayer(F) or pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                    solid.append((ref, box_of(pad.GetBoundingBox(), 0.12)))
            cy = fp.GetCourtyard(pcbnew.F_CrtYd)
            if cy.OutlineCount():
                yards[ref] = box_of(cy.BBox())
        # drop outline segments that run over a neighbour's pad
        for ref, fp in self.fps.items():
            for item in list(fp.GraphicalItems()):
                if item.GetLayer() != pcbnew.F_SilkS:
                    continue
                bb = box_of(item.GetBoundingBox(), 0.05)
                if any(r != ref and hit(bb, pb) for r, pb in solid):
                    fp.Remove(item)
        placed = []
        board_box = (0.4, 0.4, D.BOARD_W - 0.4, D.BOARD_H - 0.4)
        on_fab = []
        for ref, fp in sorted(self.fps.items()):
            t = fp.Reference()
            t.SetTextSize(V(0.8, 0.8))
            t.SetTextThickness(MM(0.12))
            t.SetKeepUpright(True)
            part = D.part(ref)
            if part["side"] == "B":
                continue
            if ref.startswith("FID") or (ref[0] == "H" and ref[1:].isdigit()):
                t.SetLayer(pcbnew.F_Fab)
                continue
            y0 = yards.get(ref)
            if y0 is None:
                continue
            cx, cy_ = (y0[0] + y0[2]) / 2, (y0[1] + y0[3]) / 2
            w = 0.72 * len(ref) + 0.2
            cands = [(cx, y0[1] - 0.6, 0), (cx, y0[3] + 0.6, 0),
                     (y0[2] + w / 2 + 0.2, cy_, 0), (y0[0] - w / 2 - 0.2, cy_, 0),
                     (y0[0] - 0.6, cy_, 90), (y0[2] + 0.6, cy_, 90),
                     (y0[0] + w / 2, y0[1] - 0.6, 0), (y0[2] - w / 2, y0[1] - 0.6, 0),
                     (y0[0] + w / 2, y0[3] + 0.6, 0), (y0[2] - w / 2, y0[3] + 0.6, 0)]
            done = False
            for tx, ty, ang in cands:
                t.SetPosition(V(tx, ty))
                t.SetTextAngleDegrees(ang)
                bb = box_of(t.GetBoundingBox(), 0.1)
                if not (bb[0] > board_box[0] and bb[1] > board_box[1] and bb[2] < board_box[2] and bb[3] < board_box[3]):
                    continue
                if any(hit(bb, pb) for _, pb in solid):
                    continue
                if any(r != ref and hit(bb, yb) for r, yb in yards.items()):
                    continue
                if any(hit(bb, ob) for ob in placed):
                    continue
                placed.append(bb)
                done = True
                break
            if not done:
                t.SetPosition(V(cx, cy_))
                t.SetTextAngleDegrees(0)
                t.SetLayer(pcbnew.F_Fab)
                on_fab.append(ref)
        log("  references on the fab layer only (no room on silk): %s" % (" ".join(on_fab) or "none"))
        self.labels(solid, yards, placed)

    def labels(self, solid, yards, placed):
        def text(s, x, y, size=0.9, centre=False):
            t = pcbnew.PCB_TEXT(self.board)
            t.SetText(s)
            t.SetLayer(pcbnew.F_SilkS)
            t.SetTextSize(V(size, size))
            t.SetTextThickness(MM(0.15 if size >= 0.9 else 0.12))
            t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER if centre else pcbnew.GR_TEXT_H_ALIGN_LEFT)
            t.SetPosition(V(x, y))
            self.board.Add(t)
            bb = box_of(t.GetBoundingBox(), 0.1)
            clash = [r for r, pb in solid if hit(bb, pb)] + [r for r, yb in yards.items() if hit(bb, yb)]
            if clash or any(hit(bb, ob) for ob in placed):
                log("  label '%s' overlaps %s" % (s, " ".join(sorted(set(clash))) or "another label"))
            placed.append(bb)
        x0, y0, dy = 11.7, 31.9, 1.4
        for n, line in enumerate((
                "RecyKOOL FILL SENSOR rev %s" % D.REV,
                "J4: 3V3 GND RX TX SOL+ SOL-",
                "A02YYUW 1-4 = J4 6-3",
                "J6: FTDI-3V3, pin 1 GND",
                "J7: 3V3 CLK GND DIO RST",
                "J3 BAT: 1 - left, 2 + right")):
            text(line, x0, y0 + n * dy, 0.8)
        # J4 terminal numbers. The block's body covers the pads and there is
        # no room beside them, so the end positions are numbered just past
        # each end of the body, in line with the pads.
        j4 = self.fps["J4"]
        pads = {pad.GetNumber(): self.pad_xy("J4", pad.GetNumber()) for pad in j4.Pads()}
        yard = box_of(j4.GetCourtyard(pcbnew.F_CrtYd).BBox())
        ends = sorted(pads, key=lambda n: pads[n][1])
        first, last = ends[0], ends[-1]
        text(first, pads[first][0] - 1.2, yard[1] - 0.95, 1.0, centre=True)
        text(last, pads[last][0], yard[3] + 0.95, 1.0, centre=True)

    def save(self):
        pcbnew.SaveBoard(PCB, self.board, True)
        gen_project.main()


def drc(parity=True, refill=True):
    """Run KiCad's DRC. With `refill` the pours are refilled first by KiCad's
    own rule engine (the scripted fill does not know the hole and board-edge
    clearances) and the board is saved again."""
    out = os.path.join(KDIR, "drc.json")
    cmd = [CLI, "pcb", "drc", "--format", "json", "--severity-all", "--units", "mm", "-o", out]
    if parity:
        cmd.append("--schematic-parity")
    if refill:
        cmd += ["--refill-zones", "--save-board"]
    subprocess.run(cmd + [PCB], capture_output=True)
    gen_project.main()
    with open(out, encoding="utf8") as f:
        return json.load(f)


def summarise(rep, limit=8):
    kinds = {}
    for key in ("violations", "unconnected_items", "schematic_parity"):
        for v in rep.get(key, []):
            kinds.setdefault((key, v["type"], v["severity"]), []).append(v)
    for (key, typ, sev), vs in sorted(kinds.items()):
        log("  %-17s %-28s %-8s x%d" % (key, typ, sev, len(vs)))
        for v in vs[:limit]:
            items = "; ".join("%s @(%.2f,%.2f)" % (it["description"][:60], it["pos"]["x"], it["pos"]["y"])
                              for it in v.get("items", []))
            log("      %s | %s" % (v["description"][:90], items))
    return kinds


def build(first=(), stage="all"):
    padnet = read_netlist()
    with open(os.path.join(HERE, "sch_uuids.json")) as f:
        uuids = json.load(f)
    lay = Layout(padnet, uuids)
    if stage == "place":
        lay.save()
        return lay
    lay.route_rf()
    lay.ground_stubs()
    lay.route_all(first)
    lay.finish_terminals()
    lay.widen_power()
    lay.stitch(extra=[(12.8, 25.3), (12.8, 28.7), (14.4, 25.3), (14.4, 28.7), (10.8, 23.6), (10.8, 30.4), (1.6, 27.0)])
    lay.zones()
    lay.fill()
    lay.tidy_silk()
    lay.save()
    return lay


def main():
    stage = sys.argv[1] if len(sys.argv) > 1 else "all"
    gen_project.main()
    make_project_footprints()
    first = []
    for attempt in range(MAX_ATTEMPTS):
        log("routing attempt %d%s" % (attempt + 1, (" (first: %s)" % " ".join(first)) if first else ""))
        lay = build(first, stage)
        if stage == "place" or not lay.failed:
            break
        first = list(dict.fromkeys(lay.failed + first))
    rep = drc()
    kinds = summarise(rep)
    errors = sum(len(v) for (key, typ, sev), v in kinds.items() if sev == "error")
    log("DRC: %d errors, %d warnings, %d unconnected" % (
        errors, sum(len(v) for (key, typ, sev), v in kinds.items() if sev == "warning"),
        len(rep.get("unconnected_items", []))))


if __name__ == "__main__":
    main()
