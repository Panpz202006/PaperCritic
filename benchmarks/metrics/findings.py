"""Score exact category, priority, and evidence matches on curated cases."""

from collections import Counter


def score(expected, findings):
    def count(entries):
        return Counter((row["category"], row["priority"], row["quote"]) for row in entries)

    matches = sum((count(expected) & count(findings)).values())
    return {
        "expected": len(expected),
        "reported": len(findings),
        "matches": matches,
        "precision": matches / len(findings) if findings else None,
        "recall": matches / len(expected) if expected else None,
    }
