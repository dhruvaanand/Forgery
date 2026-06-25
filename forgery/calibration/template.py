from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


A4_WIDTH = 2480
A4_HEIGHT = 3508
BACKGROUND = "#ffffff"
INK = "#151515"
MUTED = "#777777"
LIGHT = "#d7dce2"
VERY_LIGHT = "#edf0f3"
ACCENT = "#2563eb"


@dataclass(frozen=True)
class CalibrationField:
    field_id: str
    page: int
    kind: str
    label: str
    bbox: tuple[int, int, int, int]

    def to_dict(self) -> dict[str, object]:
        x0, y0, x1, y1 = self.bbox
        return {
            "field_id": self.field_id,
            "page": self.page,
            "kind": self.kind,
            "label": self.label,
            "bbox": {"x0": x0, "y0": y0, "x1": x1, "y1": y1},
        }


@dataclass(frozen=True)
class CalibrationTemplate:
    pages: tuple[Image.Image, ...]
    fields: tuple[CalibrationField, ...]
    dpi: int = 300

    def manifest(self) -> dict[str, object]:
        return {
            "template": "forgery-handwriting-v1",
            "page_size": "A4",
            "dpi": self.dpi,
            "width": A4_WIDTH,
            "height": A4_HEIGHT,
            "pages": len(self.pages),
            "fields": [field.to_dict() for field in self.fields],
        }

    def save_pdf(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        first, *rest = [page.convert("RGB") for page in self.pages]
        first.save(
            path,
            "PDF",
            resolution=float(self.dpi),
            save_all=True,
            append_images=rest,
        )

    def save_pngs(self, directory: Path, prefix: str = "handwriting-template") -> None:
        directory.mkdir(parents=True, exist_ok=True)
        for index, page in enumerate(self.pages, start=1):
            page.save(directory / f"{prefix}-page-{index}.png")

    def save_manifest(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.manifest(), indent=2), encoding="utf-8")


def build_handwriting_template() -> CalibrationTemplate:
    fonts = _fonts()
    fields: list[CalibrationField] = []
    pages = (
        _build_page_one(fonts, fields),
        _build_page_two(fonts, fields),
    )
    return CalibrationTemplate(pages=pages, fields=tuple(fields))


def _build_page_one(fonts: dict[str, ImageFont.ImageFont], fields: list[CalibrationField]) -> Image.Image:
    page_number = 1
    page = _new_page()
    draw = ImageDraw.Draw(page)
    _draw_header(draw, fonts, page_number, "Characters and Symbols")

    x = 150
    y = 330
    content_width = A4_WIDTH - 300
    cell_gap_x = 18
    cell_gap_y = 8
    cell_h = 88
    cols = 8
    cell_w = int((content_width - cell_gap_x * (cols - 1)) / cols)

    uppercase = list("ABCDEFGHIJKLMNOPQRSTUVWXYZ") * 3
    lowercase = list("abcdefghijklmnopqrstuvwxyz") * 3
    digits = list("0123456789") * 3
    punctuation = [".", ",", "!", "?", ";", ":", "'", '"', "(", ")", "-", "/", "&", "+", "=", "#"] * 2

    y = _draw_prompt_grid(
        draw,
        fonts,
        fields,
        page_number,
        section="Uppercase letters - write each prompt once per box",
        kind="uppercase",
        labels=uppercase,
        start_x=x,
        start_y=y,
        cols=cols,
        cell_w=cell_w,
        cell_h=cell_h,
        gap_x=cell_gap_x,
        gap_y=cell_gap_y,
    )
    y += 36
    y = _draw_prompt_grid(
        draw,
        fonts,
        fields,
        page_number,
        section="Lowercase letters - write naturally, not traced",
        kind="lowercase",
        labels=lowercase,
        start_x=x,
        start_y=y,
        cols=cols,
        cell_w=cell_w,
        cell_h=cell_h,
        gap_x=cell_gap_x,
        gap_y=cell_gap_y,
    )
    y += 36
    y = _draw_prompt_grid(
        draw,
        fonts,
        fields,
        page_number,
        section="Numbers",
        kind="digit",
        labels=digits,
        start_x=x,
        start_y=y,
        cols=cols,
        cell_w=cell_w,
        cell_h=cell_h,
        gap_x=cell_gap_x,
        gap_y=cell_gap_y,
    )
    y += 36
    _draw_prompt_grid(
        draw,
        fonts,
        fields,
        page_number,
        section="Punctuation and marks",
        kind="punctuation",
        labels=punctuation,
        start_x=x,
        start_y=y,
        cols=cols,
        cell_w=cell_w,
        cell_h=cell_h,
        gap_x=cell_gap_x,
        gap_y=cell_gap_y,
    )

    _draw_registration_marks(draw)
    _draw_footer(draw, fonts, page_number)
    return page


