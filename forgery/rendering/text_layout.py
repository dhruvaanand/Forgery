from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PIL import ImageFont

from forgery.detection.geometry import Baseline, NotebookGeometry


@dataclass(frozen=True)
class TextPlacement:
    text: str
    x: float
    baseline: Baseline
    ascent: int


def load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/usr/share/fonts/TTF/DejaVuSans.ttf"),
        Path("/System/Library/Fonts/Supplemental/Arial.ttf"),
    ]
    for candidate in candidates:
        if candidate.exists():
            return ImageFont.truetype(str(candidate), size=size)
    return ImageFont.load_default()


def layout_text(
    text: str,
    geometry: NotebookGeometry,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
) -> list[TextPlacement]:
    ascent, _ = _font_metrics(font)
    words = _tokenize(text)
    placements: list[TextPlacement] = []

    line_index = 0
    x = float(geometry.left_margin)
    space_width = _text_width(font, " ")

    for word in words:
        if word == "\n":
            line_index += 1
            x = float(geometry.left_margin)
            continue

        if line_index >= len(geometry.baselines):
            break

        word_width = _text_width(font, word)
        if x > geometry.left_margin and x + word_width > geometry.right_margin:
            line_index += 1
            x = float(geometry.left_margin)
            if line_index >= len(geometry.baselines):
                break

        placements.append(
            TextPlacement(
                text=word,
                x=x,
                baseline=geometry.baselines[line_index],
                ascent=ascent,
            )
        )
        x += word_width + space_width

    return placements


def _tokenize(text: str) -> list[str]:
    tokens: list[str] = []
    paragraphs = text.replace("\r\n", "\n").split("\n")
    for index, paragraph in enumerate(paragraphs):
        tokens.extend(paragraph.split())
        if index != len(paragraphs) - 1:
            tokens.append("\n")
    return tokens


def _text_width(font: ImageFont.FreeTypeFont | ImageFont.ImageFont, text: str) -> int:
    bbox = font.getbbox(text)
    return bbox[2] - bbox[0]


def _font_metrics(font: ImageFont.FreeTypeFont | ImageFont.ImageFont) -> tuple[int, int]:
    if hasattr(font, "getmetrics"):
        return font.getmetrics()
    bbox = font.getbbox("Mg")
    return bbox[3] - bbox[1], 0

