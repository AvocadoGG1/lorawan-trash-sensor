"""Generate the KiCad schematic from design.py.

Every pin is tied to its net with a short wire and a global label, so the
netlist in the schematic is exactly the pin->net table in design.py. Parts
are packed into one titled block per function.

Run with any Python 3:  python gen_sch.py
"""
import copy
import json
import os
import uuid

import design as D
from sexpr import parse, dump, q, unq, find, find_all

KICAD_SHARE = os.environ.get("KICAD_SHARE", r"C:/Program Files/KiCad/10.0/share/kicad")
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "kicad")
NS = uuid.UUID("6f1d4c1e-52a8-4f0b-9a57-7a11c0de0001")
G = 1.27  # schematic grid


def uid(*key):
    return str(uuid.uuid5(NS, "/".join(str(k) for k in key)))


ROOT = uid("root")


def n(v):
    """Format a coordinate."""
    s = "%.4f" % v
    s = s.rstrip("0").rstrip(".")
    return s if s not in ("-0", "") else "0"


def snap(v):
    return round(v / G) * G


# ------------------------------------------------------------ symbol library
_LIBS = {}


def _lib(name):
    if name not in _LIBS:
        if name == "trashsense":
            _LIBS[name] = parse(custom_lib_text())
        else:
            with open(os.path.join(KICAD_SHARE, "symbols", name + ".kicad_sym"), encoding="utf8") as f:
                _LIBS[name] = parse(f.read())
    return _LIBS[name]


def _raw_symbol(lib, name):
    for s in _lib(lib):
        if isinstance(s, list) and s and s[0] == "symbol" and unq(s[1]) == name:
            return s
    raise KeyError("%s:%s" % (lib, name))


def lib_symbol(lib_id):
    """Return a flattened copy of a library symbol named 'Lib:Name'."""
    lib, name = lib_id.split(":")
    sym = copy.deepcopy(_raw_symbol(lib, name))
    ext = find(sym, "extends")
    if ext is not None:
        parent = copy.deepcopy(_raw_symbol(lib, unq(ext[1])))
        pname = unq(parent[1])
        merged = ["symbol", q(lib_id)]
        for c in parent[2:]:
            if isinstance(c, list) and c[0] in ("property", "symbol"):
                continue
            merged.append(c)
        child_props = {unq(p[1]): p for p in find_all(sym, "property")}
        for p in find_all(parent, "property"):
            merged.append(child_props.pop(unq(p[1]), p))
        merged.extend(child_props.values())
        for sub in find_all(parent, "symbol"):
            sub[1] = q(unq(sub[1]).replace(pname, name, 1))
            merged.append(sub)
        sym = merged
    else:
        sym[1] = q(lib_id)
    return sym


def symbol_pins(sym):
    """[(number, name, x, y, angle, length)] for unit 1 / common, normal style."""
    pins = []
    for sub in find_all(sym, "symbol"):
        parts = unq(sub[1]).rsplit("_", 2)
        unit, style = int(parts[1]), int(parts[2])
        if unit not in (0, 1) or style not in (0, 1):
            continue
        for p in find_all(sub, "pin"):
            at = find(p, "at")
            length = float(find(p, "length")[1])
            pins.append((unq(find(p, "number")[1]), unq(find(p, "name")[1]),
                         float(at[1]), float(at[2]), int(float(at[3])) % 360, length))
    return pins


RAK_PINS = [
    (1, "PA3/UART2_RX", "bidirectional"), (2, "PA2/UART2_TX", "bidirectional"),
    (3, "PA15/ADC", "bidirectional"), (4, "PB6/UART1_TX", "bidirectional"),
    (5, "PB7/UART1_RX", "bidirectional"), (6, "PA1", "bidirectional"),
    (7, "PA13/SWDIO", "bidirectional"), (8, "PA14/SWCLK", "bidirectional"),
    (9, "PA12/I2C_SCL", "bidirectional"), (10, "PA11/I2C_SDA", "bidirectional"),
    (11, "GND", "power_in"), (12, "RF", "passive"),
    (13, "PA7/SPI_MOSI", "bidirectional"), (14, "PA6/SPI_MISO", "bidirectional"),
    (15, "PA5/SPI_CLK", "bidirectional"), (16, "PA4/SPI_NSS", "bidirectional"),
    (17, "GND", "passive"), (18, "GND", "passive"), (19, "PA8", "bidirectional"),
    (20, "PA9", "bidirectional"), (21, "BOOT0", "input"), (22, "RST", "input"),
    (23, "GND", "passive"), (24, "VDD", "power_in"), (25, "PA10/ADC", "bidirectional"),
    (26, "PB2/ADC", "bidirectional"), (27, "PB12", "bidirectional"), (28, "GND", "passive"),
    (29, "PA0", "bidirectional"), (30, "PB5", "bidirectional"), (31, "PB4/ADC", "bidirectional"),
    (32, "PB3/ADC", "bidirectional"),
]


