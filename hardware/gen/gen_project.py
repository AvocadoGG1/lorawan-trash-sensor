"""Write the KiCad project file (design rules, net classes) and library tables.

Run with any Python 3:  python gen_project.py
"""
import json
import os

import design as D

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "kicad")

# Manufacturing limits the board is checked against. They sit inside the
# standard 2-layer capability of the usual prototype fabs (6 mil trace/space,
# 0.3 mm drill), so no special process is needed.
RULES = {
    "allow_blind_buried_vias": False,
    "allow_microvias": False,
    "max_error": 0.005,
    "min_clearance": 0.15,
    "min_connection": 0.0,
    "min_copper_edge_clearance": 0.3,
    "min_groove_width": 0.0,
    "min_hole_clearance": 0.2,
    "min_hole_to_hole": 0.25,
    "min_microvia_diameter": 0.2,
    "min_microvia_drill": 0.1,
    "min_resolved_spokes": 1,
    "min_silk_clearance": 0.0,
    "min_text_height": 0.7,
    "min_text_thickness": 0.1,
    "min_through_hole_diameter": 0.3,
    "min_track_width": 0.15,
    "min_via_annular_width": 0.13,
    "min_via_diameter": 0.6,
    "solder_mask_to_copper_clearance": 0.0,
    "use_height_for_length_calcs": True,
}

RF_TRACK = 1.2     # coplanar waveguide centre conductor, see gen/rf_trace.py
RF_GAP = 0.2        # gap to the ground pour on each side (51 ohm on 1.6 mm FR-4)


def netclass(name, clearance, track, priority):
    return {
        "bus_width": 12, "clearance": clearance, "diff_pair_gap": 0.25,
        "diff_pair_via_gap": 0.25, "diff_pair_width": 0.2, "line_style": 0,
        "microvia_diameter": 0.3, "microvia_drill": 0.1, "name": name,
        "pcb_color": "rgba(0, 0, 0, 0.000)", "priority": priority,
        "schematic_color": "rgba(0, 0, 0, 0.000)", "track_width": track,
        "tuning_profile": "", "via_diameter": 0.6, "via_drill": 0.3, "wire_width": 6,
    }


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    pro = {
        "board": {
            "3dviewports": [],
            "design_settings": {
                "defaults": {},
                "diff_pair_dimensions": [],
                "drc_exclusions": [],
                "meta": {"version": 2},
                "rule_severities": {
                    # the terminal block is meant to sit flush with the board edge
                    "silk_edge_clearance": "ignore",
                    "lib_footprint_issues": "ignore",
                    "lib_footprint_mismatch": "ignore",
                },
                "rules": RULES,
                "track_widths": [0.0, 0.2, 0.3, 0.5, RF_TRACK],
                "via_dimensions": [{"diameter": 0.0, "drill": 0.0}, {"diameter": 0.6, "drill": 0.3}],
                "zones_allow_external_fillets": False,
            },
            "layer_pairs": [],
            "layer_presets": [],
            "viewports": [],
        },
        "boards": [],
        "cvpcb": {"equivalence_files": []},
        "libraries": {"pinned_footprint_libs": [], "pinned_symbol_libs": []},
        "meta": {"filename": D.PROJECT + ".kicad_pro", "version": 3},
        "net_settings": {
            "classes": [
                netclass("Default", 0.15, 0.2, 2147483647),
                netclass("Power", 0.15, 0.3, 0),
                netclass("RF", RF_GAP, RF_TRACK, 1),
            ],
            "meta": {"version": 5},
            "net_colors": None,
            "netclass_assignments": None,
            "netclass_patterns": (
                [{"netclass": "Power", "pattern": n} for n in D.POWER_NETS]
                + [{"netclass": "RF", "pattern": n} for n in D.RF_NETS]),
        },
        "pcbnew": {"last_paths": {}, "page_layout_descr_file": ""},
        "schematic": {"legacy_lib_dir": "", "legacy_lib_list": []},
        "sheets": [],
        "text_variables": {},
    }
    with open(os.path.join(OUT_DIR, D.PROJECT + ".kicad_pro"), "w", encoding="utf8", newline="\n") as f:
        json.dump(pro, f, indent=2)
        f.write("\n")
    with open(os.path.join(OUT_DIR, "sym-lib-table"), "w", encoding="utf8", newline="\n") as f:
        f.write('(sym_lib_table\n\t(version 7)\n\t(lib (name "trashsense")(type "KiCad")'
                '(uri "${KIPRJMOD}/trashsense.kicad_sym")(options "")(descr "Project symbols"))\n)\n')
    with open(os.path.join(OUT_DIR, "fp-lib-table"), "w", encoding="utf8", newline="\n") as f:
        f.write('(fp_lib_table\n\t(version 7)\n\t(lib (name "trashsense")(type "KiCad")'
                '(uri "${KIPRJMOD}/trashsense.pretty")(options "")(descr "Project footprints"))\n)\n')
    print("wrote project file and library tables")


if __name__ == "__main__":
    main()
