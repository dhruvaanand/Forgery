from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw


@dataclass(frozen=True)
class ExtractedGlyph:
    field_id: str
    page: int
    kind: str
    label: str
    path: Path
    ink_pixels: int

    def to_dict(self) -> dict[str, object]:
        return {
            "field_id": self.field_id,
            "page": self.page,
            "kind": self.kind,
            "label": self.label,
            "path": str(self.path),
            "ink_pixels": self.ink_pixels,
        }


@dataclass(frozen=True)
class InkComponent:
    pixels: tuple[tuple[int, int], ...]
    bbox: tuple[int, int, int, int]
    centroid: tuple[float, float]

    @property
    def area(self) -> int:
        return len(self.pixels)


def extract_handwriting_profile(
    scans: list[Path],
    manifest_path: Path,
    output_dir: Path,
    threshold: int = 145,
    padding: int = 6,
    min_ink_pixels: int = 8,
    debug_dir: Path | None = None,
) -> dict[str, object]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    fields = manifest["fields"]
    scans_by_page = _load_scans_by_page(scans)

    output_dir.mkdir(parents=True, exist_ok=True)
    glyph_dir = output_dir / "glyphs"
    glyph_dir.mkdir(parents=True, exist_ok=True)
    if debug_dir:
        debug_dir.mkdir(parents=True, exist_ok=True)

    extracted: list[ExtractedGlyph] = []
    skipped: list[dict[str, object]] = []

    for field in fields:
        page_number = int(field["page"])
        scan = scans_by_page[page_number]
        crop_box = _scaled_bbox(
            field["bbox"],
            scan_size=scan.size,
            manifest_size=(int(manifest["width"]), int(manifest["height"])),
        )
        crop = scan.crop(crop_box)
        glyph, ink_pixels = _isolate_ink(crop, threshold=threshold, padding=padding)

        if ink_pixels < min_ink_pixels:
            skipped.append(
                {
                    "field_id": field["field_id"],
                    "page": page_number,
                    "kind": field["kind"],
                    "label": field["label"],
                    "reason": "not_enough_ink",
                    "ink_pixels": ink_pixels,
                }
            )
            continue

        label_slug = _label_slug(str(field["label"]))
        variant_index = _next_variant_index(extracted, str(field["kind"]), str(field["label"]))
        relative_path = (
            Path("glyphs")
            / str(field["kind"])
            / label_slug
            / f"{label_slug}_{variant_index:03d}.png"
        )
        path = output_dir / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        glyph.save(path)

        extracted.append(
            ExtractedGlyph(
                field_id=str(field["field_id"]),
                page=page_number,
                kind=str(field["kind"]),
                label=str(field["label"]),
                path=relative_path,
                ink_pixels=ink_pixels,
            )
        )

        if debug_dir:
            debug_crop = crop.convert("RGB")
            debug_crop.save(debug_dir / f"{field['field_id']}_{label_slug}.jpg")

    profile = {
        "profile_id": output_dir.name,
        "template": manifest["template"],
        "source_manifest": str(manifest_path),
        "scans": [str(path) for path in scans],
        "threshold": threshold,
        "padding": padding,
        "glyph_count": len(extracted),
        "skipped_count": len(skipped),
        "glyphs": [glyph.to_dict() for glyph in extracted],
        "skipped": skipped,
    }
    (output_dir / "profile.json").write_text(json.dumps(profile, indent=2), encoding="utf-8")
    _write_contact_sheet(extracted, output_dir / "contact-sheet.png", output_dir)

    return profile


def _load_scans_by_page(scans: list[Path]) -> dict[int, Image.Image]:
    if not scans:
        raise ValueError("At least one scan path is required.")

    result: dict[int, Image.Image] = {}
    for index, path in enumerate(scans, start=1):
        result[index] = Image.open(path).convert("RGB")
    return result


def _scaled_bbox(
    bbox: dict[str, int],
    scan_size: tuple[int, int],
    manifest_size: tuple[int, int],
) -> tuple[int, int, int, int]:
    scan_w, scan_h = scan_size
    manifest_w, manifest_h = manifest_size
    sx = scan_w / manifest_w
    sy = scan_h / manifest_h

    x0 = int(round(int(bbox["x0"]) * sx))
    y0 = int(round(int(bbox["y0"]) * sy))
    x1 = int(round(int(bbox["x1"]) * sx))
    y1 = int(round(int(bbox["y1"]) * sy))
    return x0, y0, x1, y1


def _isolate_ink(crop: Image.Image, threshold: int, padding: int) -> tuple[Image.Image, int]:
    gray = crop.convert("L")
    mask = gray.point(lambda value: 255 if value < threshold else 0, mode="L")
    mask = _keep_handwriting_components(mask, min_pixels=7)
    bbox = mask.getbbox()
    if bbox is None:
        return Image.new("RGBA", (1, 1), (0, 0, 0, 0)), 0

    x0, y0, x1, y1 = bbox
    x0 = max(0, x0 - padding)
    y0 = max(0, y0 - padding)
    x1 = min(crop.width, x1 + padding)
    y1 = min(crop.height, y1 + padding)

    crop = crop.crop((x0, y0, x1, y1))
    mask = mask.crop((x0, y0, x1, y1))
    ink_pixels = mask.histogram()[255]

    transparent = Image.new("RGBA", crop.size, (0, 0, 0, 0))
    ink_layer = Image.new("RGBA", crop.size, (20, 29, 42, 255))
    return Image.composite(ink_layer, transparent, mask), ink_pixels


