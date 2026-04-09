# noise-to-svg

Convert a black/white noise PNG into a styled SVG with a small GUI.

White pixel clusters are traced into compact vector paths via [Potrace](https://potrace.sourceforge.net/), keeping the file small enough for Figma (~100–500 KB). You pick the dot color and opacity before export — Figma can also change the fill color of the imported SVG layer.

## Setup (once)

```bash
brew install potrace
/opt/homebrew/bin/pip3.13 install -r requirements.txt --break-system-packages
```

## Run

```bash
/opt/homebrew/bin/python3.13 convert.py
```

## Usage

1. **Browse** — select your noise PNG
2. **Dot color** — type a hex value or click **Pick…**
3. **Opacity** — drag the slider (0 = invisible, 1 = fully opaque)
4. **Convert & Export SVG** — choose a save location

The exported SVG has a transparent background and a single `<g fill="…" opacity="…">` wrapping all paths — editable in Figma after import.
