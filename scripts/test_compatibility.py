"""Regression tests for guide selection and independent compatibility results."""
import runpy
import unittest
from pathlib import Path

site = runpy.run_path(str(Path(__file__).with_name("gen-site.py")))


class CompatibilityTests(unittest.TestCase):
    def test_guide_requires_model_and_firmware_variant(self):
        pages = {
            "docs/models/TV1/V0000.09.Q01/README.md": "docs/models/TV1/V0000.09.Q01/index.html",
            "docs/models/TV1/V0010.09.Q01/README.md": "docs/models/TV1/V0010.09.Q01/index.html",
        }
        match = site["matching_guides"]
        self.assertEqual(match({"model": "TV10", "id": "09.Q01"}, pages), [])
        self.assertEqual(match({"model": "TV1", "id": "V0002.09.Q01"}, pages), [])
        self.assertEqual(match({"model": "TV1", "id": "09.Q01 (EU)"}, pages),
                         [("TV1", "models/TV1/V0000.09.Q01/index.html")])
        self.assertEqual(match({"model": "TV2", "guide_aliases": ["TV1"], "id": "V0010.09.Q01"}, pages),
                         [("TV1", "models/TV1/V0010.09.Q01/index.html")])

    def test_full_firmware_search_without_a_guide(self):
        def search_text(firmware):
            build = {"model": "55A60LEVS", "id": firmware, "capabilities": {}}
            html = site["render_explorer"]([build], {})
            return html.split('data-search="')[1].split('"')[0]

        full = "V0000.09.60V.Q0612"
        self.assertIn(full, search_text("09.60V.Q0612 (2026-07 EU_A)"))
        self.assertNotIn(full, search_text("V0010.09.60V.Q0612"))

    def test_legacy_and_trial_do_not_imply_external_support(self):
        build = {
            "model": "TV1; TV2",
            "id": "09.Q01",
            "capabilities": {"directfb": "trial", "native_home": "working", "root": "achieved"},
            "capability_detail": {"directfb": "Trial only <example>"},
        }
        html = site["render_explorer"]([build], {})
        self.assertIn('data-cap="launcher" data-status="untested"', html)
        self.assertIn('data-cap="directfb" data-status="trial"', html)
        self.assertIn('data-cap="native_home" data-status="working"', html)
        self.assertIn('data-cap="root" data-status="achieved"', html)
        self.assertIn("Trial only &lt;example&gt;", html)
        self.assertIn("Grouped report", html)
        self.assertIn("No exact guide", html)

    def test_demo_renders_interactive_stage_and_fallback(self):
        html = site["render_demo"]()
        self.assertIn('id="demo-stage"', html)
        self.assertIn('class="demo-fallback"', html)
        self.assertIn('data-demo-theme="fjord"', html)
        self.assertIn('data-demo-theme="minimal"', html)
        self.assertIn('data-demo-theme="arcglass"', html)


if __name__ == "__main__":
    unittest.main()
