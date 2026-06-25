from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


def profile_stats(profile_dir: Path) -> dict[str, Any]:
    profile = json.loads((profile_dir / "profile.json").read_text(encoding="utf-8"))
    rejected_ids = _load_rejected_field_ids(profile_dir)

    total_by_kind_label: Counter[tuple[str, str]] = Counter()
    usable_by_kind_label: Counter[tuple[str, str]] = Counter()
    rejected_by_kind_label: Counter[tuple[str, str]] = Counter()

    for glyph in profile["glyphs"]:
        key = (str(glyph["kind"]), str(glyph["label"]))
        field_id = str(glyph["field_id"])
        total_by_kind_label[key] += 1
        if field_id in rejected_ids:
            rejected_by_kind_label[key] += 1
        else:
            usable_by_kind_label[key] += 1

    kinds: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for kind, label in sorted(total_by_kind_label):
        total = total_by_kind_label[(kind, label)]
        usable = usable_by_kind_label[(kind, label)]
        rejected = rejected_by_kind_label[(kind, label)]
        kinds[kind].append(
            {
                "label": label,
                "usable": usable,
                "rejected": rejected,
                "total": total,
                "status": "missing" if usable == 0 else "ok",
            }
        )

    missing = [
        {"kind": kind, "label": item["label"], "total": item["total"]}
        for kind, items in kinds.items()
        for item in items
        if item["usable"] == 0
    ]

    return {
        "profile": str(profile_dir),
        "total_glyphs": len(profile["glyphs"]),
        "rejected_glyphs": len(rejected_ids),
        "usable_glyphs": len(profile["glyphs"]) - len(rejected_ids),
        "missing": missing,
        "kinds": dict(kinds),
    }


def format_profile_stats(stats: dict[str, Any]) -> str:
    lines = [
        f"Profile: {stats['profile']}",
        f"Usable glyphs: {stats['usable_glyphs']} / {stats['total_glyphs']}",
        f"Rejected glyphs: {stats['rejected_glyphs']}",
        "",
    ]

    missing = stats["missing"]
    if missing:
        lines.append("Missing usable glyphs:")
        for item in missing:
            lines.append(f"  - {item['kind']} {item['label']!r} ({item['total']} total)")
        lines.append("")
    else:
        lines.append("Missing usable glyphs: none")
        lines.append("")

    for kind, items in stats["kinds"].items():
        lines.append(f"{kind}:")
        current: list[str] = []
        for item in items:
            value = f"{item['label']}={item['usable']}"
            if item["usable"] == 0:
                value += "!"
            current.append(value)
            if len(current) == 10:
                lines.append("  " + "  ".join(current))
                current = []
        if current:
            lines.append("  " + "  ".join(current))
        lines.append("")

    return "\n".join(lines).rstrip()


def _load_rejected_field_ids(profile_dir: Path) -> set[str]:
    rejects_path = profile_dir / "rejects.json"
    if not rejects_path.exists():
        return set()

    data = json.loads(rejects_path.read_text(encoding="utf-8"))
    return {str(field_id) for field_id in data.get("rejected_field_ids", [])}

