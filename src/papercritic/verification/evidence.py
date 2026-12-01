from ..core.schema import FINDING_FIELDS, PROFILE_FIELDS, PROBLEM_FIELDS, STATUSES, items, object_with


def profile_schema(value, anchors, materials):
    profile = object_with(value, PROFILE_FIELDS)
    claims = []
    evidence_text = {**{key: unit.text for key, unit in anchors.items()}, **materials}
    for entry in items(value, "claims"):
        claim = object_with(entry, ("claim", "anchor", "quote", "assessment"))
        if claim["anchor"] not in anchors or claim["quote"] not in anchors[claim["anchor"]].text:
            raise ValueError("Claim must cite a verbatim quote and valid anchor")
        evidence = []
        for item in items(entry, "evidence"):
            cited = object_with(item, ("anchor", "quote", "relationship"))
            if cited["anchor"] not in evidence_text or cited["quote"] not in evidence_text[cited["anchor"]]:
                raise ValueError("Claim evidence must cite a verbatim quote and valid anchor")
            evidence.append(cited)
        claims.append({**claim, "evidence": evidence})
    problems = [object_with(entry, PROBLEM_FIELDS) for entry in items(value, "research_problems")]
    return {**profile, "claims": claims, "research_problems": problems}


def findings_schema(value, anchors, priorities, limit):
    findings = []
    for entry in items(value, "findings"):
        finding = object_with(entry, FINDING_FIELDS)
        ident = finding["anchor"]
        if ident not in anchors or finding["quote"] not in anchors[ident].text:
            raise ValueError("Finding must cite a verbatim quote from an in-scope anchor")
        if finding["priority"] not in priorities or finding["status"] not in STATUSES:
            raise ValueError("Finding has an invalid priority or verification status")
        findings.append(finding)
    if len(findings) > limit:
        raise ValueError(f"Specialist returned more than {limit} findings")
    return findings
