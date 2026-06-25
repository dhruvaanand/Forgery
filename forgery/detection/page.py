from __future__ import annotations

from math import hypot
from typing import Any

from PIL import Image


def normalize_page(image: Image.Image) -> Image.Image:
    """Return a page-normalized image.

    This is a placeholder for future page contour detection and perspective
    correction. For the first scaffold, callers receive the original image.
    """

    return image.convert("RGB")


def normalize_page_from_geometry(image: Image.Image, data: dict[str, Any]) -> Image.Image:
    corners = data.get("page_corners") or data.get("corners")
    if not corners:
        return normalize_page(image)

    top_left = _point(corners["top_left"])
    top_right = _point(corners["top_right"])
    bottom_right = _point(corners["bottom_right"])
    bottom_left = _point(corners["bottom_left"])

    output_width = int(
        data.get(
            "page_width",
            max(_distance(top_left, top_right), _distance(bottom_left, bottom_right)),
        )
    )
    output_height = int(
        data.get(
            "page_height",
            max(_distance(top_left, bottom_left), _distance(top_right, bottom_right)),
        )
    )

    if output_width <= 0 or output_height <= 0:
        raise ValueError("page_width and page_height must be greater than zero.")

    # Pillow QUAD data order is upper-left, lower-left, lower-right, upper-right.
    quad = (
        top_left[0],
        top_left[1],
        bottom_left[0],
        bottom_left[1],
        bottom_right[0],
        bottom_right[1],
        top_right[0],
        top_right[1],
    )
    return image.convert("RGB").transform(
        (output_width, output_height),
        Image.Transform.QUAD,
        quad,
        resample=Image.Resampling.BICUBIC,
    )


def _point(value: list[int | float] | tuple[int | float, int | float]) -> tuple[float, float]:
    if len(value) != 2:
        raise ValueError("Corner points must contain exactly two values.")
    return float(value[0]), float(value[1])


def _distance(a: tuple[float, float], b: tuple[float, float]) -> float:
    return hypot(a[0] - b[0], a[1] - b[1])