def _prop(name, value, x=0, y=0, hide=True, size=1.27):
    eff = ["effects", ["font", ["size", n(size), n(size)]]]
    if hide:
        eff.append(["hide", "yes"])
    return ["property", q(name), q(value), ["at", n(x), n(y), "0"], eff]


def custom_lib_text():
    """A project symbol library holding the RAK3172 module symbol."""
    half_w = 15.24
    top = 2.54 * 8
    pins = []
    for num, name, etype in RAK_PINS:
        if num <= 16:
            x, y, ang = -(half_w + 2.54), top - 2.54 * (num - 1) - 1.27, 0
        else:
            x, y, ang = half_w + 2.54, top - 2.54 * (32 - num) - 1.27, 180
        pins.append(["pin", etype, "line", ["at", n(x), n(y), str(ang)], ["length", "2.54"],
                     ["name", q(name), ["effects", ["font", ["size", "1.27", "1.27"]]]],
                     ["number", q(num), ["effects", ["font", ["size", "1.27", "1.27"]]]]])
    body = ["symbol", q("RAK3172_0_1"),
            ["rectangle", ["start", n(-half_w), n(top + 1.27)], ["end", n(half_w), n(-top - 1.27)],
             ["stroke", ["width", "0.254"], ["type", "default"]], ["fill", ["type", "background"]]]]
    sym = ["symbol", q("RAK3172"), ["exclude_from_sim", "no"], ["in_bom", "yes"], ["on_board", "yes"],
           _prop("Reference", "U", -half_w, top + 3.81, hide=False),
           _prop("Value", "RAK3172", 0, top + 3.81, hide=False),
           _prop("Footprint", "RF_Module:RAK3172"),
           _prop("Datasheet", "https://docs.rakwireless.com/product-categories/wisduo/rak3172-module/datasheet/"),
           _prop("Description", "RAKwireless RAK3172 LoRaWAN module, STM32WLE5CC, 32-pin stamp"),
           body, ["symbol", q("RAK3172_1_1")] + pins]
    lib = ["kicad_symbol_lib", ["version", "20241209"], ["generator", q("trashsense_gen")],
           ["generator_version", q("9.0")], sym]
    return dump(lib)


# ------------------------------------------------------------------- layout
class Item:
    """One placed symbol with everything needed to draw and connect it."""

    def __init__(self, part):
        self.part = part
        self.sym = lib_symbol(part["sym"])
        self.pins = symbol_pins(self.sym)
        xs = [p[2] for p in self.pins] or [0]
        ys = [p[3] for p in self.pins] or [0]
        self.left = self.right = self.up = self.down = 0.0
        body_l, body_r, body_t, body_b = min(xs), max(xs), max(ys), min(ys)
        for num, name, x, y, ang, length in self.pins:
            net = part["pins"].get(num)
            lab = (len(net) * 1.05 + 4.0) if net else 2.0
            if ang == 0:
                self.left = max(self.left, -x + 2.54 + lab)
                body_l = max(body_l, x + length) if x == min(xs) else body_l
            elif ang == 180:
                self.right = max(self.right, x + 2.54 + lab)
            elif ang == 270:      # pin at top, label runs right from the stub end
                self.ntop = getattr(self, "ntop", 0) + (1 if net else 0)
                # a second labelled top pin gets a longer stub so the labels stack
                self.up = max(self.up, y + 2.54 + 2.0 + 3.81 * max(0, self.ntop - 1))
                self.right = max(self.right, x + lab)
            else:                 # pin at bottom
                self.down = max(self.down, -y + 2.54 + 2.0)
                self.right = max(self.right, x + lab)
        self.body = (min(xs), max(xs), max(ys), min(ys))
        text_w = max(len(part["ref"]), len(part["value"])) * 1.1 + 3.0
        two_pin_vertical = len(self.pins) == 2 and all(p[4] in (90, 270) for p in self.pins)
        self.two_pin_vertical = two_pin_vertical
        if two_pin_vertical:
            self.right = max(self.right, 2.54 + text_w)
            self.left = max(self.left, 2.0)
        else:
            self.down = max(self.down, -min(ys) + 2.54) + 6.5   # room for ref + value below
            self.left = max(self.left, -min(xs) + 1.0, 4.0)
            self.right = max(self.right, max(xs) + 1.0, text_w - (-min(xs)), 4.0)
            self.up = max(self.up, max(ys) + 2.54)
        if not self.pins:
            self.left, self.right, self.up, self.down = 4.0, max(8.0, text_w), 4.0, 7.0
        self.w = self.left + self.right + 2.54
        self.h = self.up + self.down + 2.54
        self.x = self.y = 0.0


