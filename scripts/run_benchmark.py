#!/usr/bin/env python3
"""Run the synthetic benchmark from the repository root via python -m."""

import argparse
import json
from pathlib import Path
import subprocess
import sys

from benchmarks.metrics.findings import score


ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", type=Path, default=ROOT / "benchmarks/datasets/sensor-drift.json")
    parser.add_argument("--config", type=Path, help="Override the deterministic model fixture")
    parser.add_argument("--out", type=Path, default=ROOT / "benchmarks/results/sensor-drift")
    parser.add_argument("--allow-external", action="store_true")
    args = parser.parse_args()
    case = json.loads(args.case.read_text(encoding="utf-8"))
    config = args.config.resolve() if args.config else ROOT / case["fixture_config"]
    output = args.out.resolve()
    command = [
        sys.executable, "-m", "papercritic.cli", str(ROOT / case["input"]),
        "--config", str(config), "--out", str(output), "--no-compile",
    ]
    if args.allow_external:
        command.append("--allow-external")
    subprocess.run(command, cwd=ROOT, check=True)
    review = json.loads((output / "review.json").read_text(encoding="utf-8"))
    result = {"case": args.case.stem, "fixture": args.config is None, **score(case["expected"], review["findings"])}
    report = json.dumps(result, indent=2)
    output.with_suffix(".json").write_text(report + "\n", encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
