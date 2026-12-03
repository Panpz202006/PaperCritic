"""Plan scientific rewrites and apply only eligible LaTeX prose edits."""

from collections import defaultdict
from dataclasses import asdict
import re

from ..agents.base import identify
from ..annotation.latex import read_lines, tex
from ..core.schema import items, object_with
from ..planning.milestones import MILESTONE_FIELDS
from ..resources import read_resource
from ..understanding.profile import build_profile

PROTECTED = re.compile(r"[\\{}$%&#_^~]|^\s*\[\d+\]", re.MULTILINE)
DIGITS = re.compile(r"\d+(?:\.\d+)?")
EDIT_FIELDS = ("anchor", "quote", "replacement", "reason", "change_type")


def rewrite_schema(value, scope):
    edits, seen = [], set()
    for row in items(value, "edits"):
        edit = object_with(row, EDIT_FIELDS)
        ident = edit["anchor"]
        if ident in seen or ident not in scope or edit["quote"] != scope[ident].text:
            raise ValueError("Rewrite edits must cite distinct in-scope anchors with exact original text.")
        if edit["change_type"] not in {"editorial", "approval"}:
            raise ValueError("Unknown rewrite change type.")
        seen.add(ident)
        edits.append(edit)
    plans = [object_with(row, MILESTONE_FIELDS) for row in items(value, "experiment_plan")]
    placeholders = []
    for row in items(value, "placeholders"):
        placeholder = object_with(row, ("kind", "caption", "content"))
        labels = items(row, "labels")
        if not 1 <= len(labels) <= 8 or any(not isinstance(label, str) or not label.strip() for label in labels):
            raise ValueError("A placeholder requires one to eight column or panel labels.")
        placeholders.append({**placeholder, "labels": labels})
    unresolved = items(value, "unresolved")
    if any(row["kind"] not in {"table", "figure"} for row in placeholders):
        raise ValueError("Placeholder kind must be table or figure.")
    if any(not isinstance(row, str) or not row.strip() for row in unresolved):
        raise ValueError("Expected nonempty strings for unresolved revision issues.")
    return {"edits": edits, "experiment_plan": plans, "placeholders": placeholders, "unresolved": unresolved}


def plan_rewrite(backend, anchors, selected, context, profile, review):
    scope = {unit.id: unit for unit in selected}
    data = {"manuscript": [asdict(unit) for unit in anchors], "context": context}
    if profile is None:
        profile = build_profile(backend, data, {unit.id: unit for unit in anchors},
                                {item["id"]: item["text"] for item in context["materials"]})
    plan = backend.ask(
        "rewrite", read_resource("prompts", "rewrite.txt") + f"\nMilestone fields: {MILESTONE_FIELDS}.",
        {**data, "profile": profile, "selected": list(scope), "review": review},
        lambda value: rewrite_schema(value, scope),
    )
    return plan


def apply_prose_edits(project, selected, plan):
    scope = {unit.id: unit for unit in selected}
    grouped = defaultdict(list)
    for edit in plan["edits"]:
        unit = scope[edit["anchor"]]
        can_apply = (
            edit["change_type"] == "editorial" and unit.kind == "paragraph"
            and not PROTECTED.search(unit.text) and not PROTECTED.search(edit["replacement"])
            and DIGITS.findall(unit.text) == DIGITS.findall(edit["replacement"])
        )
        edit["disposition"] = "applied" if can_apply else "author review required"
        if can_apply:
            grouped[unit.file].append((unit, edit))
    for name, changes in grouped.items():
        file = project / name
        lines = read_lines(file)
        for unit, edit in sorted(changes, key=lambda entry: entry[0].start, reverse=True):
            start = unit.start - 1
            old = lines[start:unit.end]
            if "\n".join(line.rstrip("\r\n") for line in old) != unit.text:
                raise ValueError("LaTeX source does not match the rewrite anchor.")
            last = old[-1]
            ending = last[len(last.rstrip("\r\n")):]
            lines[start:unit.end] = [tex(edit["replacement"]) + ending]
        file.write_bytes("".join(lines).encode("utf-8"))


def write_placeholders(project, main, placeholders, engine):
    if not placeholders:
        return None
    relative = main.parent / "papercritic-experiment-placeholders.tex"
    path = project / relative
    lines = ["% Optional floats. Include after the relevant experimental discussion.", ""]
    for placeholder in placeholders:
        kind = placeholder["kind"]
        labels = [tex(label, engine == "pdflatex") for label in placeholder["labels"]]
        caption = tex(placeholder["caption"], engine == "pdflatex")
        description = tex(placeholder["content"], engine == "pdflatex")
        lines += [r"\begin{" + kind + "}[tbp]", r"\centering"]
        if kind == "table":
            width = f"{0.76 / len(labels):.4f}"
            lines += [
                r"\begin{tabular}{" + (r"p{" + width + r"\linewidth}") * len(labels) + "}",
                r"\hline", " & ".join(labels) + r" \\", r"\hline",
                " & ".join(["--"] * len(labels)) + r" \\", r"\hline", r"\end{tabular}",
            ]
        else:
            for label in labels:
                lines.append(r"\fbox{\parbox[c][2cm][c]{0.40\linewidth}{\centering " + label + "}}")
        lines += [r"\caption{Unfilled placeholder. " + caption + ". " + description + "}", r"\end{" + kind + "}", ""]
    with path.open("x", encoding="utf-8") as output:
        output.write("\n".join(lines))
    return relative.as_posix()


def proposal_findings(plan, selected):
    scope = {unit.id: unit for unit in selected}
    findings = [
        identify("writing", {
            "anchor": edit["anchor"], "quote": edit["quote"],
            "priority": "P1" if edit["change_type"] == "approval" else "P2", "status": "potential issue",
            "what": "Proposed substantive change requiring author approval" if edit["change_type"] == "approval" else "Proposed editorial revision",
            "why": edit["reason"], "how": edit["replacement"],
            "implications": "Check the proposed wording against the source and supporting evidence before applying it.",
        }, scope)
        for edit in plan["edits"]
    ]
    extras = []
    for item in plan["experiment_plan"]:
        extras.append("Proposed experiment\n" + "\n".join(f"{key.replace('_', ' ').capitalize()}. {value}" for key, value in item.items()))
    for row in plan["placeholders"]:
        extras.append(f"Unfilled {row['kind']} placeholder\n{row['caption']}\n{row['content']}\n" + ", ".join(row["labels"]))
    extras.extend(f"Unresolved. {issue}" for issue in plan["unresolved"])
    if extras:
        unit = next((a for a in selected if re.search(r"result|experiment|evaluation", a.section, re.I)), selected[0])
        findings.append(identify("scientific reasoning", {
            "anchor": unit.id, "quote": unit.text[:160], "priority": "P2", "status": "requires further verification",
            "what": "Revision plan and open questions", "why": "These items require author follow-up.",
            "how": "\n\n".join(extras), "implications": "Planned experiments and placeholders describe future work.",
        }, scope))
    return findings