def _build_page_two(fonts: dict[str, ImageFont.ImageFont], fields: list[CalibrationField]) -> Image.Image:
    page_number = 2
    page = _new_page()
    draw = ImageDraw.Draw(page)
    _draw_header(draw, fonts, page_number, "Transitions, Words, and Flow")

    x = 150
    y = 330
    content_width = A4_WIDTH - 300

    bigrams = [
        "th",
        "he",
        "in",
        "er",
        "an",
        "re",
        "on",
        "at",
        "en",
        "nd",
        "ou",
        "ea",
        "ng",
        "as",
        "or",
        "ti",
        "is",
        "et",
        "it",
        "ar",
        "te",
        "se",
        "hi",
        "of",
        "to",
        "st",
        "ch",
        "sh",
        "wh",
        "qu",
        "ll",
        "ss",
        "oo",
        "ee",
        "ai",
        "ay",
        "ed",
        "le",
        "ve",
        "al",
        "li",
        "lo",
        "el",
        "ro",
        "me",
        "nt",
        "ing",
        "ion",
    ]
    cols = 8
    gap_x = 18
    gap_y = 10
    cell_w = int((content_width - gap_x * (cols - 1)) / cols)
    y = _draw_prompt_grid(
        draw,
        fonts,
        fields,
        page_number,
        section="Letter pairs and endings - write them as connected as you naturally would",
        kind="ligature",
        labels=bigrams,
        start_x=x,
        start_y=y,
        cols=cols,
        cell_w=cell_w,
        cell_h=88,
        gap_x=gap_x,
        gap_y=gap_y,
    )

    y += 36
    words = [
        "HELLO",
        "hello",
        "the",
        "and",
        "this",
        "that",
        "with",
        "from",
        "there",
        "which",
        "because",
        "however",
        "motion",
        "force",
        "energy",
        "writing",
        "quickly",
        "usually",
        "sample",
        "natural",
        "notes",
        "class",
        "paper",
        "today",
        "object",
        "change",
        "first",
        "second",
        "system",
        "between",
        "important",
        "therefore",
    ]
    cols = 4
    gap_x = 22
    gap_y = 12
    cell_w = int((content_width - gap_x * (cols - 1)) / cols)
    y = _draw_prompt_grid(
        draw,
        fonts,
        fields,
        page_number,
        section="Common words - keep your normal spacing and slant",
        kind="word",
        labels=words,
        start_x=x,
        start_y=y,
        cols=cols,
        cell_w=cell_w,
        cell_h=96,
        gap_x=gap_x,
        gap_y=gap_y,
    )

    y += 36
    phrases = [
        "hello there",
        "quick notes",
        "in class",
        "because of this",
        "motion changes",
        "write naturally",
        "from left to right",
        "this is a sample",
    ]
    cols = 2
    gap_x = 26
    gap_y = 14
    cell_w = int((content_width - gap_x * (cols - 1)) / cols)
    y = _draw_prompt_grid(
        draw,
        fonts,
        fields,
        page_number,
        section="Short phrases - write them as one continuous phrase",
        kind="phrase",
        labels=phrases,
        start_x=x,
        start_y=y,
        cols=cols,
        cell_w=cell_w,
        cell_h=104,
        gap_x=gap_x,
        gap_y=gap_y,
    )

    y += 36
    sentences = [
        "The quick brown fox jumps over the lazy dog.",
        "Hello, this is a sample of my natural handwriting.",
        "I usually write quickly when taking notes in class.",
    ]
    _draw_sentence_fields(
        draw,
        fonts,
        fields,
        page_number,
        labels=sentences,
        start_x=x,
        start_y=y,
        width=content_width,
    )

    _draw_registration_marks(draw)
    _draw_footer(draw, fonts, page_number)
    return page


def _draw_prompt_grid(
    draw: ImageDraw.ImageDraw,
    fonts: dict[str, ImageFont.ImageFont],
    fields: list[CalibrationField],
    page: int,
    section: str,
    kind: str,
    labels: list[str],
    start_x: int,
    start_y: int,
    cols: int,
    cell_w: int,
    cell_h: int,
    gap_x: int,
    gap_y: int,
) -> int:
    draw.text((start_x, start_y), section, fill=INK, font=fonts["section"])
    y = start_y + 48

    for index, label in enumerate(labels):
        row = index // cols
        col = index % cols
        x0 = start_x + col * (cell_w + gap_x)
        y0 = y + row * (cell_h + gap_y)
        x1 = x0 + cell_w
        y1 = y0 + cell_h
        _draw_field_box(draw, fonts, label, (x0, y0, x1, y1), kind)
        fields.append(
            CalibrationField(
                field_id=f"p{page}_{kind}_{index + 1:03d}",
                page=page,
                kind=kind,
                label=label,
                bbox=(x0, y0, x1, y1),
            )
        )

    rows = (len(labels) + cols - 1) // cols
    return y + rows * cell_h + max(0, rows - 1) * gap_y


