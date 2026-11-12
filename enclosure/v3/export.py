"""Export the v3 enclosure: STL and 3MF for each printed part, plus preview pictures.

    python export.py            everything
    python export.py previews   pictures only (needs the STL files)

OpenSCAD is found through the OPENSCAD environment variable, PATH, or the
default Windows install folder. OpenSCAD 2021.01 cannot write 3MF, so the 3MF
files are built here from the STL meshes.
"""
import os
import shutil
import struct
import subprocess
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
SCAD = os.path.join(HERE, "trash_sensor_v3.scad")
PARTS = ["box", "lid", "mount_pole", "mount_wall"]
# name, part, camera (target x,y,z, rotation x,y,z, distance)
VIEWS = [
    ("preview", "assembly", "65,50,5,62,0,305,560"),
    ("preview_bottom", "assembly", "65,50,-20,118,0,200,620"),
    ("preview_inside", "inside", "62,44,10,35,0,10,330"),
    ("preview_wall", "assembly_wall", "65,50,5,62,0,125,560"),
]


def find_openscad():
    for c in (os.environ.get("OPENSCAD"), shutil.which("openscad"),
              "C:/Program Files/OpenSCAD/openscad.com"):
        if c and os.path.exists(c):
            return c
    sys.exit("OpenSCAD not found; set OPENSCAD")


OPENSCAD = find_openscad()


def scad(*args):
    r = subprocess.run([OPENSCAD] + list(args) + [SCAD], capture_output=True, text=True, cwd=HERE)
    if r.returncode != 0:
        sys.exit("openscad %s failed:\n%s" % (" ".join(args), r.stderr[-2000:]))
    return r.stderr


def read_stl(path):
    """Return a list of triangles, each three (x, y, z) tuples. ASCII or binary."""
    with open(path, "rb") as f:
        data = f.read()
    tris = []
    if data[:5] == b"solid" and b"facet" in data[:400]:
        pts = []
        for line in data.decode("ascii", "replace").splitlines():
            line = line.strip()
            if line.startswith("vertex"):
                pts.append(tuple(float(v) for v in line.split()[1:4]))
                if len(pts) == 3:
                    tris.append(tuple(pts))
                    pts = []
    else:
        n = struct.unpack_from("<I", data, 80)[0]
        for i in range(n):
            v = struct.unpack_from("<9f", data, 84 + i * 50 + 12)
            tris.append((v[0:3], v[3:6], v[6:9]))
    return tris


def write_3mf(tris, path, name):
    index, verts, faces = {}, [], []
    for t in tris:
        f = []
        for p in t:
            k = tuple(round(c, 5) for c in p)
            if k not in index:
                index[k] = len(verts)
                verts.append(k)
            f.append(index[k])
        if len(set(f)) == 3:
            faces.append(f)
    model = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<model unit="millimeter" xml:lang="en-US" '
             'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">',
             ' <metadata name="Title">%s</metadata>' % name,
             ' <resources>', '  <object id="1" type="model" name="%s">' % name, '   <mesh>', '    <vertices>']
    model += ['     <vertex x="%g" y="%g" z="%g"/>' % v for v in verts]
    model += ['    </vertices>', '    <triangles>']
    model += ['     <triangle v1="%d" v2="%d" v3="%d"/>' % tuple(f) for f in faces]
    model += ['    </triangles>', '   </mesh>', '  </object>', ' </resources>',
              ' <build>', '  <item objectid="1"/>', ' </build>', '</model>']
    types = ('<?xml version="1.0" encoding="UTF-8"?>'
             '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
             '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
             '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
             '</Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Target="/3D/3dmodel.model" Id="rel0" '
            'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>'
            '</Relationships>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", types)
        z.writestr("_rels/.rels", rels)
        z.writestr("3D/3dmodel.model", "\n".join(model))
    return len(verts), len(faces)


def export_part(part):
    scad("-D", 'part="%s"' % part, "-o", part + ".stl")
    tris = read_stl(os.path.join(HERE, part + ".stl"))
    nv, nf = write_3mf(tris, os.path.join(HERE, part + ".3mf"), part)
    xs = [p[i] for t in tris for p in t for i in (0,)]
    ys = [p[1] for t in tris for p in t]
    zs = [p[2] for t in tris for p in t]
    return "%-11s %6d triangles, %.1f x %.1f x %.1f mm" % (
        part, nf, max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs))


def previews():
    for name, part, cam in VIEWS:
        scad("-D", 'part="%s"' % part, "-D", "from_stl=true", "--imgsize=1400,1000",
             "--camera=" + cam, "--projection=p", "-o", name + ".png")
        print("picture:", name + ".png")


if __name__ == "__main__":
    if sys.argv[1:] != ["previews"]:
        with ThreadPoolExecutor(4) as pool:
            for line in pool.map(export_part, PARTS):
                print(line)
    previews()
