# Web App

The local app has two processes:

```bash
.venv/bin/uvicorn backend.app.main:app --host 127.0.0.1 --port 8765 --reload
```

```bash
cd frontend
npm run dev
```

Open the Vite URL and use the app from the browser. The API is file-backed and uses the existing project folders:

- `profiles/default`
- `examples`
- `exports`

Current pages:

- Desk Overview
- Profiles
- Calibration
- Glyph Review
- Composer
- Notebook Templates
- Exports

## Notebook Alignment Editor

Use the Templates page for notebook photo alignment:

1. Pick `Left ruled notebook` or `Right ruled notebook`.
2. In `Corners` mode, drag the orange handles to the physical page corners.
3. Click `Flatten`.
4. In `Lines` mode, drag green baseline endpoints.
5. Use `Generate between first/last` for an initial set of uneven editable lines.
6. Click `Save Geometry`.
7. Click `Test Render`.

The saved geometry supports explicit per-line segments:

```json
{
  "page_corners": {
    "top_left": [65, 60],
    "top_right": [420, 42],
    "bottom_right": [404, 535],
    "bottom_left": [62, 532]
  },
  "baselines": [
    { "x_start": 70, "y_start": 82, "x_end": 400, "y_end": 80 }
  ]
}
```
