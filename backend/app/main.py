from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from forgery.calibration.extract import extract_handwriting_profile
from forgery.calibration.review import create_profile_review
from forgery.calibration.stats import profile_stats
from forgery.calibration.template import build_handwriting_template
from forgery.detection.geometry import load_manual_geometry
from forgery.detection.lines import detect_notebook_geometry
from forgery.detection.page import normalize_page_from_geometry
from forgery.rendering.export import save_image
from forgery.rendering.handwriting import render_handwriting_canvas
from forgery.rendering.notebook import create_ruled_page, render_handwriting_on_notebook
from forgery.utils.image_io import load_image


PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROFILES_DIR = PROJECT_ROOT / "profiles"
EXAMPLES_DIR = PROJECT_ROOT / "examples"
EXPORTS_DIR = PROJECT_ROOT / "exports"


app = FastAPI(title="Forgery Local API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/media", StaticFiles(directory=PROJECT_ROOT), name="media")


class RenderHandwritingRequest(BaseModel):
    profile_id: str = "default"
    text: str
    width: int = 1200
    height: int = 420
    margin: int = 80
    line_spacing: int = 92
    seed: int = 7


class RenderNotebookRequest(BaseModel):
    profile_id: str = "default"
    text: str
    template_path: str | None = None
    geometry_path: str | None = None
    seed: int = 7


class RejectsRequest(BaseModel):
    rejected_field_ids: list[str]
    notes: str | None = None


class ExtractRequest(BaseModel):
    profile_id: str = "default"
    scans: list[str]
    manifest: str = "examples/handwriting-template.manifest.json"
    threshold: int = 145
    padding: int = 6


class TemplateGeometryRequest(BaseModel):
    geometry: dict[str, Any]


class TemplatePreviewRequest(BaseModel):
    geometry: dict[str, Any]
    profile_id: str = "default"
    text: str = "Hello there, this is a notebook alignment test."
    seed: int = 7


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/templates")
def list_templates() -> list[dict[str, str]]:
    return [
        _template_payload("left", "Left ruled notebook", "examples/ruled-notebook-left.jpg", "examples/left.geometry.json"),
        _template_payload("right", "Right ruled notebook", "examples/ruled-notebook-right.jpg", "examples/right.geometry.json"),
    ]


@app.get("/api/templates/{template_id}/geometry")
def get_template_geometry(template_id: str) -> dict[str, Any]:
    template = _template_info(template_id)
    geometry_path = PROJECT_ROOT / template["geometry_path"]
    if geometry_path.exists():
        geometry = json.loads(geometry_path.read_text(encoding="utf-8"))
    else:
        geometry = _default_geometry_for_template(template["image_path"])
    return {"template": _template_payload_from_info(template), "geometry": geometry}


@app.put("/api/templates/{template_id}/geometry")
def put_template_geometry(template_id: str, request: TemplateGeometryRequest) -> dict[str, Any]:
    template = _template_info(template_id)
    geometry_path = PROJECT_ROOT / template["geometry_path"]
    geometry_path.parent.mkdir(parents=True, exist_ok=True)
    geometry_path.write_text(json.dumps(request.geometry, indent=2), encoding="utf-8")
    return {"template": _template_payload_from_info(template), "geometry": request.geometry}


@app.post("/api/templates/{template_id}/flatten")
def flatten_template(template_id: str, request: TemplateGeometryRequest) -> dict[str, str]:
    template = _template_info(template_id)
    image = load_image(PROJECT_ROOT / template["image_path"])
    flattened = normalize_page_from_geometry(image, request.geometry)
    output_path = EXPORTS_DIR / f"flattened-{template_id}-{int(time.time() * 1000)}.png"
    save_image(flattened, output_path)
    return {
        "url": _media_url(output_path),
        "path": str(output_path.relative_to(PROJECT_ROOT)),
        "width": str(flattened.width),
        "height": str(flattened.height),
    }


@app.post("/api/templates/{template_id}/preview")
def preview_template(template_id: str, request: TemplatePreviewRequest) -> dict[str, str]:
    template = _template_info(template_id)
    image = load_image(PROJECT_ROOT / template["image_path"])
    flattened = normalize_page_from_geometry(image, request.geometry)
    geometry = load_manual_geometry(
        PROJECT_ROOT / template["geometry_path"],
        width=flattened.width,
        height=flattened.height,
        data=request.geometry,
    )
    output, debug = render_handwriting_on_notebook(
        template=flattened,
        text=request.text,
        geometry=geometry,
        profile_dir=_profile_dir(request.profile_id),
        seed=request.seed,
    )
    output_path = _next_export_path(f"template-{template_id}-preview", "png")
    debug_path = output_path.with_name(output_path.stem + "-debug.png")
    save_image(output, output_path)
    save_image(debug, debug_path)
    return {
        "output_url": _media_url(output_path),
        "debug_url": _media_url(debug_path),
        "output_path": str(output_path.relative_to(PROJECT_ROOT)),
    }


