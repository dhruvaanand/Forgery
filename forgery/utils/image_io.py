from __future__ import annotations

from pathlib import Path

from PIL import Image


def load_image(path: Path) -> Image.Image:
    if not path.exists():
        raise FileNotFoundError(path)
    return Image.open(path).convert("RGB")

