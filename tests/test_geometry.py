import unittest
from tempfile import TemporaryDirectory
from pathlib import Path

from forgery.calibration.extract import extract_handwriting_profile
from forgery.calibration.review import create_profile_review
from forgery.calibration.stats import profile_stats
from forgery.calibration.template import build_handwriting_template
from forgery.detection.geometry import Baseline, fallback_geometry, manual_geometry
from forgery.detection.page import normalize_page_from_geometry
from forgery.rendering.handwriting import HandwritingProfile, render_handwriting_canvas
from forgery.rendering.notebook import create_ruled_page, render_handwriting_on_notebook
from PIL import Image


class GeometryTests(unittest.TestCase):
    def test_baseline_y_at_uses_slope_and_intercept(self):
        baseline = Baseline(index=0, x_start=0, x_end=100, slope=0.5, intercept=10)

        self.assertEqual(baseline.y_at(20), 20)

    def test_fallback_geometry_has_writing_area_and_lines(self):
        geometry = fallback_geometry(width=1000, height=1400)

        self.assertLess(geometry.left_margin, geometry.right_margin)
        self.assertLess(geometry.top_margin, geometry.bottom_margin)
        self.assertGreater(len(geometry.baselines), 5)
        self.assertGreater(geometry.writing_width, 0)

    def test_manual_geometry_builds_baselines_from_sidecar_values(self):
        geometry = manual_geometry(
            width=500,
            height=700,
            data={
                "left_margin": 70,
                "right_margin": 400,
                "first_baseline_y": 82,
                "last_baseline_y": 120,
                "line_spacing": 19,
                "slope": -0.015,
            },
        )

        self.assertEqual(geometry.source, "manual")
        self.assertEqual(len(geometry.baselines), 3)
        self.assertEqual(geometry.baselines[0].intercept, 82)
        self.assertEqual(geometry.baselines[1].intercept, 101)
        self.assertAlmostEqual(geometry.baselines[0].slope, -0.015)

    def test_page_corners_normalize_image_size(self):
        image = Image.new("RGB", (100, 120), "white")
        normalized = normalize_page_from_geometry(
            image,
            {
                "page_corners": {
                    "top_left": [10, 10],
                    "top_right": [90, 10],
                    "bottom_right": [90, 110],
                    "bottom_left": [10, 110],
                },
                "page_width": 80,
                "page_height": 100,
            },
        )

        self.assertEqual(normalized.size, (80, 100))

    def test_handwriting_template_has_two_pages_and_fields(self):
        template = build_handwriting_template()
        manifest = template.manifest()

        self.assertEqual(len(template.pages), 2)
        self.assertEqual(manifest["pages"], 2)
        self.assertGreater(len(template.fields), 300)

    def test_extract_handwriting_profile_writes_profile(self):
        template = build_handwriting_template()
        with TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            manifest_path = tmp_path / "manifest.json"
            template.save_manifest(manifest_path)
            scan_1 = tmp_path / "scan-1.png"
            scan_2 = tmp_path / "scan-2.png"
            template.pages[0].save(scan_1)
            template.pages[1].save(scan_2)

            profile = extract_handwriting_profile(
                scans=[scan_1, scan_2],
                manifest_path=manifest_path,
                output_dir=tmp_path / "profile",
                threshold=250,
                min_ink_pixels=1,
            )

            self.assertGreater(profile["glyph_count"], 0)
            self.assertTrue((tmp_path / "profile" / "profile.json").exists())
            review = create_profile_review(
                profile_dir=tmp_path / "profile",
                output_dir=tmp_path / "profile" / "review",
            )
            self.assertTrue(Path(review["rejects"]).exists())
            first_field_id = str(profile["glyphs"][0]["field_id"])
            (tmp_path / "profile" / "rejects.json").write_text(
                f'{{"rejected_field_ids": ["{first_field_id}"]}}',
                encoding="utf-8",
            )
            loaded_profile = HandwritingProfile(tmp_path / "profile")
            loaded_field_ids = {
                asset.field_id
                for assets in loaded_profile.by_kind_label.values()
                for asset in assets
            }
            self.assertNotIn(first_field_id, loaded_field_ids)
            stats = profile_stats(tmp_path / "profile")
            self.assertEqual(stats["rejected_glyphs"], 1)
            self.assertEqual(stats["usable_glyphs"], stats["total_glyphs"] - 1)

            image = render_handwriting_canvas(
                text="HELLO",
                profile_dir=tmp_path / "profile",
                width=500,
                height=220,
            )
            self.assertEqual(image.size, (500, 220))

            page = create_ruled_page(width=500, height=700, line_spacing=60)
            geometry = fallback_geometry(width=500, height=700)
            notebook, debug = render_handwriting_on_notebook(
                template=page,
                text="HELLO",
                geometry=geometry,
                profile_dir=tmp_path / "profile",
            )
            self.assertEqual(notebook.size, page.size)
            self.assertEqual(debug.size, page.size)


if __name__ == "__main__":
    unittest.main()
