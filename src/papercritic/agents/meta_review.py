from ..core.schema import STATUSES, items, object_with
from ..planning.milestones import MILESTONE_FIELDS, validate_milestones


def meta_schema(value, candidates, priorities):
    meta = object_with(value, ("assessment", "cross_section_consistency", "revision_strategy"))
    index = {entry["id"]: entry for entry in candidates}
    findings, seen = [], set()
    for entry in items(value, "findings"):
        changes = object_with(entry, ("id", "priority", "status", "what", "why", "how", "implications"))
        ident = changes["id"]
        if ident not in index or ident in seen or changes["priority"] not in priorities or changes["status"] not in STATUSES:
            raise ValueError("Invalid or duplicate meta-review decision")
        original = index[ident]
        if changes["status"] == "confirmed issue" and original["status"] != "confirmed issue":
            raise ValueError("Meta-review cannot mark a speculative candidate as confirmed")
        seen.add(ident)
        findings.append({**original, **changes})
    return {**meta, "findings": findings, "milestones": validate_milestones(value, findings)}


def consolidate(backend, global_data, profile, candidates, priorities):
    return backend.ask(
        "meta",
        "Act as a senior reviewer. Check candidates against same and cross-section evidence, remove duplicates "
        "and contradictions, calibrate priorities, and give an overall assessment and revision order. "
        "Preserve IDs and do not upgrade unconfirmed candidates to confirmed. "
        f"Return assessment, cross_section_consistency, revision_strategy strings, findings as "
        f"an array with id, priority ({priorities}), status ({STATUSES}), what, why, how, implications. "
        f"Return milestones with finding_id and strings {MILESTONE_FIELDS}, one for each retained P0/P1 "
        "experimental finding. Give executable steps, controls and positive/negative interpretations, "
        "label predictions as hypotheses, and explain selection criteria for resources not identified in the evidence. Check data splits for leakage and require comparisons under matched protocols. Identify missing experimental results and unverified references explicitly.",
        {**global_data, "profile": profile, "candidates": candidates},
        lambda value: meta_schema(value, candidates, priorities),
    )
