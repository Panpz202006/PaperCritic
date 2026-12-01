from zipfile import ZIP_DEFLATED, ZipFile

from ..planning.milestones import MILESTONE_FIELDS
from ..utils.files import safe_files


def build_zip(project, main, output):
    with ZipFile(output, "w", compression=ZIP_DEFLATED) as archive:
        archive.comment = f"Overleaf main document: {main.as_posix()}".encode()
        for file in safe_files(project):
            archive.write(file, file.relative_to(project).as_posix())
    with ZipFile(output) as archive:
        return archive.testzip() is None and main.as_posix() in archive.namelist()


def write_summary(path, profile, review, warnings):
    lines = [
        "# Scientific review", "", review["assessment"], "",
        "## Cross-section consistency", "", review["cross_section_consistency"], "",
        "## Revision strategy", "", review["revision_strategy"], "",
        f"The profile contains {len(profile['claims'])} mapped claims.", "",
    ]
    for finding in review["findings"]:
        location = finding["location"]
        lines.extend([
            f"### {finding['priority']} · {finding['id']} · {finding['category']}", "",
            f"{location['file']}:{location['start']}–{location['end']} · {location['section']} · {finding['status']}", "",
            f"**Evidence** — {finding['quote']}", "",
            f"**What** — {finding['what']}", "", f"**Why** — {finding['why']}", "",
            f"**How** — {finding['how']}", "", f"**Implications** — {finding['implications']}", "",
        ])
    if review["milestones"]:
        lines.extend(["## Experimental milestones", ""])
        for milestone in review["milestones"]:
            lines.extend([f"### {milestone['finding_id']}", ""])
            for field in MILESTONE_FIELDS:
                lines.extend([f"- **{field.replace('_', ' ').capitalize()}** — {milestone[field]}"])
            lines.append("")
    if warnings:
        lines.extend(["## Evidence and parser limitations", "", *[f"- {warning}" for warning in warnings], ""])
    path.write_text("\n".join(lines), encoding="utf-8")
