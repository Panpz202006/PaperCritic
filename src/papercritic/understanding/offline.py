import re

from ..agents.base import identify
from ..core.schema import PROFILE_FIELDS


OFFLINE_RULES = (
    ("scientific reasoning", "P1", r"\b(?:proves?|guarantees?|always|all datasets)\b",
     "The scope of this claim warrants an evidence check.",
     "A guarantee or universal conclusion requires evidence extending to the stated conditions.",
     "State the population and assumptions explicitly. Link each condition to a proof or evaluation, and narrow the claim where coverage is missing."),
    ("experiments", "P1", r"\b(?:outperforms?|state.of.the.art|accuracy|AUROC|F1)\b",
     "Check whether this comparison includes matched conditions and uncertainty.",
     "A point estimate can reflect sampling variability, tuning differences or differences in data access.",
     "Report split construction, baseline tuning and repeated paired results. Add confidence intervals for the difference and document the unit of resampling."),
    ("methodology", "P1", r"\b(?:novel|first method|first to)\b",
     "The scope of the novelty claim requires verification.",
     "An unsupported priority claim makes the methodological contribution hard to assess.",
     "Define the exact point of distinction and compare it against the closest prior methods using their original publications."),
)


def offline_review(anchors, scope, categories, priorities, limit):
    profile = {field: "Requires model-based review or human assessment." for field in PROFILE_FIELDS}
    profile["claims"] = []
    profile["research_problems"] = []
    counts, findings, milestones = {}, [], []
    for category, priority, pattern, what, why, how in OFFLINE_RULES:
        for unit in anchors:
            match = re.search(pattern, unit.text, re.I)
            if not match:
                continue
            quote = unit.text[max(0, match.start() - 90):match.end() + 110].strip()
            profile["claims"].append({
                "claim": quote, "anchor": unit.id, "quote": quote,
                "assessment": "Candidate claim. Supporting evidence requires verification.", "evidence": [],
            })
            if unit.id not in scope or category not in categories or priority not in priorities or counts.get(category, 0) >= limit:
                continue
            finding = identify(category, {
                "anchor": unit.id, "quote": quote, "priority": priority,
                "status": "requires further verification", "what": what, "why": why,
                "how": how, "implications": "A successful check clarifies the scope of the scientific conclusion.",
            }, scope)
            counts[category] = counts.get(category, 0) + 1
            findings.append(finding)
            if category == "experiments":
                milestones.append({
                    "finding_id": finding["id"],
                    "research_question": "Does the claimed gain persist under matched conditions?",
                    "hypothesis": "The paired improvement is positive after holding data and tuning budgets fixed.",
                    "motivation": why,
                    "datasets": "Use the reported test data and a separate held-out dataset where feasible.",
                    "baselines": "Use the reported comparator and a strong task-appropriate reference implementation.",
                    "metrics": "Use the stated primary metric and a paired interval for its difference.",
                    "variables": "Vary method, seed and dataset while recording each run.",
                    "controls": "Share splits, preprocessing, tuning budgets and metric definitions across methods.",
                    "procedure": "Freeze splits and metrics. Tune on validation data. Evaluate each method on matched splits and seeds. Resample independent test units and report paired differences.",
                    "expected_observations": "The estimated gain may persist, shrink, or vary by dataset.",
                    "positive_interpretation": "A consistent positive difference supports the claim under the evaluated conditions.",
                    "negative_interpretation": "Wide intervals or inconsistent gains warrant narrowing the claim and investigating sensitivity.",
                })
    return profile, {
        "assessment": "Offline screening produced provisional checks. Full scientific assessment requires a model or human review.",
        "cross_section_consistency": "Requires further verification.",
        "revision_strategy": "Resolve evidence checks before drawing conclusions about the manuscript.",
        "findings": findings, "milestones": milestones,
    }