def _draw_sentence_fields(
    draw: ImageDraw.ImageDraw,
    fonts: dict[str, ImageFont.ImageFont],
    fields: list[CalibrationField],
    page: int,
    labels: list[str],
    start_x: int,
    start_y: int,
    width: int,
) -> int:
    draw.text(
        (start_x, start_y),
        "Natural sentences - write once across the box",
        fill=INK,
        font=fonts["section"],
    )
    y = start_y + 52
    box_h = 132
    gap = 18
    for index, label in enumerate(labels):
        label_y = y
        draw.text((start_x, label_y), label, fill=MUTED, font=fonts["small"])
        y0 = label_y + 38
        bbox = (start_x, y0, start_x + width, y0 + box_h)
        _draw_large_box(draw, bbox)
        fields.append(
            CalibrationField(
                field_id=f"p{page}_sentence_{index + 1:03d}",
                page=page,
                kind="sentence",
                label=label,
                bbox=bbox,
            )
        )
        y = y0 + box_h + gap
    return y


def _draw_field_box(
    draw: ImageDraw.ImageDraw,
    fonts: dict[str, ImageFont.ImageFont],
    label: str,
    bbox: tuple[int, int, int, int],
    kind: str,
) -> None:
    x0, y0, x1, y1 = bbox
    draw.rectangle(bbox, outline=LIGHT, width=3)
    baseline_y = int(y0 + (y1 - y0) * 0.72)
    draw.line((x0 + 14, baseline_y, x1 - 14, baseline_y), fill=VERY_LIGHT, width=2)

    prompt_font = fonts["prompt"]
    if kind in {"word", "phrase"}:
        prompt_font = fonts["small"]
    draw.text((x0 + 14, y0 + 10), label, fill="#a5adb8", font=prompt_font)


def _draw_large_box(draw: ImageDraw.ImageDraw, bbox: tuple[int, int, int, int]) -> None:
    x0, y0, x1, y1 = bbox
    draw.rectangle(bbox, outline=LIGHT, width=3)
    line_count = 2
    for index in range(line_count):
        y = y0 + 52 + index * 50
        draw.line((x0 + 18, y, x1 - 18, y), fill=VERY_LIGHT, width=2)


def _draw_header(
    draw: ImageDraw.ImageDraw,
    fonts: dict[str, ImageFont.ImageFont],
    page: int,
    subtitle: str,
) -> None:
    draw.text((150, 105), "Handwriting Calibration", fill=INK, font=fonts["title"])
    draw.text((150, 170), f"Page {page} of 2 - {subtitle}", fill=MUTED, font=fonts["body"])
    draw.text(
        (150, 225),
        "Print at 100%. Use a dark pen. Write inside the boxes without tracing the gray prompts.",
        fill=MUTED,
        font=fonts["small"],
    )
    draw.line((150, 285, A4_WIDTH - 150, 285), fill=LIGHT, width=3)


def _draw_footer(
    draw: ImageDraw.ImageDraw,
    fonts: dict[str, ImageFont.ImageFont],
    page: int,
) -> None:
    text = f"handwriting-calibration-v1 / page {page}"
    draw.text((150, A4_HEIGHT - 105), text, fill=MUTED, font=fonts["small"])


def _draw_registration_marks(draw: ImageDraw.ImageDraw) -> None:
    size = 48
    length = 92
    margin = 62
    points = [
        (margin, margin, 1, 1),
        (A4_WIDTH - margin, margin, -1, 1),
        (margin, A4_HEIGHT - margin, 1, -1),
        (A4_WIDTH - margin, A4_HEIGHT - margin, -1, -1),
    ]
    for x, y, sx, sy in points:
        draw.rectangle((x - size // 2, y - size // 2, x + size // 2, y + size // 2), outline=INK, width=5)
        draw.line((x, y, x + sx * length, y), fill=INK, width=5)
        draw.line((x, y, x, y + sy * length), fill=INK, width=5)


def _new_page() -> Image.Image:
    return Image.new("RGB", (A4_WIDTH, A4_HEIGHT), BACKGROUND)


def _fonts() -> dict[str, ImageFont.ImageFont]:
    return {
        "title": _font(48),
        "section": _font(30),
        "body": _font(28),
        "small": _font(22),
        "prompt": _font(26),
    }


def _font(size: int) -> ImageFont.ImageFont:
    candidates = [
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/usr/share/fonts/TTF/DejaVuSans.ttf"),
        Path("/System/Library/Fonts/Supplemental/Arial.ttf"),
    ]
    for candidate in candidates:
        if candidate.exists():
            return ImageFont.truetype(str(candidate), size=size)
    return ImageFont.load_default()
