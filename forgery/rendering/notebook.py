from __future__ import annotations

import random
from pathlib import Path

from PIL import Image, ImageDraw

from forgery.detection.geometry import NotebookGeometry
from forgery.rendering.handwriting import (
    HandwritingProfile,
    render_handwriting_token,
    token_gap,
    token_vertical_offset,
    tokenize_for_handwriting,
)
from forgery.rendering.text_layout import load_font, layout_text


def create_ruled_page(
    width: int = 1654,
    height: int = 2339,
    line_spacing: int = 74,
) -> Image.Image:
    page = Image.new("RGB", (width, height), "#fbfaf6")
    draw = ImageDraw.Draw(page)

    # Subtle paper tint and ruling. Keep this plain until real templates arrive.
    margin_x = int(width * 0.14)
    top = int(height * 0.14)
    bottom = int(height * 0.9)

    draw.line([(margin_x, top - 55), (margin_x, bottom + 30)], fill="#e3a2a2", width=3)

    y = top
    while y <= bottom:
        draw.line([(int(width * 0.07), y), (int(width * 0.94), y)], fill="#b7cee8", width=2)
        y += line_spacing

    return page


def render_text_on_notebook(
    template: Image.Image,
    text: str,
    geometry: NotebookGeometry,
    font_size: int = 38,
    ink: str = "#283449",
) -> tuple[Image.Image, Image.Image]:
    output = template.convert("RGBA")
    draw = ImageDraw.Draw(output)
    font = load_font(font_size)

    placements = layout_text(text=text, geometry=geometry, font=font)
    for placement in placements:
        baseline = placement.baseline
        y = baseline.y_at(placement.x) - placement.ascent
        draw.text((placement.x, y), placement.text, font=font, fill=ink)

    debug = geometry.draw_debug(output.convert("RGB"))
    return output.convert("RGB"), debug


def render_handwriting_on_notebook(
    template: Image.Image,
    text: str,
    geometry: NotebookGeometry,
    profile_dir: Path,
    seed: int = 7,
) -> tuple[Image.Image, Image.Image]:
    output = template.convert("RGBA")
    profile = HandwritingProfile(profile_dir)
    rng = random.Random(seed)

    line_index = 0
    x = float(geometry.left_margin)
    max_x = float(geometry.right_margin)

    tokens = tokenize_for_handwriting(text)
    for index, token in enumerate(tokens):
        next_token = tokens[index + 1] if index + 1 < len(tokens) else None
        if token == "\n":
            line_index += 1
            x = float(geometry.left_margin)
            if line_index >= len(geometry.baselines):
                break
            continue

        if line_index >= len(geometry.baselines):
            break

        if token == " ":
            x += 22
            continue

        token_image = render_handwriting_token(token, profile, rng)
        if token_image is None:
            x += 14
            continue

        if x > geometry.left_margin and x + token_image.width > max_x:
            line_index += 1
            x = float(geometry.left_margin)
            if line_index >= len(geometry.baselines):
                break

        baseline = geometry.baselines[line_index]
        baseline_y = baseline.y_at(x)
        y = int(
            baseline_y
            - token_image.height
            + token_vertical_offset(token)
            + rng.randint(-4, 4)
        )
        output.alpha_composite(token_image, (int(x), y))
        x += token_image.width + token_gap(token, rng, next_token=next_token)

    debug = geometry.draw_debug(output.convert("RGB"))
    return output.convert("RGB"), debug
