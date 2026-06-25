from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class GlyphVariant:
    label: str
    path: Path


@dataclass(frozen=True)
class GlyphProfile:
    profile_id: str
    glyphs: dict[str, tuple[GlyphVariant, ...]]

    def variants_for(self, label: str) -> tuple[GlyphVariant, ...]:
        return self.glyphs.get(label, ())

