import hashlib
import importlib.util
import shutil
import unittest
from zipfile import ZipFile

from tests.fixtures.support import FIXTURE, ROOT, SAMPLE, TEX_AVAILABLE, CliTestCase


class EndToEndTests(CliTestCase):
    @unittest.skipUnless(TEX_AVAILABLE, "requires latexmk and pdflatex")
    def test_compiled_manuscript_and_zip(self):
        before = {file: hashlib.sha256(file.read_bytes()).digest() for file in SAMPLE.rglob("*") if file.is_file()}
        self.invoke(SAMPLE, "--config", FIXTURE)
        validation = self.read("validation_report.json")
        self.assertTrue(validation["source_unchanged"])
        self.assertTrue(all(validation["source_roundtrip"].values()))
        self.assertTrue(all(v["status"] == "passed" for v in validation["compilation"].values()))
        self.assertEqual(validation["numbering_and_citations"]["clean"]["status"], "matched")
        self.assertGreater(validation["numbering_and_citations"]["clean"]["baseline_label_count"], 0)
        findings = self.read("review.json")["findings"]
        self.assertEqual({f["id"] for f in findings}, set(validation["placements"]))
        for finding in findings:
            placement = validation["placements"][finding["id"]]
            path = self.out / "annotated_manuscript" / placement["file"]
            self.assertIn(finding["id"], path.read_text().splitlines()[placement["annotated_line"] - 1])
        for name in ("annotated.pdf", "clean.pdf"):
            self.assertTrue((self.out / name).read_bytes().startswith(b"%PDF"))
        with ZipFile(self.out / "overleaf_project.zip") as archive:
            self.assertIsNone(archive.testzip())
            self.assertIn("references.bib", archive.namelist())
            self.assertIn("sections/method.tex", archive.namelist())
        self.assertEqual(before, {file: hashlib.sha256(file.read_bytes()).digest() for file in before})

    @unittest.skipUnless(TEX_AVAILABLE, "requires latexmk and pdflatex")
    def test_compilation_failure_keeps_review_and_logs(self):
        source = self.tmp / "broken"
        shutil.copytree(SAMPLE, source)
        with (source / "sections/results.tex").open("a") as handle:
            handle.write("\n\\undefinedPaperCriticTest\n")
        self.invoke(source, expected=2)
        self.assertTrue((self.out / "baseline.log").is_file())
        self.assertTrue((self.out / "review.json").is_file())
        self.assertFalse((self.out / "clean.pdf").exists())
        self.assertEqual(self.read("validation_report.json")["compilation"]["baseline"]["status"], "failed")

    def test_docx_insertion_preserves_original(self):
        source = self.tmp / "sample.docx"
        namespace = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
        with ZipFile(source, "w") as archive:
            archive.writestr("word/document.xml", f"""
<w:document xmlns:w="{namespace}"><w:body>
<w:p><w:r><w:t>Method A outperforms method B in F1.</w:t></w:r></w:p>
<w:p><w:r><w:t>The next paragraph.</w:t></w:r></w:p>
</w:body></w:document>
""")
        original = source.read_bytes()
        self.invoke(source, "--no-compile")
        validation = self.read("validation_report.json")
        self.assertTrue(validation["native_annotations"]["verified_ids"])
        self.assertEqual(original, source.read_bytes())
        finding, = self.read("review.json")["findings"]
        self.assertEqual(finding["location"]["original"], "paragraph 1")
        with ZipFile(self.out / "annotated.docx") as archive:
            xml = archive.read("word/document.xml").decode()
            self.assertLess(xml.index(finding["id"]), xml.index("The next paragraph."))
            self.assertIn('w:val="74378B"', xml)

    @unittest.skipUnless(TEX_AVAILABLE and importlib.util.find_spec("pypdf"), "requires TeX and pypdf")
    def test_pdf_input_with_native_note(self):
        self.invoke(SAMPLE, "--config", FIXTURE)
        source = self.tmp / "sample.pdf"
        shutil.copyfile(self.out / "clean.pdf", source)
        initial = source.read_bytes()
        self.out = self.tmp / "pdf-review"
        self.invoke(source, "--no-compile")
        validation = self.read("validation_report.json")
        self.assertGreater(validation["native_annotations"]["comments"], 0)
        self.assertTrue(validation["native_annotations"]["verified_ids"])
        self.assertEqual(source.read_bytes(), initial)
        self.assertTrue((self.out / "annotated_original.pdf").is_file())
