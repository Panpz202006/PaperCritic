import importlib.util
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from papercritic.annotation.sections import DOCUMENT, NAMESPACE, RELATIONSHIPS
from tests.fixtures.support import ROOT, CliTestCase


class SectionCommentsTests(CliTestCase):
    def test_word_uses_native_comments_without_changing_body_text(self):
        source = self.tmp / "paper.docx"
        fixture = ROOT / "examples/docx/sensor-drift.docx"
        body = (
            f'<w:document xmlns:w="{NAMESPACE}"><w:body>'
            '<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Methods</w:t></w:r></w:p>'
            '<w:p><w:r><w:t>We propose a novel threshold that always improves performance.</w:t></w:r></w:p>'
            '<w:p><w:pPr><w:outlineLvl w:val="0"/></w:pPr><w:r><w:t>Results</w:t></w:r></w:p>'
            '<w:p><w:r><w:t>The new method outperforms the baseline in F1.</w:t></w:r></w:p>'
            '</w:body></w:document>'
        )
        with ZipFile(fixture) as original, ZipFile(source, "w") as updated:
            for member in original.infolist():
                updated.writestr(member, body if member.filename == DOCUMENT else original.read(member))
        before = source.read_bytes()
        self.invoke(source, "--section-comments")
        self.assertEqual(source.read_bytes(), before)
        output = self.out / "annotated.docx"
        w = f"{{{NAMESPACE}}}"
        with ZipFile(output) as archive:
            document = ET.fromstring(archive.read(DOCUMENT))
            self.assertEqual([item.text for item in document.iter(w + "t")],
                             [item.text for item in ET.fromstring(body).iter(w + "t")])
            paragraphs = list(document.iter(w + "p"))
            self.assertEqual([i for i, p in enumerate(paragraphs) if list(p.iter(w + "commentReference"))], [0, 2])
            comments = ET.fromstring(archive.read("word/papercritic-comments.xml"))
            texts = ["\n".join(item.text or "" for item in comment.iter(w + "t")) for comment in comments]
            self.assertEqual([text.splitlines()[0] for text in texts], ["Methods", "Results"])
            self.assertEqual([text.count("RC-") for text in texts], [2, 1])
            self.assertIn(b"papercritic-comments.xml", archive.read(RELATIONSHIPS))
        self.assertEqual([p.name for p in self.out.iterdir()], ["annotated.docx"])

        self.out = self.tmp / "repeat"
        self.invoke(output, "--section-comments")
        with ZipFile(self.out / "annotated.docx") as archive:
            comments = ET.fromstring(archive.read("word/papercritic-comments.xml"))
            self.assertEqual([item.get(w + "id") for item in comments], ["0", "1", "2", "3"])

    @unittest.skipUnless(importlib.util.find_spec("pypdf"), "requires pypdf")
    def test_pdf_sections_keep_page_contents(self):
        from pypdf import PdfReader

        source = ROOT / "examples/pdf/sensor-drift.pdf"
        before = source.read_bytes()
        self.invoke(source, "--section-comments", "--section", "2 Results")
        self.assertEqual(source.read_bytes(), before)
        output = self.out / "annotated_original.pdf"
        pages = PdfReader(output).pages
        self.assertEqual([page.get_contents().get_data() for page in pages],
                         [page.get_contents().get_data() for page in PdfReader(source).pages])
        notes = [note.get_object() for page in pages for note in page.get("/Annots", [])]
        self.assertEqual([note["/Subj"] for note in notes], ["2 Results"])
        self.assertIn("RC-", notes[0]["/Contents"])
        self.assertEqual([p.name for p in self.out.iterdir()], ["annotated_original.pdf"])