@app.get("/api/profiles")
def list_profiles() -> list[dict[str, Any]]:
    PROFILES_DIR.mkdir(exist_ok=True)
    profiles: list[dict[str, Any]] = []
    for path in sorted(PROFILES_DIR.iterdir()):
        if not path.is_dir() or not (path / "profile.json").exists():
            continue
        stats = profile_stats(path)
        profiles.append(
            {
                "id": path.name,
                "name": path.name.replace("-", " ").replace("_", " ").title(),
                "usable_glyphs": stats["usable_glyphs"],
                "total_glyphs": stats["total_glyphs"],
                "rejected_glyphs": stats["rejected_glyphs"],
                "missing_count": len(stats["missing"]),
                "contact_sheet_url": _media_url(path / "contact-sheet.png"),
            }
        )
    return profiles


@app.get("/api/profiles/{profile_id}")
def get_profile(profile_id: str) -> dict[str, Any]:
    profile_dir = _profile_dir(profile_id)
    stats = profile_stats(profile_dir)
    return {
        "id": profile_id,
        "stats": stats,
        "contact_sheet_url": _media_url(profile_dir / "contact-sheet.png"),
        "rejects": _load_rejects(profile_dir),
        "review_sheets": _review_sheets(profile_dir),
    }


@app.get("/api/profiles/{profile_id}/stats")
def get_profile_stats(profile_id: str) -> dict[str, Any]:
    return profile_stats(_profile_dir(profile_id))


@app.get("/api/profiles/{profile_id}/rejects")
def get_rejects(profile_id: str) -> dict[str, Any]:
    return _load_rejects(_profile_dir(profile_id))


