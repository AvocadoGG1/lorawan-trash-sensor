# Kit prototype sheet

`kit-prototype.png` is the overview sheet for the kit prototype, the companion to `docs/overview/overview.png` (custom board, Rev A).

- `photos/` holds the kit photos: cropped, with metadata stripped.
- `src/index.html` is the sheet. It uses the same style as `docs/overview/src/page/index.html`.

To re-render it, open the page at 1520 px wide in headless Chrome, then trim the screenshot to the page colour:

```bash
chrome --headless=new --hide-scrollbars --force-device-scale-factor=1 --window-size=1520,2400 --virtual-time-budget=8000 --screenshot=raw.png src/index.html
magick raw.png -background "#ebe8e2" -trim +repage -bordercolor "#ebe8e2" -border 40x40 kit-prototype.png
```
