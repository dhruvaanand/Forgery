from __future__ import annotations

import argparse
import json
from pathlib import Path

from forgery.calibration.extract import extract_handwriting_profile
from forgery.calibration.review import create_profile_review
from forgery.calibration.stats import format_profile_stats, profile_stats
from forgery.calibration.template import build_handwriting_template
from forgery.detection.geometry import load_manual_geometry
from forgery.detection.lines import detect_notebook_geometry
from forgery.detection.page import normalize_page_from_geometry
from forgery.rendering.export import save_image
from forgery.rendering.handwriting import render_handwriting_canvas
from forgery.rendering.notebook import (
    create_ruled_page,
    render_handwriting_on_notebook,
    render_text_on_notebook,
)
from forgery.utils.image_io import load_image


def _read_text(path: Path | None, inline: str | None) -> str:
    if inline:
        return inline
    if path:
        return path.read_text(encoding="utf-8")
    raise SystemExit("Provide --text or --inline-text.")


def render_command(args: argparse.Namespace) -> None:
    text = _read_text(args.text, args.inline_text)
    template, geometry_data = _load_template(args.template, args.geometry)
    geometry = _resolve_geometry(template, args.geometry, geometry_data)

    if args.profile:
        output, debug = render_handwriting_on_notebook(
            template=template,
            text=text,
            geometry=geometry,
            profile_dir=args.profile,
            seed=args.seed,
        )
    else:
        output, debug = render_text_on_notebook(
            template=template,
            text=text,
            geometry=geometry,
            font_size=args.font_size,
            ink=args.ink,
        )

    save_image(output, args.out)
    if args.debug_lines:
        save_image(debug, args.debug_lines)

    print(f"Wrote {args.out}")
    if args.debug_lines:
        print(f"Wrote {args.debug_lines}")


def detect_command(args: argparse.Namespace) -> None:
    template, geometry_data = _load_template(args.template, args.geometry)
    geometry = _resolve_geometry(template, args.geometry, geometry_data)

    if args.out_json:
        args.out_json.write_text(
            json.dumps(geometry.to_dict(), indent=2),
            encoding="utf-8",
        )
        print(f"Wrote {args.out_json}")
    else:
        print(json.dumps(geometry.to_dict(), indent=2))

    if args.debug_lines:
        debug = geometry.draw_debug(template)
        save_image(debug, args.debug_lines)
        print(f"Wrote {args.debug_lines}")


def make_template_command(args: argparse.Namespace) -> None:
    image = create_ruled_page(
        width=args.width,
        height=args.height,
        line_spacing=args.line_spacing,
    )
    save_image(image, args.out)
    print(f"Wrote {args.out}")


def make_handwriting_template_command(args: argparse.Namespace) -> None:
    template = build_handwriting_template()
    template.save_pdf(args.out)
    template.save_manifest(args.manifest)
    if args.png_dir:
        template.save_pngs(args.png_dir)

    print(f"Wrote {args.out}")
    print(f"Wrote {args.manifest}")
    if args.png_dir:
        print(f"Wrote page PNGs to {args.png_dir}")


def extract_handwriting_command(args: argparse.Namespace) -> None:
    profile = extract_handwriting_profile(
        scans=args.scan,
        manifest_path=args.manifest,
        output_dir=args.out,
        threshold=args.threshold,
        padding=args.padding,
        min_ink_pixels=args.min_ink_pixels,
        debug_dir=args.debug_dir,
    )
    print(f"Wrote {args.out / 'profile.json'}")
    print(f"Wrote {args.out / 'contact-sheet.png'}")
    print(f"Extracted {profile['glyph_count']} glyphs; skipped {profile['skipped_count']}.")


def render_handwriting_command(args: argparse.Namespace) -> None:
    text = _read_text(args.text, args.inline_text)
    image = render_handwriting_canvas(
        text=text,
        profile_dir=args.profile,
        width=args.width,
        height=args.height,
        margin=args.margin,
        line_spacing=args.line_spacing,
        seed=args.seed,
    )
    save_image(image, args.out)
    print(f"Wrote {args.out}")


def review_profile_command(args: argparse.Namespace) -> None:
    result = create_profile_review(profile_dir=args.profile, output_dir=args.out)
    print(f"Wrote review sheets to {result['output_dir']}")
    print(f"Reject bad glyphs by editing {result['rejects']}")


def profile_stats_command(args: argparse.Namespace) -> None:
    stats = profile_stats(args.profile)
    if args.out_json:
        args.out_json.write_text(json.dumps(stats, indent=2), encoding="utf-8")
        print(f"Wrote {args.out_json}")
    else:
        print(format_profile_stats(stats))


def _load_template(template_path: Path | None, geometry_path: Path | None):
    template = load_image(template_path) if template_path else create_ruled_page()
    geometry_data = _load_geometry_data(geometry_path)
    if geometry_data:
        template = normalize_page_from_geometry(template, geometry_data)
    return template, geometry_data


def _load_geometry_data(geometry_path: Path | None):
    if not geometry_path:
        return None
    return json.loads(geometry_path.read_text(encoding="utf-8"))


