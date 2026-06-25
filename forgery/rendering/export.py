from __future__ import annotations

from pathlib import Path

from PIL import Image


def save_image(image: Image.Image, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    suffix = path.suffix.lower()

    if suffix == ".pdf":
        image.convert("RGB").save(path, "PDF", resolution=300.0)
        return

    image.save(path)

