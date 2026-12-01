PROFILE_FIELDS = (
    "context", "problem_and_gap", "significance", "hypotheses_and_assumptions",
    "solution_and_contributions", "mathematics_and_algorithms", "experimental_methodology",
    "limitations_and_conclusions", "implications",
)


PROBLEM_FIELDS = ("context", "problem", "significance", "solution", "evidence", "implications")


FINDING_FIELDS = ("anchor", "quote", "priority", "status", "what", "why", "how", "implications")


STATUSES = ("confirmed issue", "potential issue", "requires further verification")


def object_with(value, fields):
    if not isinstance(value, dict) or any(not isinstance(value.get(key), str) or not value[key].strip() for key in fields):
        raise ValueError(f"Expected nonempty string fields: {', '.join(fields)}")
    return {key: value[key] for key in fields}


def items(value, field):
    if not isinstance(value, dict) or not isinstance(value.get(field), list):
        raise ValueError(f"Expected a JSON array in {field}")
    return value[field]