def _resolve_geometry(template, geometry_path: Path | None, geometry_data=None):
    if geometry_path:
        return load_manual_geometry(
            geometry_path,
            width=template.width,
            height=template.height,
            data=geometry_data,
        )
    return detect_notebook_geometry(template)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="forgery",
        description="Render text onto notebook pages.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    render = subparsers.add_parser("render", help="Render text onto a notebook image.")
    render.add_argument("--template", type=Path, help="Blank ruled notebook image.")
    render.add_argument("--text", type=Path, help="Text file to render.")
    render.add_argument("--inline-text", help="Inline text to render.")
    render.add_argument("--out", type=Path, required=True, help="Output PNG/JPEG/PDF path.")
    render.add_argument("--debug-lines", type=Path, help="Optional baseline debug image.")
    render.add_argument("--geometry", type=Path, help="Manual geometry JSON sidecar.")
    render.add_argument("--profile", type=Path, help="Handwriting profile directory.")
    render.add_argument("--font-size", type=int, default=38)
    render.add_argument("--ink", default="#283449")
    render.add_argument("--seed", type=int, default=7)
    render.set_defaults(func=render_command)

    detect = subparsers.add_parser("detect", help="Detect notebook geometry.")
    detect.add_argument("--template", type=Path, required=True)
    detect.add_argument("--out-json", type=Path)
    detect.add_argument("--debug-lines", type=Path)
    detect.add_argument("--geometry", type=Path, help="Manual geometry JSON sidecar.")
    detect.set_defaults(func=detect_command)

    make_template = subparsers.add_parser(
        "make-template",
        help="Create a synthetic ruled notebook page.",
    )
    make_template.add_argument("--out", type=Path, required=True)
    make_template.add_argument("--width", type=int, default=1654)
    make_template.add_argument("--height", type=int, default=2339)
    make_template.add_argument("--line-spacing", type=int, default=74)
    make_template.set_defaults(func=make_template_command)

    handwriting_template = subparsers.add_parser(
        "make-handwriting-template",
        help="Create a two-page handwriting calibration template.",
    )
    handwriting_template.add_argument(
        "--out",
        type=Path,
        default=Path("examples/handwriting-template.pdf"),
        help="Output PDF path.",
    )
    handwriting_template.add_argument(
        "--manifest",
        type=Path,
        default=Path("examples/handwriting-template.manifest.json"),
        help="Output crop manifest JSON path.",
    )
    handwriting_template.add_argument(
        "--png-dir",
        type=Path,
        help="Optional directory for page PNG previews.",
    )
    handwriting_template.set_defaults(func=make_handwriting_template_command)

    extract_handwriting = subparsers.add_parser(
        "extract-handwriting",
        help="Extract handwriting glyph crops from filled calibration scans.",
    )
    extract_handwriting.add_argument(
        "--scan",
        type=Path,
        action="append",
        required=True,
        help="Filled calibration scan. Pass once per page, in page order.",
    )
    extract_handwriting.add_argument(
        "--manifest",
        type=Path,
        default=Path("examples/handwriting-template.manifest.json"),
        help="Template crop manifest.",
    )
    extract_handwriting.add_argument(
        "--out",
        type=Path,
        default=Path("profiles/default"),
        help="Output handwriting profile directory.",
    )
    extract_handwriting.add_argument("--threshold", type=int, default=145)
    extract_handwriting.add_argument("--padding", type=int, default=6)
    extract_handwriting.add_argument("--min-ink-pixels", type=int, default=8)
    extract_handwriting.add_argument(
        "--debug-dir",
        type=Path,
        help="Optional directory for raw field crop debug images.",
    )
    extract_handwriting.set_defaults(func=extract_handwriting_command)

    render_handwriting = subparsers.add_parser(
        "render-handwriting",
        help="Render text onto a white canvas using an extracted handwriting profile.",
    )
    render_handwriting.add_argument("--profile", type=Path, default=Path("profiles/default"))
    render_handwriting.add_argument("--text", type=Path)
    render_handwriting.add_argument("--inline-text")
    render_handwriting.add_argument("--out", type=Path, required=True)
    render_handwriting.add_argument("--width", type=int, default=900)
    render_handwriting.add_argument("--height", type=int, default=320)
    render_handwriting.add_argument("--margin", type=int, default=80)
    render_handwriting.add_argument("--line-spacing", type=int, default=92)
    render_handwriting.add_argument("--seed", type=int, default=7)
    render_handwriting.set_defaults(func=render_handwriting_command)

    review_profile = subparsers.add_parser(
        "review-profile",
        help="Create per-kind review sheets for an extracted handwriting profile.",
    )
    review_profile.add_argument("--profile", type=Path, default=Path("profiles/default"))
    review_profile.add_argument("--out", type=Path, default=Path("profiles/default/review"))
    review_profile.set_defaults(func=review_profile_command)

    stats = subparsers.add_parser(
        "profile-stats",
        help="Show usable handwriting glyph counts after rejects.",
    )
    stats.add_argument("--profile", type=Path, default=Path("profiles/default"))
    stats.add_argument("--out-json", type=Path)
    stats.set_defaults(func=profile_stats_command)

    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    args.func(args)
