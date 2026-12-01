from ..core.schema import items, object_with


MILESTONE_FIELDS = (
    "research_question", "hypothesis", "motivation", "datasets", "baselines", "metrics",
    "variables", "controls", "procedure", "expected_observations", "positive_interpretation",
    "negative_interpretation",
)


def validate_milestones(value, findings):
    by_id = {finding["id"]: finding for finding in findings}
    required = {f["id"] for f in findings if f["category"] == "experiments" and f["priority"] in {"P0", "P1"}}
    milestones, linked = [], set()
    for entry in items(value, "milestones"):
        milestone = object_with(entry, ("finding_id", *MILESTONE_FIELDS))
        ident = milestone["finding_id"]
        if ident in linked or ident not in by_id or by_id[ident]["category"] != "experiments":
            raise ValueError("Milestone must link to a distinct retained experimental finding")
        linked.add(ident)
        milestones.append(milestone)
    if not required <= linked:
        raise ValueError("Missing milestone for a major experimental finding")
    return milestones