def _keep_handwriting_components(mask: Image.Image, min_pixels: int) -> Image.Image:
    components = _find_components(mask)
    output = Image.new("L", mask.size, 0)
    output_pixels = output.load()
    if not components:
        return output

    components = [component for component in components if component.area >= min_pixels]
    if not components:
        return output

    primary = _choose_primary_component(components, mask.size)
    kept = [
        component
        for component in components
        if component is primary or _is_near_primary(component, primary)
    ]

    for component in kept:
        for x, y in component.pixels:
            output_pixels[x, y] = 255

    return output


def _find_components(mask: Image.Image) -> list[InkComponent]:
    width, height = mask.size
    pixels = mask.load()
    visited: set[tuple[int, int]] = set()
    components: list[InkComponent] = []

    for y in range(height):
        for x in range(width):
            if pixels[x, y] == 0 or (x, y) in visited:
                continue

            component: list[tuple[int, int]] = []
            stack = [(x, y)]
            visited.add((x, y))

            while stack:
                cx, cy = stack.pop()
                component.append((cx, cy))
                for nx in range(max(0, cx - 1), min(width, cx + 2)):
                    for ny in range(max(0, cy - 1), min(height, cy + 2)):
                        if pixels[nx, ny] == 0 or (nx, ny) in visited:
                            continue
                        visited.add((nx, ny))
                        stack.append((nx, ny))

            xs = [point[0] for point in component]
            ys = [point[1] for point in component]
            components.append(
                InkComponent(
                    pixels=tuple(component),
                    bbox=(min(xs), min(ys), max(xs) + 1, max(ys) + 1),
                    centroid=(sum(xs) / len(xs), sum(ys) / len(ys)),
                )
            )

    return components


def _choose_primary_component(
    components: list[InkComponent],
    size: tuple[int, int],
) -> InkComponent:
    center_x = size[0] / 2
    center_y = size[1] / 2

    def score(component: InkComponent) -> float:
        dx = abs(component.centroid[0] - center_x) / max(1, size[0])
        dy = abs(component.centroid[1] - center_y) / max(1, size[1])
        return component.area * (1.0 - min(0.75, dx + dy))

    return max(components, key=score)


def _is_near_primary(component: InkComponent, primary: InkComponent) -> bool:
    largest_allowed_ratio = 0.08
    if component.area >= primary.area * 0.35:
        return True

    px0, py0, px1, py1 = primary.bbox
    cx0, cy0, cx1, cy1 = component.bbox
    primary_w = px1 - px0
    primary_h = py1 - py0
    expand_x = max(18, int(primary_w * 1.2))
    expand_y = max(22, int(primary_h * 1.8))
    near_box = (
        px0 - expand_x,
        py0 - expand_y,
        px1 + expand_x,
        py1 + expand_y,
    )

    component_center_x, component_center_y = component.centroid
    inside_near_box = (
        near_box[0] <= component_center_x <= near_box[2]
        and near_box[1] <= component_center_y <= near_box[3]
    )
    return inside_near_box and component.area >= max(3, int(primary.area * largest_allowed_ratio))


def _next_variant_index(extracted: list[ExtractedGlyph], kind: str, label: str) -> int:
    return sum(1 for glyph in extracted if glyph.kind == kind and glyph.label == label) + 1


def _label_slug(label: str) -> str:
    names = {
        ".": "period",
        ",": "comma",
        "!": "exclamation",
        "?": "question",
        ";": "semicolon",
        ":": "colon",
        "'": "apostrophe",
        '"': "quote",
        "(": "left_paren",
        ")": "right_paren",
        "-": "hyphen",
        "/": "slash",
        "&": "ampersand",
        "+": "plus",
        "=": "equals",
        "#": "hash",
    }
    if label in names:
        return names[label]
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", label.strip()).strip("_").lower()
    return slug or "blank"


def _write_contact_sheet(
    extracted: list[ExtractedGlyph],
    path: Path,
    profile_dir: Path,
    limit: int = 160,
) -> None:
    if not extracted:
        return

    thumb_w = 104
    thumb_h = 82
    label_h = 24
    gap = 10
    cols = 8
    rows = min((min(len(extracted), limit) + cols - 1) // cols, 24)
    width = cols * thumb_w + (cols + 1) * gap
    height = rows * (thumb_h + label_h) + (rows + 1) * gap

    sheet = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(sheet)

    for index, glyph in enumerate(extracted[: limit]):
        row = index // cols
        col = index % cols
        x = gap + col * (thumb_w + gap)
        y = gap + row * (thumb_h + label_h + gap)
        image = Image.open(profile_dir / glyph.path).convert("RGBA")
        image.thumbnail((thumb_w, thumb_h), Image.Resampling.LANCZOS)
        white = Image.new("RGBA", (thumb_w, thumb_h), (255, 255, 255, 255))
        px = x + (thumb_w - image.width) // 2
        py = y + (thumb_h - image.height) // 2
        sheet.paste(white.convert("RGB"), (x, y))
        sheet.paste(image, (px, py), image)
        draw.rectangle((x, y, x + thumb_w, y + thumb_h), outline="#d7dce2")
        draw.text((x + 4, y + thumb_h + 3), glyph.label[:14], fill="#555555")

    path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(path)
