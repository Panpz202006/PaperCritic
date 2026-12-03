from dataclasses import asdict
import hashlib
import json

from ..core.schema import FINDING_FIELDS, STATUSES
from ..verification.evidence import findings_schema


def identify(category, finding, anchors):
    fields = [category, finding["anchor"], finding["quote"], finding["what"]]
    ident = hashlib.sha256(json.dumps(fields).encode()).hexdigest()[:16]
    location = asdict(anchors[finding["anchor"]])
    location.pop("text")
    return {**finding, "id": f"RC-{ident}", "category": category, "location": location}


def review_category(backend, category, responsibility, data, scope, priorities, limit):
    raw = backend.ask(
        category,
        f"Review {category}. {responsibility} Examine the global profile and claim–evidence map before reviewing the selected units. Check relevant cross-section dependencies and distinguish unsupported claims from contradictions. "
        f"Return findings as up to {limit} objects with string fields {FINDING_FIELDS}. "
        f"Use priorities {priorities} and statuses {STATUSES}. Quote selected text verbatim. "
        "P0 threatens a core claim, P1 requires substantive revision, P2 improves clarity or consistency. "
        "For each finding explain what's wrong, why it matters and how to revise it. An empty list is valid.",
        data,
        lambda value: {"findings": findings_schema(value, scope, priorities, limit)},
    )
    return raw["findings"]
