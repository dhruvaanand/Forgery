# Forgery

Who's doing assignments themselves in the big '26 anyway
claude my g


## Quick Start

Run the smoke example:

```bash
python3 -m forgery render --text examples/input.txt --out examples/output.png --debug-lines examples/debug-lines.png
```

Generate a blank synthetic ruled template:

```bash
python3 -m forgery make-template --out examples/blank-template.png
```

Generate the handwriting calibration template:

```bash
python3 -m forgery make-handwriting-template --out examples/handwriting-template.pdf --manifest examples/handwriting-template.manifest.json --png-dir examples
```

Print `examples/handwriting-template.pdf` at 100%, write inside the boxes with a dark pen, then scan or photograph both pages.

Extract a handwriting profile from filled scans:

```bash
python3 -m forgery extract-handwriting \
  --scan examples/filled-handwriting-page-1.jpg \
  --scan examples/filled-handwriting-page-2.jpg \
  --manifest examples/handwriting-template.manifest.json \
  --out profiles/default
```

Check `profiles/default/contact-sheet.png` to see whether the crops look usable.

Generate review sheets and a reject list:

```bash
python3 -m forgery review-profile --profile profiles/default --out profiles/default/review
```

Open the review PNGs, then add bad crop IDs to `profiles/default/rejects.json`. The renderer skips rejected glyphs automatically.

Check usable glyph counts after rejects:

```bash
python3 -m forgery profile-stats --profile profiles/default
```

Render digital handwriting from the extracted profile:

```bash
python3 -m forgery render-handwriting --profile profiles/default --inline-text "HELLO" --out examples/hello-handwriting.png
```

Render onto a notebook template using the handwriting profile:

```bash
python3 -m forgery render \
  --template examples/ruled-notebook-left.jpg \
  --geometry examples/left.geometry.json \
  --profile profiles/default \
  --text examples/input.txt \
  --out examples/left-handwritten.png \
  --debug-lines examples/left-handwritten-debug.png
```

Inspect detected or inferred notebook geometry:

```bash
python3 -m forgery detect --template examples/blank-template.png --out-json examples/geometry.json --debug-lines examples/detected-lines.png
```

When you have a real blank notebook scan/photo:

```bash
python3 -m forgery render --template path/to/notebook.jpg --text examples/input.txt --out examples/real-output.png --debug-lines examples/real-debug-lines.png
```

For messy real photos, use manual geometry first:

```bash
python3 -m forgery detect --template path/to/notebook.jpg --geometry examples/manual-geometry.json --debug-lines examples/manual-debug-lines.png

python3 -m forgery render --template path/to/notebook.jpg --geometry examples/manual-geometry.json --text examples/input.txt --out examples/manual-output.png --debug-lines examples/manual-render-debug.png
```

Edit `examples/manual-geometry.json` until the green debug lines sit on the ruled notebook lines.

Manual geometry fields:

```json
{
  "page_corners": {
    "top_left": [65, 60],
    "top_right": [420, 42],
    "bottom_right": [404, 535],
    "bottom_left": [62, 532]
  },
  "left_margin": 70,
  "right_margin": 400,
  "first_baseline_y": 82,
  "last_baseline_y": 520,
  "line_spacing": 19,
  "slope": 0
}
```

If `page_corners` is present, the template is flattened first. The margin and baseline values are then interpreted in that flattened page, not the original photo.

## Project Shape

```text
forgery/
  cli.py
  detection/
    geometry.py
    lines.py
    page.py
  rendering/
    export.py
    notebook.py
    text_layout.py
  profiles/
    glyphs.py
  utils/
    image_io.py
tests/
examples/
docs/
```

## Next Needed User Input

To move past the scaffold, provide one clear blank ruled notebook photo or scan. The image should show one page, flat enough to read, with good lighting and visible ruling lines.
