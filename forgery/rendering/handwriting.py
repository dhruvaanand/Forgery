from __future__ import annotations

import json
import random
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

TIGHT_PUNCTUATION = {"'", '"', ","}


@dataclass(frozen=True)
class GlyphAsset:
    field_id: str
    label: str
    kind: str
    path: Path


class HandwritingProfile:
    def __init__(self, profile_dir: Path):
        self.profile_dir = profile_dir
        data = json.loads((profile_dir / "profile.json").read_text(encoding="utf-8"))
        rejected_ids = _load_rejected_field_ids(profile_dir)
        self.by_kind_label: dict[tuple[str, str], list[GlyphAsset]] = defaultdict(list)

        for glyph in data["glyphs"]:
            field_id = str(glyph["field_id"])
            if field_id in rejected_ids:
                continue
            asset = GlyphAsset(
                field_id=field_id,
                label=str(glyph["label"]),
                kind=str(glyph["kind"]),
                path=profile_dir / str(glyph["path"]),
            )
            self.by_kind_label[(asset.kind, asset.label)].append(asset)

    def choose(self, kind: str, label: str, rng: random.Random) -> GlyphAsset | None:
        assets = self.by_kind_label.get((kind, label))
        if not assets:
            return None
        return rng.choice(assets)

    def choose_text_unit(self, text: str, rng: random.Random) -> GlyphAsset | None:
        return (
            self.choose("word", text, rng)
            or self.choose("phrase", text, rng)
            or self.choose(_character_kind(text), text, rng)
        )


def render_handwriting_canvas(
    text: str,
    profile_dir: Path,
    width: int = 900,
    height: int = 320,
    margin: int = 80,
    line_spacing: int = 92,
    seed: int = 7,
) -> Image.Image:
    profile = HandwritingProfile(profile_dir)
    rng = random.Random(seed)

    canvas = Image.new("RGB", (width, height), "white").convert("RGBA")
    x = margin
    baseline_y = margin + 80
    max_x = width - margin

    tokens = _tokenize_for_handwriting(text)
    for index, token in enumerate(tokens):
        next_token = tokens[index + 1] if index + 1 < len(tokens) else None
        if token == "\n":
            x = margin
            baseline_y += line_spacing
            continue
        if token == " ":
            x += 22
            continue

        unit_image = _render_token(token, profile, rng)
        if unit_image is None:
            x += 14
            continue

        if x + unit_image.width > max_x:
            x = margin
            baseline_y += line_spacing
            if baseline_y > height - margin:
                break

        y = int(
            baseline_y
            - unit_image.height
            + token_vertical_offset(token)
            + rng.randint(-4, 4)
        )
        canvas.alpha_composite(unit_image, (int(x), y))
        x += unit_image.width + _token_gap(token, rng, next_token=next_token)

    return canvas.convert("RGB")


def render_handwriting_token(
    token: str,
    profile: HandwritingProfile,
    rng: random.Random,
) -> Image.Image | None:
    return _render_token(token, profile, rng)


def tokenize_for_handwriting(text: str) -> list[str]:
    return _tokenize_for_handwriting(text)


def token_gap(token: str, rng: random.Random, next_token: str | None = None) -> int:
    return _token_gap(token, rng, next_token=next_token)


def token_vertical_offset(token: str) -> int:
    if token in {"'", '"'}:
        return -34
    if token == ",":
        return 16
    return 0


def _render_token(
    token: str,
    profile: HandwritingProfile,
    rng: random.Random,
) -> Image.Image | None:
    word_asset = (
        profile.choose("word", token, rng)
        or profile.choose("word", token.lower(), rng)
        or profile.choose("word", token.upper(), rng)
    )
    if word_asset:
        return _load_variant(word_asset.path, rng, scale=1.6)

    images: list[Image.Image] = []
    for char in token:
        asset = profile.choose_text_unit(char, rng)
        if not asset:
            continue
        image = _load_variant(asset.path, rng, scale=1.45)
        if char in TIGHT_PUNCTUATION:
            image = _trim_horizontal_padding(image, padding=2)
        images.append(image)

    if not images:
        return None

    overlap = 14
    width = sum(image.width for image in images) - max(0, len(images) - 1) * overlap
    height = max(image.height for image in images)
    composed = Image.new("RGBA", (width, height + 12), (0, 0, 0, 0))
    x = 0
    baseline = height
    for image in images:
        y = baseline - image.height + rng.randint(-3, 3)
        composed.alpha_composite(image, (x, y))
        x += image.width - overlap + rng.randint(-3, 1)
    return composed


def _load_variant(path: Path, rng: random.Random, scale: float) -> Image.Image:
    image = Image.open(path).convert("RGBA")
    factor = scale * rng.uniform(0.94, 1.06)
    image = image.resize(
        (max(1, int(image.width * factor)), max(1, int(image.height * factor))),
        Image.Resampling.LANCZOS,
    )
    angle = rng.uniform(-2.0, 2.0)
    return image.rotate(angle, expand=True, resample=Image.Resampling.BICUBIC)


def _tokenize_for_handwriting(text: str) -> list[str]:
    tokens: list[str] = []
    current = ""
    for char in text:
        if char == "\n":
            if current:
                tokens.append(current)
                current = ""
            tokens.append("\n")
        elif char.isspace():
            if current:
                tokens.append(current)
                current = ""
            tokens.append(" ")
        elif char.isalnum():
            current += char
        else:
            if current:
                tokens.append(current)
                current = ""
            tokens.append(char)
    if current:
        tokens.append(current)
    return tokens


def _token_gap(token: str, rng: random.Random, next_token: str | None = None) -> int:
    if next_token in TIGHT_PUNCTUATION:
        return rng.randint(0, 1)
    if token in {"'", '"'}:
        return rng.randint(0, 1)
    if token == ",":
        return rng.randint(2, 4)
    if len(token) == 1 and not token.isalnum():
        return rng.randint(2, 5)
    return rng.randint(5, 10)


def _trim_horizontal_padding(image: Image.Image, padding: int) -> Image.Image:
    alpha = image.getchannel("A")
    bbox = alpha.getbbox()
    if bbox is None:
        return image
    left, top, right, bottom = bbox
    left = max(0, left - padding)
    right = min(image.width, right + padding)
    return image.crop((left, 0, right, image.height))


def _character_kind(char: str) -> str:
    if char.isupper():
        return "uppercase"
    if char.islower():
        return "lowercase"
    if char.isdigit():
        return "digit"
    return "punctuation"


def _load_rejected_field_ids(profile_dir: Path) -> set[str]:
    rejects_path = profile_dir / "rejects.json"
    if not rejects_path.exists():
        return set()

    data = json.loads(rejects_path.read_text(encoding="utf-8"))
    return {str(field_id) for field_id in data.get("rejected_field_ids", [])}
