import json

from tests.fixtures.support import FIXTURE, SAMPLE, CliTestCase


class IntegrationTests(CliTestCase):
    def test_scope_preserves_global_profile_and_caches(self):
        self.invoke(SAMPLE, "--no-compile", "--section", "Results", "--config", FIXTURE)
        profile = self.read("paper_profile.json")
        review = self.read("review.json")
        self.assertEqual(len(profile["claims"]), 1)
        self.assertEqual(len(profile["claims"][0]["evidence"]), 1)
        self.assertIn("Front matter", {a["section"] for a in profile["anchors"]})
        self.assertEqual(len(review["findings"]), 1)
        finding, = review["findings"]
        self.assertEqual(finding["location"]["section"], "Results")
        self.assertEqual(finding["status"], "confirmed issue")
        self.assertEqual(review["milestones"][0]["finding_id"], finding["id"])
        checks = self.read("validation_report.json")
        self.assertEqual(checks["model_calls"], 8)
        self.invoke(SAMPLE, "--no-compile", "--section", "Results", "--config", FIXTURE)
        checks = self.read("validation_report.json")
        self.assertEqual((checks["model_calls"], checks["cache_hits"]), (0, 8))

    def test_budget_resume_reuses_completed_stages(self):
        config = json.loads(FIXTURE.read_text())
        cfg = self.tmp / "config.json"
        config["backend"]["max_calls"] = 2
        cfg.write_text(json.dumps(config))
        result = self.invoke(SAMPLE, "--no-compile", "--config", cfg, expected=1)
        self.assertIn("budget exhausted", result.stderr)
        config["backend"]["max_calls"] = 6
        cfg.write_text(json.dumps(config))
        self.invoke(SAMPLE, "--no-compile", "--config", cfg)
        checks = self.read("validation_report.json")
        self.assertEqual((checks["model_calls"], checks["cache_hits"]), (6, 2))

    def test_unavailable_evidence_is_visible(self):
        self.invoke(SAMPLE, "--no-compile", "--context", f"results={self.tmp / 'absent.csv'}")
        self.assertIn("Unavailable results: absent.csv", self.read("review.json")["warnings"])

    def test_unknown_section_fails(self):
        result = self.invoke(SAMPLE, "--no-compile", "--section", "Absent", expected=1)
        self.assertIn("Available sections", result.stderr)