@app.put("/api/profiles/{profile_id}/rejects")
def put_rejects(profile_id: str, request: RejectsRequest) -> dict[str, Any]:
    profile_dir = _profile_dir(profile_id)
    payload = {
        "rejected_field_ids": sorted(set(request.rejected_field_ids)),
        "notes": request.notes or "Bad crops skipped by the renderer.",
    }
    (profile_dir / "rejects.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


@app.post("/api/profiles/{profile_id}/review")
def build_review(profile_id: str) -> dict[str, Any]:
    profile_dir = _profile_dir(profile_id)
    create_profile_review(profile_dir=profile_dir, output_dir=profile_dir / "review")
    return {"review_sheets": _review_sheets(profile_dir), "rejects": _load_rejects(profile_dir)}


@app.post("/api/calibration/template")
def generate_template() -> dict[str, str]:
    template = build_handwriting_template()
    pdf = EXAMPLES_DIR / "handwriting-template.pdf"
    manifest = EXAMPLES_DIR / "handwriting-template.manifest.json"
    template.save_pdf(pdf)
    template.save_manifest(manifest)
    template.save_pngs(EXAMPLES_DIR)
    return {
        "pdf_url": _media_url(pdf),
        "manifest_url": _media_url(manifest),
        "page_1_url": _media_url(EXAMPLES_DIR / "handwriting-template-page-1.png"),
        "page_2_url": _media_url(EXAMPLES_DIR / "handwriting-template-page-2.png"),
    }


@app.post("/api/profiles/extract")
def extract_profile(request: ExtractRequest) -> dict[str, Any]:
    output_dir = PROFILES_DIR / request.profile_id
    profile = extract_handwriting_profile(
        scans=[_resolve_project_path(path) for path in request.scans],
        manifest_path=_resolve_project_path(request.manifest),
        output_dir=output_dir,
        threshold=request.threshold,
        padding=request.padding,
    )
    create_profile_review(profile_dir=output_dir, output_dir=output_dir / "review")
    return {
        "profile_id": request.profile_id,
        "glyph_count": profile["glyph_count"],
        "skipped_count": profile["skipped_count"],
        "stats": profile_stats(output_dir),
        "contact_sheet_url": _media_url(output_dir / "contact-sheet.png"),
    }


@app.post("/api/render/handwriting")
def render_handwriting(request: RenderHandwritingRequest) -> dict[str, str]:
    output_path = _next_export_path("handwriting", "png")
    image = render_handwriting_canvas(
        text=request.text,
        profile_dir=_profile_dir(request.profile_id),
        width=request.width,
        height=request.height,
        margin=request.margin,
        line_spacing=request.line_spacing,
        seed=request.seed,
    )
    save_image(image, output_path)
    return {"output_url": _media_url(output_path), "output_path": str(output_path.relative_to(PROJECT_ROOT))}


@app.post("/api/render/notebook")
def render_notebook(request: RenderNotebookRequest) -> dict[str, str]:
    template = load_image(_resolve_project_path(request.template_path)) if request.template_path else create_ruled_page()
    geometry_data = _load_json_path(request.geometry_path)
    if geometry_data:
        template = normalize_page_from_geometry(template, geometry_data)
        geometry = load_manual_geometry(
            _resolve_project_path(request.geometry_path),
            width=template.width,
            height=template.height,
            data=geometry_data,
        )
    else:
        geometry = detect_notebook_geometry(template)

    output, debug = render_handwriting_on_notebook(
        template=template,
        text=request.text,
        geometry=geometry,
        profile_dir=_profile_dir(request.profile_id),
        seed=request.seed,
    )
    output_path = _next_export_path("notebook", "png")
    debug_path = output_path.with_name(output_path.stem + "-debug.png")
    save_image(output, output_path)
    save_image(debug, debug_path)
    return {
        "output_url": _media_url(output_path),
        "debug_url": _media_url(debug_path),
        "output_path": str(output_path.relative_to(PROJECT_ROOT)),
    }


@app.get("/api/exports")
def list_exports() -> list[dict[str, str]]:
    EXPORTS_DIR.mkdir(exist_ok=True)
    return [
        {
            "name": path.name,
            "url": _media_url(path),
            "path": str(path.relative_to(PROJECT_ROOT)),
        }
        for path in sorted(EXPORTS_DIR.glob("*.png"), reverse=True)
    ]


def _profile_dir(profile_id: str) -> Path:
    profile_dir = PROFILES_DIR / profile_id
    if not (profile_dir / "profile.json").exists():
        raise HTTPException(status_code=404, detail=f"Profile not found: {profile_id}")
    return profile_dir


def _resolve_project_path(path: str | None) -> Path:
    if not path:
        raise HTTPException(status_code=400, detail="Path is required")
    resolved = (PROJECT_ROOT / path).resolve()
    if PROJECT_ROOT not in resolved.parents and resolved != PROJECT_ROOT:
        raise HTTPException(status_code=400, detail="Path must stay inside project")
    if not resolved.exists():
        raise HTTPException(status_code=404, detail=f"File not found: {path}")
    return resolved


def _load_json_path(path: str | None) -> dict[str, Any] | None:
    if not path:
        return None
    return json.loads(_resolve_project_path(path).read_text(encoding="utf-8"))


def _load_rejects(profile_dir: Path) -> dict[str, Any]:
    rejects_path = profile_dir / "rejects.json"
    if rejects_path.exists():
        return json.loads(rejects_path.read_text(encoding="utf-8"))
    return {"rejected_field_ids": [], "notes": "Bad crops skipped by the renderer."}


def _review_sheets(profile_dir: Path) -> list[dict[str, str]]:
    review_dir = profile_dir / "review"
    if not review_dir.exists():
        return []
    return [
        {
            "kind": path.stem,
            "url": _media_url(path),
            "path": str(path.relative_to(PROJECT_ROOT)),
        }
        for path in sorted(review_dir.glob("*.png"))
    ]


def _next_export_path(prefix: str, suffix: str) -> Path:
    EXPORTS_DIR.mkdir(exist_ok=True)
    return EXPORTS_DIR / f"{prefix}-{int(time.time() * 1000)}.{suffix}"


def _media_url(path: Path) -> str:
    if not path.exists():
        return ""
    return "/media/" + str(path.relative_to(PROJECT_ROOT)).replace("\\", "/")


def _template_info(template_id: str) -> dict[str, str]:
    templates = {
        "left": {
            "id": "left",
            "name": "Left ruled notebook",
            "image_path": "examples/ruled-notebook-left.jpg",
            "geometry_path": "examples/left.geometry.json",
        },
        "right": {
            "id": "right",
            "name": "Right ruled notebook",
            "image_path": "examples/ruled-notebook-right.jpg",
            "geometry_path": "examples/right.geometry.json",
        },
    }
    if template_id not in templates:
        raise HTTPException(status_code=404, detail=f"Template not found: {template_id}")
    return templates[template_id]


def _template_payload(
    template_id: str,
    name: str,
    image_path: str,
    geometry_path: str,
) -> dict[str, str]:
    return _template_payload_from_info(
        {"id": template_id, "name": name, "image_path": image_path, "geometry_path": geometry_path}
    )


def _template_payload_from_info(template: dict[str, str]) -> dict[str, str]:
    image_path = PROJECT_ROOT / template["image_path"]
    geometry_path = PROJECT_ROOT / template["geometry_path"]
    return {
        **template,
        "image_url": _media_url(image_path),
        "geometry_exists": "true" if geometry_path.exists() else "false",
    }


def _default_geometry_for_template(image_path: str) -> dict[str, Any]:
    image = load_image(PROJECT_ROOT / image_path)
    width, height = image.size
    return {
        "page_corners": {
            "top_left": [int(width * 0.08), int(height * 0.06)],
            "top_right": [int(width * 0.92), int(height * 0.06)],
            "bottom_right": [int(width * 0.92), int(height * 0.94)],
            "bottom_left": [int(width * 0.08), int(height * 0.94)],
        },
        "page_width": width,
        "page_height": height,
        "baselines": [
            {
                "x_start": int(width * 0.18),
                "y_start": int(height * 0.2 + index * height * 0.034),
                "x_end": int(width * 0.88),
                "y_end": int(height * 0.2 + index * height * 0.034),
            }
            for index in range(20)
        ],
    }
