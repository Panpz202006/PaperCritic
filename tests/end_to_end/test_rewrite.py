import importlib.util
import json
import unittest

from tests.fixtures.support import CliTestCase, FIXTURE, ROOT, SAMPLE


class RewriteTests(CliTestCase):
    def test_standalone_rewrite_preserves_source_and_records_placeholders(self):
        source = SAMPLE / "sections/results.tex"
        original = source.read_bytes()
        self.invoke(SAMPLE, "--mode", "rewrite", "--section", "Results", "--config", FIXTURE, "--no-compile")
        revised = self.out / "revised_manuscript/sections/results.tex"
        self.assertIn("the adaptive method outperforms", revised.read_text())
        self.assertIn("0.84 versus 0.79", revised.read_text())
        self.assertEqual(source.read_bytes(), original)
        self.assertFalse((self.out / "annotated_manuscript").exists())
        report = self.read("revision_report.json")
        self.assertEqual(report["edits"][0]["disposition"], "applied")
        self.assertEqual(report["placeholders"][0]["kind"], "table")
        self.assertTrue(report["source_unchanged"])
        placeholders = self.out / "revised_manuscript" / report["placeholder_source"]
        self.assertIn("Method & Held-out F1", placeholders.read_text())

    def test_combined_mode_reassesses_revised_latex(self):
        config = json.loads(FIXTURE.read_text())
        config["backend"]["max_calls"] = 17
        settings = self.tmp / "review.json"
        settings.write_text(json.dumps(config))
        self.invoke(SAMPLE, "--mode", "review-rewrite", "--config", settings, "--no-compile")
        report = self.read("revision_report.json")
        self.assertTrue(report["initial_findings"])
        self.assertTrue(report["reassessed_findings"])
        self.assertTrue((self.out / "annotated_manuscript").exists())
        self.assertTrue((self.out / "revised_manuscript").exists())


    @unittest.skipUnless(importlib.util.find_spec("pypdf"), "requires pypdf")
    def test_mac_mode_keeps_rewrite_proposals_in_one_annotated_pdf(self):
        from pypdf import PdfReader

        source = ROOT / "examples/pdf/sensor-drift.pdf"
        self.invoke(source, "--mode", "rewrite", "--section-comments", "--config", FIXTURE)
        self.assertEqual([path.name for path in self.out.iterdir()], ["annotated_original.pdf"])
        result = PdfReader(self.out / "annotated_original.pdf")
        contents = "\n".join(
            str(note.get_object()["/Contents"]) for page in result.pages for note in page.get("/Annots", [])
        )
        self.assertIn("Proposed editorial revision", contents)
        self.assertIn("Unfilled table placeholder", contents)
        original = PdfReader(source)
        self.assertEqual([page.extract_text() for page in original.pages], [page.extract_text() for page in result.pages])
