from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw


@dataclass(frozen=True)
class Baseline:
    """A writing baseline represented as a straight line segment."""

    index: int
    x_start: float
    x_end: float
    slope: float
    intercept: float

    def y_at(self, x: float) -> float:
        return self.slope * x + self.intercept

    def to_dict(self) -> dict[str, float | int]:
        return {
            "index": self.index,
            "x_start": self.x_start,
            "x_end": self.x_end,
            "slope": self.slope,
            "intercept": self.intercept,
        }


@dataclass(frozen=True)
class NotebookGeometry:
    width: int
    height: int
    left_margin: int
    right_margin: int
    top_margin: int
    bottom_margin: int
    line_spacing: float
    baselines: tuple[Baseline, ...]
    source: str = "fallback"

    @property
    def writing_width(self) -> int:
        return self.right_margin - self.left_margin

    def to_dict(self) -> dict[str, object]:
        return {
            "width": self.width,
            "height": self.height,
            "left_margin": self.left_margin,
            "right_margin": self.right_margin,
            "top_margin": self.top_margin,
            "bottom_margin": self.bottom_margin,
            "line_spacing": self.line_spacing,
            "source": self.source,
            "baselines": [baseline.to_dict() for baseline in self.baselines],
        }

    def draw_debug(self, image: Image.Image) -> Image.Image:
        debug = image.convert("RGB").copy()
        draw = ImageDraw.Draw(debug)
        draw.rectangle(
            [
                self.left_margin,
                self.top_margin,
                self.right_margin,
                self.bottom_margin,
            ],
            outline="#f59e0b",
            width=3,
        )
        for baseline in self.baselines:
            y0 = baseline.y_at(baseline.x_start)
            y1 = baseline.y_at(baseline.x_end)
            draw.line(
                [(baseline.x_start, y0), (baseline.x_end, y1)],
                fill="#16a34a",
                width=3,
            )
        return debug


def fallback_geometry(width: int, height: int) -> NotebookGeometry:
    left_margin = int(width * 0.15)
    right_margin = int(width * 0.91)
    top_margin = int(height * 0.14)
    bottom_margin = int(height * 0.9)
    line_spacing = max(42, int(height * 0.032))

    baselines: list[Baseline] = []
    y = top_margin
    index = 0
    while y <= bottom_margin:
        baselines.append(
            Baseline(
                index=index,
                x_start=left_margin,
                x_end=right_margin,
                slope=0.0,
                intercept=float(y),
            )
        )
        index += 1
        y += line_spacing

    return NotebookGeometry(
        width=width,
        height=height,
        left_margin=left_margin,
        right_margin=right_margin,
        top_margin=top_margin,
        bottom_margin=bottom_margin,
        line_spacing=float(line_spacing),
        baselines=tuple(baselines),
        source="fallback",
    )


def manual_geometry(width: int, height: int, data: dict[str, Any]) -> NotebookGeometry:
    if "baselines" in data:
        return explicit_baseline_geometry(width=width, height=height, data=data)

    left_margin = int(data["left_margin"])
    right_margin = int(data["right_margin"])
    first_baseline_y = float(data["first_baseline_y"])
    line_spacing = float(data["line_spacing"])
    slope = float(data.get("slope", 0.0))

    if "last_baseline_y" in data:
        last_baseline_y = float(data["last_baseline_y"])
        line_count = int((last_baseline_y - first_baseline_y) // line_spacing) + 1
    else:
        line_count = int(data["line_count"])
        last_baseline_y = first_baseline_y + (line_count - 1) * line_spacing

    if line_count <= 0:
        raise ValueError("Manual geometry must produce at least one baseline.")
    if right_margin <= left_margin:
        raise ValueError("right_margin must be greater than left_margin.")
    if line_spacing <= 0:
        raise ValueError("line_spacing must be greater than zero.")

    baselines = tuple(
        Baseline(
            index=index,
            x_start=left_margin,
            x_end=right_margin,
            slope=slope,
            intercept=first_baseline_y + index * line_spacing,
        )
        for index in range(line_count)
    )

    top_margin = int(data.get("top_margin", max(0, first_baseline_y - line_spacing)))
    bottom_margin = int(
        data.get("bottom_margin", min(height, last_baseline_y + line_spacing))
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
        source="manual",
    )


def explicit_baseline_geometry(width: int, height: int, data: dict[str, Any]) -> NotebookGeometry:
    raw_baselines = data.get("baselines") or []
    if not raw_baselines:
        raise ValueError("baselines must contain at least one line segment.")

    baselines: list[Baseline] = []
    for index, raw in enumerate(raw_baselines):
        x_start = float(raw["x_start"])
        y_start = float(raw["y_start"])
        x_end = float(raw["x_end"])
        y_end = float(raw["y_end"])
        dx = x_end - x_start
        slope = 0.0 if abs(dx) < 0.0001 else (y_end - y_start) / dx
        intercept = y_start - slope * x_start
        baselines.append(
            Baseline(
                index=index,
                x_start=x_start,
                x_end=x_end,
                slope=slope,
                intercept=intercept,
            )
        )

    y_values = [baseline.y_at(baseline.x_start) for baseline in baselines]
    spacings = [
        abs(next_y - current_y)
        for current_y, next_y in zip(y_values, y_values[1:])
        if abs(next_y - current_y) > 0
    ]
    line_spacing = sum(spacings) / len(spacings) if spacings else float(data.get("line_spacing", 1))
    left_margin = int(data.get("left_margin", min(baseline.x_start for baseline in baselines)))
    right_margin = int(data.get("right_margin", max(baseline.x_end for baseline in baselines)))
    top_margin = int(data.get("top_margin", max(0, min(y_values) - line_spacing)))
    bottom_margin = int(data.get("bottom_margin", min(height, max(y_values) + line_spacing)))

    return NotebookGeometry(
        width=width,
        height=height,
        left_margin=left_margin,
        right_margin=right_margin,
        top_margin=top_margin,
        bottom_margin=bottom_margin,
        line_spacing=line_spacing,
        baselines=tuple(baselines),
        source="manual-explicit",
    )


def load_manual_geometry(
    path: Path,
    width: int,
    height: int,
    data: dict[str, Any] | None = None,
) -> NotebookGeometry:
    import json

    if data is None:
        data = json.loads(path.read_text(encoding="utf-8"))
    return manual_geometry(width=width, height=height, data=data)
