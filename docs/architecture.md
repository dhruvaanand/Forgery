# Forgery Architecture

Forgery starts as a Python CLI, not a web app.

## Current Pipeline

```text
input text
  -> notebook template image
  -> baseline detection or fallback geometry
  -> text layout
  -> image rendering
  -> PNG/PDF export
```

## Module Boundaries

- `forgery.detection`: page and ruled-line detection.
- `forgery.rendering`: text layout, notebook composition, and export.
- `forgery.profiles`: future handwriting glyph profiles.
- `forgery.utils`: shared image IO helpers.

## Near-Term Work

1. Test baseline detection on a real blank ruled notebook image.
2. Add page corner detection and perspective correction.
3. Improve line detection to support tilted straight baselines.
4. Add glyph-based handwriting once template rendering is stable.

## Future Directions

- Real notebook template rendering.
- Synthetic notebook generation.
- Glyph-based handwriting calibration.
- Font-based fallback rendering.
- Stroke-based handwriting rendering.
- ML-based handwriting generation.

