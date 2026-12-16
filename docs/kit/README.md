# Kit prototype sheet

`kit-prototype.png` is the overview sheet for the kit prototype, the companion to `docs/overview/overview.png` (custom board, Rev A).

- `photos/` holds the kit photos: cropped, with metadata stripped.
- `renders/` holds the 3D views of the kit in the v3 case, rendered from `src/kit.scad`, which uses the exported Rev A case meshes and `enclosure/v3/hcsr04_holder.scad`. Render each scene (`inside`, `exploded`, `finished`) with OpenSCAD's Metallic colour scheme, as in `docs/overview/src/README.md`, then remove the background with `magick X_raw.png -transparent "srgb(170,170,255)" -background "#808080" -alpha background -trim +repage -resize 50% X.png`.
- `src/index.html` is the sheet. It uses the same style as `docs/overview/src/page/index.html`.

To re-render it, open the page at 1520 px wide in headless Chrome, then trim the screenshot to the page colour:

```bash
chrome --headless=new --hide-scrollbars --force-device-scale-factor=1 --window-size=1520,3400 --virtual-time-budget=8000 --screenshot=raw.png src/index.html
magick raw.png -background "#ebe8e2" -trim +repage -bordercolor "#ebe8e2" -border 40x40 kit-prototype.png
```
