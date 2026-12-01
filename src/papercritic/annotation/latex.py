from collections import defaultdict
import hashlib
import re

from ..agents import CATEGORIES
from ..resources import read_resource
from ..utils.files import digest

STYLE = read_resource("templates", "papercritic-review.tex")


TEX_ESCAPES = {
    "\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "%": r"\%", "&": r"\&",
    "#": r"\#", "$": r"\$", "_": r"\_", "^": r"\textasciicircum{}", "~": r"\textasciitilde{}",
    "–": "--", "—": "---", "‘": "`", "’": "'", "“": "``", "”": "''",
}


def tex(text, ascii_only=False):
    return "".join(
        TEX_ESCAPES.get(char, f"[U+{ord(char):04X}]" if ascii_only and ord(char) > 127 else char)
        for char in " ".join(text.split())
    )


def read_lines(path):
    return path.read_bytes().decode("utf-8").splitlines(keepends=True)


def annotation(finding, ascii_only):
    color = CATEGORIES[finding["category"]][0]
    heading = " | ".join(finding[key] for key in ("id", "category", "priority", "status"))
    parts = [r"\textbf{" + tex(heading) + "}"]
    for label in ("quote", "what", "why", "how", "implications"):
        parts.append(r"\textbf{" + label.capitalize() + ".} " + tex(finding[label], ascii_only))
    return r"\PaperCriticNote{" + color + "}{" + r"\newline ".join(parts) + "}"


def annotate(target, main, findings, engine):
    support = target / main.parent / "papercritic-review.tex"
    if support.exists():
        raise ValueError("Project already contains papercritic-review.tex")
    placements = defaultdict(lambda: defaultdict(list))
    for finding in findings:
        location = finding["location"]
        placements[location["file"]][location["end"]].append(finding)
    main_lines = read_lines(target / main)
    matches = [n for n, line in enumerate(main_lines) if re.match(r"^\s*\\begin\{document\}", line)]
    if len(matches) != 1:
        raise ValueError("Expected one standalone \\begin{document} line")
    placements[main.as_posix()]
    audit, restored = {}, {}
    for relative, locations in placements.items():
        path = target / relative
        lines = read_lines(path)
        previous = digest(path)
        out, inserted = [], set()

        def add(line):
            inserted.add(len(out))
            out.append(line)

        for index, line in enumerate(lines, 1):
            if relative == main.as_posix() and index == matches[0] + 1:
                add(r"\input{papercritic-review.tex}" + "%\n")
            out.append(line)
            for finding in locations[index]:
                if not out[-1].endswith(("\n", "\r")):
                    raise ValueError(f"Cannot insert after an unterminated line in {relative}")
                add(annotation(finding, engine == "pdflatex") + "%\n")
                audit[finding["id"]] = {"file": relative, "after_original_line": index, "annotated_line": len(out)}
        path.write_bytes("".join(out).encode("utf-8"))
        recovered = "".join(line for i, line in enumerate(read_lines(path)) if i not in inserted)
        restored[relative] = hashlib.sha256(recovered.encode()).hexdigest() == previous
    support.write_text(STYLE, encoding="utf-8")
    if set(audit) != {finding["id"] for finding in findings}:
        raise ValueError("Annotation placement is incomplete")
    return audit, restored


def write_import(project, units, path):
    entry = project / "papercritic-import.tex"
    lines = [
        r"\documentclass{article}", r"\usepackage[T1]{fontenc}",
        r"\begin{document}", r"\section*{Extracted manuscript}",
        r"\noindent Source: " + tex(path.name, True) + r"\par", "",
    ]
    locators = []
    for locator, section, paragraph in units:
        lines.extend([r"\noindent\textit{" + tex(locator, True) + r"}\par", tex(paragraph, True), ""])
        locators.append((len(lines) - 1, locator, section, paragraph))
    lines.append(r"\end{document}")
    entry.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return entry, locators
