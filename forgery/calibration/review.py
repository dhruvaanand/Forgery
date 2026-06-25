from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw


def create_profile_review(profile_dir: Path, output_dir: Path) -> dict[str, object]:
    profile = json.loads((profile_dir / "profile.json").read_text(encoding="utf-8"))
    rejects_path = profile_dir / "rejects.json"
    rejects = _load_or_create_rejects(rejects_path)
    rejected_ids = set(rejects.get("rejected_field_ids", []))

    output_dir.mkdir(parents=True, exist_ok=True)
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for glyph in profile["glyphs"]:
        grouped[str(glyph["kind"])].append(glyph)

    sheets: list[str] = []
    for kind, glyphs in sorted(grouped.items()):
        path = output_dir / f"{kind}.png"
        _write_review_sheet(
            glyphs=glyphs,
            profile_dir=profile_dir,
            rejected_ids=rejected_ids,
            title=kind,
            path=path,
        )
        sheets.append(str(path))

    index_path = output_dir / "README.md"
    index_path.write_text(
        "\n".join(
            [
                "# Handwriting Profile Review",
                "",
                "Open the PNG sheets in this folder and find bad crops.",
                "To reject a glyph, add its `field_id` to `profiles/default/rejects.json`.",
                "The renderer skips rejected glyphs automatically.",
                "",
                "Example:",
                "",
                "```json",
                '{ "rejected_field_ids": ["p1_lowercase_022"] }',
                "```",
                "",
            ]
        ),
        encoding="utf-8",
    )

    return {
        "profile": str(profile_dir),
        "output_dir": str(output_dir),
        "rejects": str(rejects_path),
        "sheets": sheets,
    }


def _load_or_create_rejects(path: Path) -> dict[str, object]:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))

    data = {
        "rejected_field_ids": [],
        "notes": "Add bad crop field_id values here. The renderer will skip them.",
    }
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return data


def _write_review_sheet(
    glyphs: list[dict[str, Any]],
    profile_dir: Path,
    rejected_ids: set[str],
    title: str,
    path: Path,
) -> None:
    thumb_w = 132
    thumb_h = 104
    label_h = 44
    gap = 12
    cols = 6
    header_h = 62
    rows = (len(glyphs) + cols - 1) // cols
    width = cols * thumb_w + (cols + 1) * gap
    height = header_h + rows * (thumb_h + label_h + gap) + gap

    sheet = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(sheet)
    draw.text((gap, 18), f"{title} ({len(glyphs)} glyphs)", fill="#111111")

    for index, glyph in enumerate(glyphs):
        row = index // cols
        col = index % cols
        x = gap + col * (thumb_w + gap)
        y = header_h + row * (thumb_h + label_h + gap)
        field_id = str(glyph["field_id"])
        is_rejected = field_id in rejected_ids

        image = Image.open(profile_dir / str(glyph["path"])).convert("RGBA")
        image.thumbnail((thumb_w - 12, thumb_h - 12), Image.Resampling.LANCZOS)
        px = x + (thumb_w - image.width) // 2
        py = y + (thumb_h - image.height) // 2
        sheet.paste(image, (px, py), image)

        outline = "#ef4444" if is_rejected else "#cbd5e1"
        draw.rectangle((x, y, x + thumb_w, y + thumb_h), outline=outline, width=2)
        if is_rejected:
            draw.line((x, y, x + thumb_w, y + thumb_h), fill="#ef4444", width=2)
            draw.line((x + thumb_w, y, x, y + thumb_h), fill="#ef4444", width=2)

        draw.text((x + 4, y + thumb_h + 4), str(glyph["label"])[:18], fill="#111111")
        draw.text((x + 4, y + thumb_h + 23), field_id, fill="#64748b")

    path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(path)

