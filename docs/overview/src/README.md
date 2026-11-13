# How the overview pictures and animations are made

These are the working files behind `docs/overview/`. They are not a one-command pipeline: the steps below were run by hand. They need KiCad 10, OpenSCAD, ffmpeg, ImageMagick and Python 3 with Pillow.

**Status:** the overview picture, `assembly.mp4` and `promo.mp4` are finished.

| File | What it does |
|---|---|
| `viz.scad` | The 3D scenes: `finished` (on a pole), `exploded`, and `case` (the printed parts alone, for the line drawing). It reads the case meshes from `enclosure/v3/` and the coloured board from `board/`. |
| `wrl2scad.py` | Turns KiCad's VRML export of the board into one STL per colour plus `board/board_model.scad`, so OpenSCAD can draw the board in colour. |
| `strip_zones.py` | Copies the board without its copper pours, so a layer plot shows the traces. Run it with KiCad's own Python. |
| `anim.scad`, `render_frames.py` | The assembly animation. OpenSCAD on Windows can render only one frame per run, so `render_frames.py` starts one process per frame. |
| `promo.scad`, `render_promo.py` | The promo video's five shots: title, exploded parts, the board, the sensor above a bin with the fill level rising, end card. |
| `compose_promo.py` | Puts each promo frame on a dark background with a soft shadow, adds the titles, the fill readout and the label that follows the sensor, and encodes `../promo.mp4`. |
| `prep_docs.py` | Flattens the pictures onto the page colour for the repo and reports the printed volume. |
| `page/index.html` | The overview page. It expects the pictures in `page/img/`. |

The generated folders (`board/`, `stl/`, the frame folders) are not committed.

## Steps

Run these from this folder. `KICAD` stands for KiCad's `bin` folder.

Coloured board model:

```bash
"$KICAD/kicad-cli" pcb export vrml --units mm --force -o board.wrl ../../../hardware/kicad/trash-sensor-node.kicad_pcb
```

```bash
python wrl2scad.py board.wrl board
```

Trace plot (the edge and hole colours were then changed by hand):

```bash
"$KICAD/python" strip_zones.py ../../../hardware/kicad/trash-sensor-node.kicad_pcb nozones.kicad_pcb
```

```bash
"$KICAD/kicad-cli" pcb export svg --layers "B.Cu,F.Cu,Edge.Cuts" --mode-single --page-size-mode 2 --exclude-drawing-sheet -o layout.svg nozones.kicad_pcb
```

Still pictures. The background colour of OpenSCAD's Metallic scheme is removed afterwards:

```bash
openscad -D "scene=\"exploded\"" --colorscheme=Metallic --imgsize=2000,2500 --camera=0,0,0,66,0,38,500 --autocenter --viewall --projection=p -o exp_raw.png viz.scad
```

```bash
openscad -D "scene=\"finished\"" --colorscheme=Metallic --imgsize=2200,2500 --camera=0,0,0,99,0,32,500 --autocenter --viewall --projection=p -o fin_raw.png viz.scad
```

```bash
magick fin_raw.png -transparent "srgb(170,170,255)" -background "#808080" -alpha background -trim +repage -resize 50% finished.png
```

The line drawing is edge detection on a white render of the `case` scene (`magick ... -canny 0x1+4%+12%`), combined with the outline of each part rendered alone (`-D "only=\"box\""`, `lid`, `mount`).

Assembly animation, 240 frames at 24 frames a second:

```bash
python render_frames.py binstl ../../../enclosure/v3
```

```bash
python render_frames.py frames 240 1440 6
```

```bash
ffmpeg -framerate 24 -i frames/f_%04d.png -f lavfi -i "color=c=0xebe8e2:s=1080x1080:r=24" -filter_complex "[0:v]colorkey=0xaaaaff:0.02:0.0,format=rgba,premultiply=inplace=1,scale=1080:1080:flags=lanczos[fg];[1:v][fg]overlay=alpha=premultiplied:shortest=1,tpad=stop_mode=clone:stop_duration=1.5,format=yuv420p" -c:v libx264 -crf 18 assembly.mp4
```

Promo video, 536 frames at 24 frames a second. `PROMO_ONLY=4` in front of the first command re-renders one shot:

```bash
python render_promo.py 2880 1620 7
```

```bash
python compose_promo.py
```

The shot lengths and the camera path of shot 4 appear in both `promo.scad` and `compose_promo.py`; change them together.

## What is assumed in the pictures

The probe's shape (22 mm body, 28 mm bell), the pole (76 mm), the hose clamps, the battery pack and, in the promo, the bin and its contents are simple stand-ins. The promo places the bin's back edge right at the pole, because the probe hangs only about 8 cm out from the pole. The wiring inside the box is not drawn.