GROUP_ORDER = ["Power input", "Charger and power path", "Battery", "3.3 V regulator",
               "MCU and radio", "Sensor power and connector", "Sensors",
               "Programming and debug", "Mechanical"]
# (x, y, width) of each block on an A2 sheet (594 x 420 mm)
GROUP_BOX = {
    "Power input": (20, 30, 175),
    "Charger and power path": (205, 30, 250),
    "Battery": (465, 30, 110),
    "3.3 V regulator": (465, 110, 110),
    "MCU and radio": (20, 150, 330),
    "Sensor power and connector": (360, 190, 215),
    "Sensors": (20, 300, 215),
    "Programming and debug": (245, 300, 105),
    "Mechanical": (360, 330, 215),
}
GROUP_NOTES = {
    "Power input": "USB-C (5 V, 5.1k CC pull-downs) and a 6 V solar panel (Voc <= 9 V) are diode-ORed into the charger.",
    "Charger and power path": "EN2=0, EN1=1 while an input is present: 500 mA input limit with input-voltage DPM (lets a small panel work).\n"
                              "ISET 1k8 -> 494 mA charge. R7=68k1 sets ~54.5 min precharge / ~9.08 h max charge timer (extends under VIN-DPM).\n"
                              "J2 connects a pack-mounted 10k NTC for ~0 C to ~50 C cutoff; TH1 is an on-board DNP fallback.",
    "Battery": "1S Li-ion pack with its own protection PCB. J3: 1 = -, 2 = +.\n"
               "Q1+Q2+R11+C15+R21 blocks a reversed pack with or without USB/solar.\n"
               "A BMS-tripped 0 V pack must be woken externally.",
    "3.3 V regulator": "Fed from the charger's OUT rail (battery, or 4.4 V when charging).",
    "MCU and radio": "RAK3172 with RUI3. RF pin -> 0R / pi-pads -> SMA. VBAT/2 on PB3 (ADC). PA8 switches the sensor rail.",
    "Sensor power and connector": "Everything outside the enclosure runs from +3V3_SW, which is off while the node sleeps.",
    "Sensors": "TMP1075 for speed-of-sound correction. Qwiic port for a second sensor (ToF or radar).",
    "Programming and debug": "J6 takes an FTDI TTL-232R-3V3 cable (firmware upload over UART2). J7 is SWD.",
    "Mechanical": "",
}


def layout():
    items = {}
    extents = {}
    for g in GROUP_ORDER:
        gx, gy, gw = GROUP_BOX[g]
        parts = [p for p in D.PARTS if p["group"] == g]
        its = [Item(p) for p in parts]
        # big symbols first, then small ones, like a hand-drawn sheet
        its.sort(key=lambda it: (it.two_pin_vertical, -len(it.pins)))
        note_lines = GROUP_NOTES[g].count("\n") + 1 if GROUP_NOTES[g] else 0
        cx, cy, row_h = gx, gy + 9.0 + 4.0 * note_lines, 0.0
        for it in its:
            if cx + it.w > gx + gw and cx > gx:
                cx, cy, row_h = gx, cy + row_h, 0.0
            it.x = snap(cx + it.left + G)
            it.y = snap(cy + it.up + G)
            cx += it.w
            row_h = max(row_h, it.h)
            items[it.part["ref"]] = it
        extents[g] = cy + row_h
    return items, extents


# ---------------------------------------------------------------- emitters
def font(size=1.27, bold=False):
    f = ["font", ["size", n(size), n(size)]]
    if bold:
        f.append(["bold", "yes"])
    return f


