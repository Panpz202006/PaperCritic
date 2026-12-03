"""Command-line entry point for the scientific review pipeline."""

import argparse
import logging
from pathlib import Path
import subprocess
import sys
from zipfile import BadZipFile

from .ingestion.context import CONTEXT_KINDS
from .orchestration.workflow import execute


def parser():
    cli = argparse.ArgumentParser(prog="papercritic", description=__doc__)
    cli.add_argument("manuscript", type=Path, help="LaTeX directory, main .tex, DOCX, or PDF")
    cli.add_argument("--project-root", type=Path, help="Root to copy when using an explicit main .tex")
    cli.add_argument("--out", required=True, type=Path)
    cli.add_argument("--config", type=Path, help="JSON or YAML review configuration")
    cli.add_argument("--section", action="append", default=[], help="Case-insensitive exact section title, repeatable")
    cli.add_argument("--venue")
    cli.add_argument("--context", action="append", type=context_argument, default=[], metavar="KIND=PATH")
    cli.add_argument("--allow-external", action="store_true")
    cli.add_argument("--mode", choices=("review", "rewrite", "review-rewrite"), default="review")
    cli.add_argument("--section-comments", action="store_true", help="Output only a Word or PDF copy with native section comments")
    cli.add_argument("--no-compile", action="store_true")
    cli.add_argument("--verbose", action="store_true")
    return cli


def context_argument(value):
    kind, sep, path = value.partition("=")
    if not sep or not path or kind not in CONTEXT_KINDS:
        raise argparse.ArgumentTypeError("Expected KIND=PATH, where KIND is " + ", ".join(CONTEXT_KINDS))
    return kind, Path(path)


def main():
    args = parser().parse_args()
    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING, format="%(levelname)s %(message)s")
    try:
        status = execute(args)
    except (ValueError, TypeError, KeyError, OSError, RuntimeError, subprocess.SubprocessError, BadZipFile) as exc:
        logging.error("%s", exc)
        status = 1
    if status in (0, 2):
        name = "validation_report.json"
        if args.mode == "rewrite" and not args.section_comments:
            name = "revision_report.json"
        if args.section_comments:
            name = "annotated.docx" if args.manuscript.suffix.lower() == ".docx" else "annotated_original.pdf"
        print(args.out.resolve() / name)
    sys.exit(status)


if __name__ == "__main__":
    main()
