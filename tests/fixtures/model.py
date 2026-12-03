"""Deterministic model protocol fixture for the sample paper only."""

import json
import sys

from papercritic.core.schema import PROFILE_FIELDS
from papercritic.planning.milestones import MILESTONE_FIELDS

request = json.load(sys.stdin)
instruction, data = request["system"], request["data"]

if "Summarize the whole manuscript" in instruction:
    result = dict(zip(PROFILE_FIELDS, (
        "Detection of sensor drift under distribution shift.",
        "The paper studies calibration of detection thresholds under drift.",
        "Threshold calibration affects detection performance.",
        "The method assumes recent observations characterize a useful rolling window.",
        "The paper proposes adapting a threshold to recent observations.",
        "A rolling mean plus two standard deviations defines the threshold.",
        "The pilot compares F1 values on one split.",
        "The evaluation is limited to one stream and one random split.",
        "An independent test is needed to estimate out-of-sample gains.",
    )))
    abstract = next((a for a in data["manuscript"] if a["kind"] == "abstract"), data["manuscript"][0])
    pilot = next(a for a in data["manuscript"] if "0.84 versus" in a["text"])
    result["research_problems"] = [{
        "context": "Sensor measurements change over time.",
        "problem": "A fixed threshold may not account for drift.",
        "significance": "Poor adaptation can change detection performance.",
        "solution": "Estimate the threshold from a rolling window.",
        "evidence": "One pilot comparison only.",
        "implications": "Independent support would justify a bounded deployment claim.",
    }]
    result["claims"] = [{
        "claim": "The abstract asserts universal improvement.",
        "anchor": abstract["id"], "quote": (
            "always improves sensor drift detection" if abstract["kind"] == "abstract" else abstract["text"][:30]
        ),
        "assessment": "The pilot supplies limited support.",
        "evidence": [{"anchor": pilot["id"], "quote": "0.84 versus 0.79", "relationship": "Single pilot comparison."}],
    }]
elif "Develop an evidence-grounded scientific revision" in instruction:
    selected = set(data["selected"])
    result = {
        "edits": [
            {"anchor": a["id"], "quote": a["text"], "change_type": "editorial",
             "replacement": a["text"].replace("On the first test split, our method outperforms", "On the first test split, the adaptive method outperforms"),
             "reason": "Name the adaptive method explicitly."}
            for a in data["manuscript"] if a["id"] in selected and "0.84 versus" in a["text"]
        ],
        "experiment_plan": [],
        "placeholders": [{"kind": "table", "caption": "Independent test results", "content": "Method and held-out F1.", "labels": ["Method", "Held-out F1"]}],
        "unresolved": ["An independent test is still required."],
    }
elif "Act as a senior reviewer" in instruction:
    result = {
        "assessment": "The pilot reports a promising F1 difference, but an independent evaluation is needed.",
        "cross_section_consistency": "The abstract's universal claim exceeds the scope of the one-stream pilot.",
        "revision_strategy": "Freeze a new test split, then revise the headline claim using the held-out estimate.",
        "findings": data["candidates"], "milestones": [],
    }
    for finding in data["candidates"]:
        if finding["category"] == "experiments":
            result["milestones"].append({
                "finding_id": finding["id"],
                **dict(zip(MILESTONE_FIELDS, (
                    "Does the gain persist on future data?",
                    "Adaptive thresholding improves held-out F1.",
                    "The pilot uses the evaluation split to select thresholds.",
                    "Use the reported stream with a chronological holdout and add separate sensors if available.",
                    "Compare the fixed threshold under the same tuning budget.",
                    "Report F1, per-sensor F1 and paired uncertainty.",
                    "Vary threshold policy and sensor stream.",
                    "Use identical preprocessing and eligibility rules.",
                    "Split chronologically. Tune thresholds in the middle block. Lock tuning and evaluate in the final block.",
                    "A positive gain may persist under the held-out design.",
                    "A positive paired difference supports a bounded claim.",
                    "A null result warrants revising the claim and examining drift types.",
                ))),
            })
else:
    checks = {
        "experiments": (
            "Thresholds for both methods were selected using the same split.",
            "The reported test split was used during threshold selection.",
            "The comparison cannot estimate performance on an untouched test set.",
            "Tune thresholds on a separate validation split, then freeze them and compare paired test F1.",
        ),
        "scientific reasoning": (
            "always improves sensor drift detection",
            "The abstract asserts universal improvement.",
            "Evidence from one stream cannot establish improvement across deployment conditions.",
            "Limit the claim to this pilot until independent sensors and drift regimes are evaluated.",
        ),
        "mathematics": (
            "is scale invariant",
            "The proposition does not specify the permitted transformation or the quantity claimed invariant.",
            "The reported threshold scales under positive rescaling. Decision invariance is a distinct claim.",
            "Specify a positive scaling and prove decision invariance by transforming both signal and threshold.",
        ),
    }
    result = {"findings": []}
    for category, (quote, what, why, how) in checks.items():
        if f"Review {category}." not in instruction:
            continue
        for a in data["selected"]:
            if quote in a["text"]:
                result["findings"].append({
                    "anchor": a["id"], "quote": quote, "priority": "P1",
                    "status": "confirmed issue", "what": what, "why": why, "how": how,
                    "implications": "This revision makes the scope of the result testable.",
                })
print(json.dumps(result))
