import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[2]
SAMPLE = ROOT / "examples/latex/sample"
FIXTURE = ROOT / "tests/fixtures/model.json"
TEX_AVAILABLE = shutil.which("latexmk") and shutil.which("pdflatex")


class CliTestCase(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.tmp = Path(self.directory.name)
        self.out = self.tmp / "output"

    def invoke(self, source, *options, expected=0):
        run = subprocess.run([
            sys.executable, "-m", "papercritic.cli", str(source), "--out", str(self.out), *map(str, options)
        ], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(run.returncode, expected, run.stdout + run.stderr)
        return run

    def read(self, name):
        return json.loads((self.out / name).read_text())
