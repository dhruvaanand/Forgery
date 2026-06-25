from __future__ import annotations

from statistics import median

from PIL import Image

from forgery.detection.geometry import Baseline, NotebookGeometry, fallback_geometry


def detect_notebook_geometry(image: Image.Image) -> NotebookGeometry:
    """Detect ruled notebook baselines.

    OpenCV is optional at this stage. If it is missing, or if detection cannot
    find enough usable lines, the system returns a deterministic fallback so
    rendering can still be developed and tested.
    """

    try:
        import cv2  # type: ignore
        import numpy as np  # type: ignore
    except Exception:
        return fallback_geometry(*image.size)

    width, height = image.size
    rgb = image.convert("RGB")
    arr = np.array(rgb)
    gray = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY)
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    edges = cv2.Canny(blurred, 50, 150, apertureSize=3)

    min_line_length = max(120, int(width * 0.25))
    max_line_gap = max(8, int(width * 0.015))
    raw_lines = cv2.HoughLinesP(
        edges,
        rho=1,
        theta=np.pi / 180,
        threshold=80,
        minLineLength=min_line_length,
        maxLineGap=max_line_gap,
    )

    if raw_lines is None:
        return fallback_geometry(width, height)

    candidates: list[tuple[int, int, int, int, float]] = []
    for raw in raw_lines:
        x1, y1, x2, y2 = [int(value) for value in raw[0]]
        dx = x2 - x1
        dy = y2 - y1
        if dx == 0:
            continue
        slope = dy / dx
        if abs(slope) > 0.12:
            continue
        if abs(dx) < min_line_length:
            continue
        candidates.append((x1, y1, x2, y2, slope))

    if len(candidates) < 4:
        return fallback_geometry(width, height)

    dominant_slope = float(median([line[4] for line in candidates]))
    y_values = sorted(
        int(((y1 - dominant_slope * x1) + (y2 - dominant_slope * x2)) / 2)
        for x1, y1, x2, y2, _ in candidates
    )
    clusters = _cluster_positions(y_values, max_gap=max(8, int(height * 0.006)))

    if len(clusters) < 4:
        return fallback_geometry(width, height)

    y_centers = [int(median(cluster)) for cluster in clusters]
    spacings = [
        b - a
        for a, b in zip(y_centers, y_centers[1:])
        if 20 <= b - a <= height * 0.12
    ]
    if not spacings:
        return fallback_geometry(width, height)

    line_spacing = float(median(spacings))
    left_margin = int(width * 0.12)
    right_margin = int(width * 0.92)
    top_margin = max(0, y_centers[0] - int(line_spacing * 0.8))
    bottom_margin = min(height, y_centers[-1] + int(line_spacing * 0.8))

    baselines = tuple(
        Baseline(
            index=index,
            x_start=left_margin,
            x_end=right_margin,
            slope=dominant_slope,
            intercept=float(y),
        )
        for index, y in enumerate(y_centers)
    )

    return NotebookGeometry(
        width=width,
        height=height,
        left_margin=left_margin,
        right_margin=right_margin,
        top_margin=top_margin,
        bottom_margin=bottom_margin,
        line_spacing=line_spacing,
        baselines=baselines,
        source="opencv-hough",
    )


def _cluster_positions(values: list[int], max_gap: int) -> list[list[int]]:
    if not values:
        return []

    clusters = [[values[0]]]
    for value in values[1:]:
        if value - clusters[-1][-1] <= max_gap:
            clusters[-1].append(value)
        else:
            clusters.append([value])
    return clusters

