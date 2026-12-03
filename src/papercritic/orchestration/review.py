from dataclasses import asdict

from ..agents import CATEGORIES
from ..agents.base import identify, review_category
from ..agents.meta_review import consolidate
from ..understanding.offline import offline_review
from ..understanding.profile import build_profile


def run_review(anchors, selected, context, config, backend):
    all_anchors = {a.id: a for a in anchors}
    scope = {a.id: a for a in selected}
    categories = config.get("categories", list(CATEGORIES))
    priorities = config.get("priorities", ["P0", "P1", "P2"])
    depth = config.get("depth", "standard")
    limits = {"quick": 2, "standard": 6, "deep": 12}
    if depth not in limits or not categories or not priorities or set(categories) - CATEGORIES.keys() or set(priorities) - {"P0", "P1", "P2"}:
        raise ValueError("Invalid depth, categories or priorities")
    categories = list(dict.fromkeys(categories))
    limit = limits[depth]
    if backend.kind == "offline":
        return offline_review(anchors, scope, categories, priorities, limit)

    materials = {item["id"]: item["text"] for item in context["materials"]}
    global_data = {"manuscript": [asdict(a) for a in anchors], "context": context, "depth": depth}
    profile = build_profile(backend, global_data, all_anchors, materials)
    data = {"manuscript": global_data["manuscript"], "profile": profile, "selected": [asdict(a) for a in selected], "context": context, "depth": depth}
    candidates = {}
    for category in categories:
        for finding in review_category(backend, category, CATEGORIES[category][1], data, scope, priorities, limit):
            item = identify(category, finding, scope)
            candidates[item["id"]] = item
    return profile, consolidate(backend, global_data, profile, list(candidates.values()), priorities)
