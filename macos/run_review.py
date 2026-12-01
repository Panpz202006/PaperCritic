"""Launch the bundled review engine with user site packages disabled."""

from pathlib import Path
import sys

resources = Path(__file__).resolve().parent
sys.path.insert(0, str(resources / "packages"))

from papercritic.cli import main

main()