def text(s, x, y, size=1.27, bold=False):
    return ["text", q(s), ["exclude_from_sim", "no"], ["at", n(x), n(y), "0"],
            ["effects", font(size, bold), ["justify", "left", "bottom"]], ["uuid", q(uid("text", s, x, y))]]


def wire(x1, y1, x2, y2):
    return ["wire", ["pts", ["xy", n(x1), n(y1)], ["xy", n(x2), n(y2)]],
            ["stroke", ["width", "0"], ["type", "default"]], ["uuid", q(uid("wire", x1, y1, x2, y2))]]


def glabel(net, x, y, angle):
    just = "right" if angle in (180, 270) else "left"
    return ["global_label", q(net), ["shape", "passive"], ["at", n(x), n(y), str(angle)],
            ["fields_autoplaced", "yes"],
            ["effects", font(), ["justify", just]],
            ["uuid", q(uid("label", net, x, y))],
            ["property", q("Intersheetrefs"), q("${INTERSHEET_REFS}"), ["at", "0", "0", "0"],
             ["effects", font(), ["hide", "yes"]]]]


def noconnect(x, y):
    return ["no_connect", ["at", n(x), n(y)], ["uuid", q(uid("nc", x, y))]]


def sprop(name, value, x, y, hide=True, just="left"):
    eff = ["effects", font()]
    if not hide:
        eff.append(["justify", just])
    else:
        eff.append(["hide", "yes"])
    return ["property", q(name), q(value), ["at", n(x), n(y), "0"], eff]


def emit_symbol(it, out):
    p = it.part
    x, y = it.x, it.y
    is_power = p["sym"].startswith("power:")
    node = ["symbol", ["lib_id", q(p["sym"])], ["at", n(x), n(y), "0"], ["unit", "1"],
            ["exclude_from_sim", "no"], ["in_bom", "yes" if p["bom"] and not is_power else "no"],
            ["on_board", "yes"], ["dnp", "yes" if p["dnp"] else "no"],
            ["uuid", q(uid("sym", p["ref"]))]]
    if it.two_pin_vertical:
        rx, ry, vx, vy = x + 2.54, y - 1.27, x + 2.54, y + 1.27
    elif it.pins:
        l, r, t, b = it.body
        rx = vx = x + l
        ry = y - b + 2.54 + 2.6
        vy = ry + 2.3
    else:
        rx, ry, vx, vy = x + 3.5, y - 1.0, x + 3.5, y + 1.3
    node.append(sprop("Reference", p["ref"], rx, ry, hide=is_power))
    node.append(sprop("Value", p["value"], vx, vy, hide=False))
    node.append(sprop("Footprint", p["fp"], x, y))
    node.append(sprop("Datasheet", "", x, y))
    node.append(sprop("Description", p["desc"], x, y))
    if p["mpn"]:
        node.append(sprop("Manufacturer", p["mfr"], x, y))
        node.append(sprop("MPN", p["mpn"], x, y))
    for num in sorted({pin[0] for pin in it.pins}):
        node.append(["pin", q(num), ["uuid", q(uid("pin", p["ref"], num))]])
    node.append(["instances", ["project", q(D.PROJECT),
                               ["path", q("/" + ROOT), ["reference", q(p["ref"])], ["unit", "1"]]]])
    out.append(node)

    seen = set()
    ntop = 0
    for num, name, px, py, ang, length in it.pins:
        sx, sy = x + px, y - py
        key = (round(sx, 3), round(sy, 3))
        net = p["pins"].get(num)
        if key in seen:
            continue
        seen.add(key)
        if net is None:
            # another pin stacked on the same spot may carry the net
            stacked = [p["pins"].get(o[0]) for o in it.pins
                       if (round(x + o[2], 3), round(y - o[3], 3)) == key and p["pins"].get(o[0])]
            if not stacked:
                out.append(noconnect(sx, sy))
                continue
            net = stacked[0]
        if ang == 0:
            out.append(wire(sx, sy, sx - 2.54, sy))
            out.append(glabel(net, sx - 2.54, sy, 180))
        elif ang == 180:
            out.append(wire(sx, sy, sx + 2.54, sy))
            out.append(glabel(net, sx + 2.54, sy, 0))
        elif ang == 270:
            stub = 2.54 + 3.81 * ntop
            ntop += 1
            out.append(wire(sx, sy, sx, sy - stub))
            out.append(glabel(net, sx, sy - stub, 0))
        else:
            out.append(wire(sx, sy, sx, sy + 2.54))
            out.append(glabel(net, sx, sy + 2.54, 0))


