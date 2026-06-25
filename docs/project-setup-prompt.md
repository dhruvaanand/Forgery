# Forgery Project Setup Prompt

Use this prompt to initialize the project structure for Forgery.

```text
You are helping me build a project called Forgery.

Forgery is a handwriting synthesis and notebook rendering system. The goal is to take structured digital text, render it as realistic handwritten notebook pages, and export the result as images or PDFs. The name is a joke; for now, focus only on building the technical prototype.

The first MVP should not use machine learning. Start with a practical computer-vision and rendering pipeline:

1. Accept a real blank ruled notebook photo or scan as a page template.
2. Detect the notebook page area.
3. Perspective-correct or deskew the page when possible.
4. Detect ruled notebook baselines, remembering that lines may be slightly tilted rather than perfectly horizontal.
5. Estimate writing bounds, margins, line spacing, and baseline geometry.
6. Render input text onto those detected baselines.
7. Export a PNG first, then PDF.

Initial technical direction:

- Use Python for the core engine.
- Use OpenCV for page detection, perspective correction, thresholding, contours, and ruled-line detection.
- Use Pillow for text/image composition.
- Use ReportLab later for PDF export.
- Start with a CLI before building a backend or frontend.

The first target command should eventually look like:

python -m forgery render --template notebook.jpg --text input.txt --out output.png

Create a clean Python project structure for this prototype.

Suggested structure:

forgery/
  __init__.py
  cli.py
  detection/
    __init__.py
    page.py
    lines.py
    geometry.py
  rendering/
    __init__.py
    text_layout.py
    notebook.py
    export.py
  profiles/
    __init__.py
    glyphs.py
  utils/
    __init__.py
    image_io.py
tests/
  test_geometry.py
examples/
  input.txt
  README.md
docs/
  architecture.md
pyproject.toml
README.md

Implement only enough initial code to prove the structure:

- A CLI entrypoint with a `render` command.
- Image loading and output writing utilities.
- A baseline detection module stub that can return placeholder baselines.
- A simple renderer that draws text onto a notebook image using Pillow.
- A README explaining how to run the first prototype.

Important design choices:

- Keep the core pipeline independent from FastAPI or any web framework.
- Do not add React or frontend code yet.
- Do not add a database yet.
- Do not implement ML yet.
- Keep all algorithms modular so CV detection, glyph rendering, and export can improve independently.

Different possible future directions to preserve in the architecture:

1. Real Notebook Template Direction
   Use real scanned or photographed blank notebook pages as templates. Detect the page, lines, margins, and write directly onto the image. This gives realistic paper texture immediately.

2. Synthetic Notebook Direction
   Generate notebook paper from scratch using Pillow: ruled, graph, dot grid, Cornell, etc. This is easier to control but less realistic at first.

3. Glyph-Based Handwriting Direction
   Ask the user to fill out a calibration sheet, crop handwritten characters into glyph images, and render text by composing those real handwritten glyphs with jitter, rotation, scaling, baseline drift, and opacity variation.

4. Font-Based Direction
   Use handwriting fonts or generate a custom font from samples. This is easier for layout but less realistic and more repetitive.

5. Stroke-Based Direction
   Extract or model pen strokes and render characters as paths with pressure variation. This could look more natural but is harder than the glyph MVP.

6. ML / Neural Direction
   Eventually train or use a model for style transfer and handwriting generation. This is a future research track, not the first implementation.

Recommended first milestone:

Given:
- one clear blank ruled notebook image
- one plain text file

Produce:
- one output PNG where the text is placed naturally along detected or placeholder notebook baselines.

After creating the structure, run a basic smoke test or example command if possible.
```

