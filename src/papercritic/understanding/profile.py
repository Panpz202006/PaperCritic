from ..core.schema import PROFILE_FIELDS, PROBLEM_FIELDS
from ..verification.evidence import profile_schema


def build_profile(backend, global_data, anchors, materials):
    return backend.ask(
        "profile",
        f"Summarize the whole manuscript. Provide strings for {PROFILE_FIELDS}. "
        "Provide claims as [{claim, anchor, quote, assessment, evidence:[{anchor, quote, relationship}]}]. "
        f"Provide research_problems as an array of objects with strings {PROBLEM_FIELDS}, one per major problem. "
        "Claims must quote a manuscript anchor. Evidence can quote a manuscript anchor or a supporting material ID. "
        "Quotes must exactly match the cited text. Use an empty evidence array when support is unavailable. "
        "Differentiate asserted, partial, conflicting and directly supported claims in assessment.",
        global_data, lambda value: profile_schema(value, anchors, materials),
    )
