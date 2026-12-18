"""Check that the rev A fabrication package agrees with itself (issue #4).

  python tools/check_fab.py                # checks hardware/fab
  python tools/check_fab.py path/to/fab    # another copy, e.g. an unzipped release

Checks:
  - the Gerber/drill zip opens and every CRC is good
  - each zip entry matches the loose file in gerbers/ (line endings ignored),
    and the two hold the same set of Gerber/drill files
  - every file the Gerber job file lists is in the zip
  - BOM: Qty equals the number of references, no reference twice, fitted
    parts have a manufacturer part number
  - placement file: every fitted BOM part is placed, no DNP part is placed,
    nothing is placed that is not in the BOM (fiducials excepted), and the
    placement value matches the BOM value

Errors make the exit status 1. Warnings are printed but do not fail.
This reads files only; it does not need KiCad.
"""

import csv
import io
import json
import re
import sys
import zipfile
from pathlib import Path

DEFAULT_FAB = Path(__file__).resolve().parents[1] / "hardware" / "fab"
FIDUCIAL = re.compile(r"^FID\d+$")


def _one(fab, pattern):
    found = sorted(fab.glob(pattern))
    if len(found) != 1:
        raise FileNotFoundError(f"expected one {pattern} in {fab}, found {len(found)}")
    return found[0]


def _normal(data):
    return data.replace(b"\r\n", b"\n").rstrip(b"\n")


def read_bom(text):
    """Return a list of dicts for the soldered parts. Stops at the blank
    line before the off-board table."""
    lines = []
    for line in text.splitlines():
        if not line.strip():
            break
        lines.append(line)
    return list(csv.DictReader(io.StringIO("\n".join(lines))))


def read_pos(text):
    return list(csv.DictReader(io.StringIO(text)))


def check_bom_pos(bom_rows, pos_rows):
    errors, warnings = [], []
    fitted, dnp, value_of = {}, set(), {}
    for row in bom_rows:
        refs = row["Reference"].split()
        try:
            qty = int(row["Qty"])
        except ValueError:
            qty = -1
        if qty != len(refs):
            errors.append(f"BOM row {row['Reference']}: Qty {row['Qty']} but {len(refs)} references")
        is_dnp = row.get("DNP", "").strip().upper() == "DNP"
        if not is_dnp and not row.get("MPN", "").strip():
            errors.append(f"BOM row {row['Reference']}: fitted but no MPN")
        for ref in refs:
            if ref in fitted or ref in dnp:
                errors.append(f"{ref} appears twice in the BOM")
            (dnp.add(ref) if is_dnp else fitted.__setitem__(ref, row))
            value_of[ref] = row["Value"]
    placed = {}
    for row in pos_rows:
        ref = row["Ref"]
        if ref in placed:
            errors.append(f"{ref} placed twice")
        placed[ref] = row
    for ref in sorted(fitted, key=_natural):
        if ref not in placed:
            errors.append(f"{ref} is fitted in the BOM but missing from the placement file")
    for ref in sorted(placed, key=_natural):
        if ref in dnp:
            errors.append(f"{ref} is DNP in the BOM but in the placement file")
        elif ref not in fitted and not FIDUCIAL.match(ref):
            errors.append(f"{ref} is placed but not in the BOM")
        elif ref in fitted and placed[ref]["Val"] != value_of[ref]:
            warnings.append(f"{ref}: placement value {placed[ref]['Val']!r}, BOM value {value_of[ref]!r}")
    return errors, warnings, {
        "fitted": len(fitted), "dnp": sorted(dnp, key=_natural),
        "fiducials": sorted((r for r in placed if FIDUCIAL.match(r)), key=_natural),
        "bottom": sorted((r for r, row in placed.items() if row.get("Side", "").lower() == "bottom"),
                         key=_natural),
    }


def check_gerbers(zip_path, loose_dir):
    errors, warnings = [], []
    with zipfile.ZipFile(zip_path) as z:
        bad = z.testzip()
        if bad:
            errors.append(f"{zip_path.name}: CRC error in {bad}")
        names = {Path(n).name: n for n in z.namelist() if not n.endswith("/")}
        contents = {name: z.read(full) for name, full in names.items()}
    loose = {p.name: p for p in loose_dir.iterdir() if p.is_file()} if loose_dir.is_dir() else {}
    fab_ext = (".gbr", ".drl", ".gbrjob")
    for name in sorted(names):
        if name not in loose:
            warnings.append(f"{name} is in the zip but not in {loose_dir.name}/")
        elif _normal(contents[name]) != _normal(loose[name].read_bytes()):
            errors.append(f"{name}: zip copy differs from {loose_dir.name}/{name}")
    for name in sorted(loose):
        if name not in names:
            (errors if name.endswith(fab_ext) else warnings).append(
                f"{loose_dir.name}/{name} is not in the zip")
    jobs = [n for n in names if n.endswith(".gbrjob")]
    for job in jobs:
        listed = [f["Path"] for f in json.loads(contents[job]).get("FilesAttributes", [])]
        for path in listed:
            if Path(path).name not in names:
                errors.append(f"job file lists {path}, which is not in the zip")
    if not jobs:
        warnings.append("no Gerber job file in the zip")
    drills = sorted(n for n in names if n.endswith(".drl"))
    if not drills:
        errors.append("no drill file in the zip")
    return errors, warnings, {"zip_entries": len(names), "drills": drills}


def _natural(ref):
    match = re.match(r"([A-Za-z]+)(\d+)", ref)
    return (match.group(1), int(match.group(2))) if match else (ref, 0)


def check(fab):
    fab = Path(fab)
    bom_path = _one(fab, "*-bom.csv")
    pos_path = _one(fab, "*-pos.csv")
    zip_path = _one(fab, "*-gerbers.zip")
    e1, w1, parts = check_bom_pos(read_bom(bom_path.read_text(encoding="utf-8")),
                                  read_pos(pos_path.read_text(encoding="utf-8")))
    e2, w2, gerbers = check_gerbers(zip_path, fab / "gerbers")
    return e1 + e2, w1 + w2, {**parts, **gerbers}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    fab = Path(argv[0]) if argv else DEFAULT_FAB
    try:
        errors, warnings, info = check(fab)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(f"{fab}")
    print(f"  fitted parts: {info['fitted']}, DNP: {' '.join(info['dnp']) or 'none'}, "
          f"fiducials: {' '.join(info['fiducials']) or 'none'}")
    print(f"  bottom side: {' '.join(info['bottom']) or 'none'}")
    print(f"  zip entries: {info['zip_entries']}, drill files: {' '.join(info['drills'])}")
    for w in warnings:
        print(f"  warning: {w}")
    for e in errors:
        print(f"  ERROR: {e}")
    print("  OK" if not errors else f"  {len(errors)} error(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
