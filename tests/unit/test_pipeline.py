import unittest
from tempfile import TemporaryDirectory
from pathlib import Path

from papercritic.agents.meta_review import meta_schema
from papercritic.core.models import anchor
from papercritic.ingestion.latex import parse_latex
from papercritic.providers.backend import Backend
from papercritic.verification.evidence import findings_schema
from tests.fixtures.support import SAMPLE


class UnitTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.tmp = Path(directory.name)

    def test_remote_requires_explicit_opt_in(self):
        with self.assertRaisesRegex(ValueError, "--allow-external"):
            Backend({"type": "openai-compatible", "url": "https://example.test/completions"}, self.tmp, False)
        self.assertTrue(Backend({"type": "openai-compatible", "url": "http://127.0.0.1:11434"}, self.tmp, False).loopback)

    def test_parser_distinguishes_display_theorem_and_table(self):
        units, warnings = parse_latex(SAMPLE, SAMPLE / "main.tex")
        self.assertFalse(warnings)
        self.assertTrue({"equation", "proposition", "table", "paragraph"} <= {a.kind for a in units})

    def test_false_quote_rejected(self):
        unit = anchor("main.tex", 1, 1, "Results", "paragraph", "Verbatim text.")
        finding = dict(anchor=unit.id, quote="Fabricated", priority="P1", status="confirmed issue",
                       what="What", why="Why", how="How", implications="Implications")
        with self.assertRaisesRegex(ValueError, "verbatim quote"):
            findings_schema({"findings": [finding]}, {unit.id: unit}, ["P1"], 1)

    def test_meta_cannot_promote_unverified_issue(self):
        update = dict(id="RC-1", priority="P1", status="confirmed issue", what="What", why="Why",
                      how="How", implications="Implications")
        candidate = {**update, "status": "potential issue", "category": "experiments"}
        meta = dict(assessment="A", cross_section_consistency="B", revision_strategy="C", findings=[update], milestones=[])
        with self.assertRaisesRegex(ValueError, "cannot mark"):
            meta_schema(meta, [candidate], ["P1"])
        with self.assertRaisesRegex(ValueError, "Missing milestone"):
            meta_schema(meta, [update | {"category": "experiments"}], ["P1"])