def build():
    items, extents = layout()
    used = []
    for p in D.PARTS:
        if p["sym"] not in used:
            used.append(p["sym"])
    used.append("power:PWR_FLAG")

    body = []
    for g in GROUP_ORDER:
        gx, gy, gw = GROUP_BOX[g]
        body.append(text(g, gx, gy + 4.0, 3.0, True))
        for i, line in enumerate(GROUP_NOTES[g].split("\n") if GROUP_NOTES[g] else []):
            body.append(text(line, gx, gy + 9.0 + 4.0 * i, 1.6))
        y0, y1 = gy - 3.0, extents[g] + 2.0
        body.append(["rectangle", ["start", n(gx - 4), n(y0)], ["end", n(gx + gw + 2), n(y1)],
                     ["stroke", ["width", "0.15"], ["type", "dash"]], ["fill", ["type", "none"]],
                     ["uuid", q(uid("box", g))]])
    for ref in [p["ref"] for p in D.PARTS]:
        emit_symbol(items[ref], body)

    # one PWR_FLAG per net that has power-input pins but no power-output pin
    fx, fy = 30.0, 388.0   # bottom-left, clear of the title block
    body.append(text("Power flags (tell ERC these nets are driven)", fx - 8, fy - 12, 1.6))
    for i, net in enumerate(D.PWR_FLAG_NETS):
        x, y = snap(fx + i * 35.0), snap(fy)
        flag = ["symbol", ["lib_id", q("power:PWR_FLAG")], ["at", n(x), n(y), "0"], ["unit", "1"],
                ["exclude_from_sim", "no"], ["in_bom", "no"], ["on_board", "yes"], ["dnp", "no"],
                ["uuid", q(uid("flag", net))],
                sprop("Reference", "#FLG%02d" % (i + 1), x, y - 5),
                sprop("Value", "PWR_FLAG", x, y - 4, hide=False, just="left"),
                sprop("Footprint", "", x, y), sprop("Datasheet", "", x, y),
                sprop("Description", "", x, y),
                ["pin", q("1"), ["uuid", q(uid("flagpin", net))]],
                ["instances", ["project", q(D.PROJECT),
                               ["path", q("/" + ROOT), ["reference", q("#FLG%02d" % (i + 1))], ["unit", "1"]]]]]
        body.append(flag)
        body.append(wire(x, y, x, y + 2.54))
        body.append(glabel(net, x, y + 2.54, 0))

    sch = ["kicad_sch", ["version", "20250114"], ["generator", q("trashsense_gen")],
           ["generator_version", q("9.0")], ["uuid", q(ROOT)], ["paper", q("A2")],
           ["title_block", ["title", q(D.TITLE)], ["date", q(D.DATE)], ["rev", q(D.REV)],
            ["company", q("CSUN Citizen Science Club / RecyKOOL")],
            ["comment", "1", q("Generated from hardware/gen/design.py - edit that file, not this one")]],
           ["lib_symbols"] + [lib_symbol(s) for s in used]]
    sch.extend(body)
    sch.append(["sheet_instances", ["path", q("/"), ["page", q("1")]]])
    sch.append(["embedded_fonts", "no"])
    return sch


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(os.path.join(OUT_DIR, "trashsense.kicad_sym"), "w", encoding="utf8", newline="\n") as f:
        f.write(custom_lib_text() + "\n")
    with open(os.path.join(OUT_DIR, "sym-lib-table"), "w", encoding="utf8", newline="\n") as f:
        f.write('(sym_lib_table\n\t(version 7)\n\t(lib (name "trashsense")(type "KiCad")'
                '(uri "${KIPRJMOD}/trashsense.kicad_sym")(options "")(descr "Project symbols"))\n)\n')
    path = os.path.join(OUT_DIR, D.PROJECT + ".kicad_sch")
    with open(path, "w", encoding="utf8", newline="\n") as f:
        f.write(dump(build()) + "\n")
    # symbol UUIDs, so gen_pcb.py can link each footprint to its symbol
    with open(os.path.join(OUT_DIR, "..", "gen", "sch_uuids.json"), "w", encoding="utf8") as f:
        json.dump({"root": ROOT, "symbols": {p["ref"]: uid("sym", p["ref"]) for p in D.PARTS}}, f, indent=1)
    print("wrote", os.path.normpath(path))


if __name__ == "__main__":
    main()
