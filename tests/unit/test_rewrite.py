from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from papercritic.core.models import anchor
from papercritic.orchestration.rewrite import apply_prose_edits, rewrite_schema


class RewriteGuardTests(unittest.TestCase):
    def test_scope_and_exact_source_are_required(self):
        source = anchor("paper.tex", 1, 1, "Results", "paragraph", "We measured F1.")
        data = {
            "edits": [{"anchor": source.id, "quote": "Incorrect quote", "replacement": "We reported F1.",
                       "reason": "Clarify.", "change_type": "editorial"}],
            "experiment_plan": [], "placeholders": [], "unresolved": [],
        }
        with self.assertRaisesRegex(ValueError, "exact original"):
            rewrite_schema(data, {source.id: source})

    def test_substantive_results_and_tex_are_preserved(self):
        text = "F1 was 0.84.\n\nPrior work \\cite{key} supports this.\n\nThe study used one dataset.\n"
        changes = [
            (1, "F1 was 0.84.", "F1 was 0.94.", "editorial"),
            (3, r"Prior work \cite{key} supports this.", "Prior work supports this.", "editorial"),
            (5, "The study used one dataset.", "The study used two datasets.", "approval"),
        ]
        units = [anchor("paper.tex", n, n, "Results", "paragraph", old) for n, old, _, _ in changes]
        plan = {"edits": [
            {"anchor": unit.id, "replacement": change[2], "change_type": change[3]}
            for unit, change in zip(units, changes)
        ]}
        with TemporaryDirectory() as folder:
            file = Path(folder) / "paper.tex"
            file.write_text(text)
            apply_prose_edits(file.parent, units, plan)
            self.assertEqual(file.read_text(), text)
        self.assertEqual([edit["disposition"] for edit in plan["edits"]], ["author review required"] * 3)
