from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from papercritic.core.config import load_config
from tests.fixtures.support import ROOT


class ConfigTests(unittest.TestCase):
    def test_local_profile_overrides_transport_and_inherits_defaults(self):
        config = load_config(ROOT / "configs/profiles/local.yaml")
        self.assertEqual(config["backend"]["type"], "openai-compatible")
        self.assertEqual(config["backend"]["max_calls"], 8)
        self.assertIn("scientific reasoning", config["categories"])

    def test_config_cycles_are_rejected(self):
        with TemporaryDirectory() as directory:
            first = Path(directory) / "first.yaml"
            second = Path(directory) / "second.yaml"
            first.write_text("extends: second.yaml\n")
            second.write_text("extends: first.yaml\n")
            with self.assertRaisesRegex(ValueError, "Circular configuration"):
                load_config(first)
