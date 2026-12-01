from pathlib import Path
import re

from ..core.models import anchor


SECTION = re.compile(r"\\(?:part|chapter|section|subsection|subsubsection|paragraph)\*?(?:\[[^\]]*\])?\{([^{}]+)\}")


INCLUDE = re.compile(r"^\s*\\(?:input|include)\s*\{([^{}]+)\}\s*$")


ENV = re.compile(r"\\(begin|end)\{([^{}]+)\}")


DISPLAY = re.compile(r"\\\[|\\\]")


COMMENT = re.compile(r"(?<!\\)%.*")


STRUCTURAL = re.compile(r"^\s*\\(?:maketitle|tableofcontents|bibliography|bibliographystyle|printbibliography|appendix|clearpage|newpage|label|title|author|date|documentclass|usepackage|newcommand|renewcommand|def|if\w*|else|fi)\b")


UNTEXTUAL = {"verbatim", "Verbatim", "lstlisting", "minted", "comment", "filecontents", "filecontents*", "thebibliography"}


def locate_main(path):
    if path.is_file():
        return path
    candidates = [
        p for p in sorted(path.rglob("*.tex"))
        if not p.is_symlink() and re.search(r"(?m)^\s*\\documentclass\b", p.read_text(encoding="utf-8", errors="replace"))
    ]
    if len(candidates) != 1:
        raise ValueError("Expected one LaTeX root document. Pass the main .tex file and optionally --project-root.")
    return candidates[0]


def parse_latex(root, main):
    anchors, warnings, seen = [], [], set()
    section = "Front matter"
    body = False

    def visit(path, stack):
        nonlocal section, body
        if not path.is_relative_to(root):
            raise ValueError(f"LaTeX include escapes project: {path}")
        rel = path.relative_to(root).as_posix()
        if path in stack or path in seen:
            warnings.append(f"Repeated or circular include skipped: {rel}")
            return
        if not path.is_file():
            warnings.append(f"Missing include: {rel}")
            return
        seen.add(path)
        lines = path.read_text(encoding="utf-8").splitlines()
        block, environments, start, braces = [], [], 0, 0

        def flush(end, kind="paragraph"):
            if block and any(COMMENT.sub("", line).strip() for line in block):
                anchors.append(anchor(rel, start, end, section, kind, "\n".join(block)))
            block.clear()

        for index, line in enumerate(lines, 1):
            code = COMMENT.sub("", line).strip()
            if code == r"\begin{document}":
                body = True
                continue
            if code == r"\end{document}":
                if not environments and not braces:
                    flush(index - 1)
                body = False
                continue
            if not body:
                continue
            if environments and environments[-1] in UNTEXTUAL:
                if code.startswith(r"\end{" + environments[-1] + "}"):
                    environments.pop()
                    if not environments:
                        block.clear()
                continue
            heading = SECTION.match(code)
            include = INCLUDE.fullmatch(code)
            if not environments and not braces:
                if heading or include or STRUCTURAL.match(code) or not code:
                    flush(index - 1)
                    if heading:
                        section = heading.group(1)
                    if include:
                        name = Path(include.group(1))
                        name = name if name.suffix else name.with_suffix(".tex")
                        base = main.parent / name
                        candidate = base if base.exists() else path.parent / name
                        visit(candidate.resolve(), (*stack, path))
                    continue
                if code.startswith((r"\input", r"\include")):
                    flush(index - 1)
                    warnings.append(f"Unsupported include syntax at {rel}:{index}")
                    continue
            tokens = sorted(
                [(m.start(), *m.groups()) for m in ENV.finditer(code)]
                + [(m.start(), "begin" if m[0].endswith("[") else "end", "display") for m in DISPLAY.finditer(code)]
            )
            if not environments and not braces and tokens and tokens[0][1] == "begin":
                flush(index - 1)
            if not block:
                start = index
            block.append(line)
            kind = None
            for _, action, name in tokens:
                if action == "begin":
                    environments.append(name)
                    kind = None
                elif environments and environments[-1] == name:
                    environments.pop()
                    kind = name
                else:
                    warnings.append(f"Unmatched environment at {rel}:{index}")
            if not environments or environments[-1] not in UNTEXTUAL:
                for char in re.findall(r"(?<!\\)[{}]", code):
                    braces += 1 if char == "{" else -1
            if kind and not environments and not braces:
                if kind in UNTEXTUAL:
                    block.clear()
                else:
                    flush(index, kind)
        if environments or braces:
            warnings.append(f"Unbalanced or unsupported LaTeX construct in {rel}. Trailing block skipped.")
        else:
            flush(len(lines))

    visit(main, ())
    return anchors, warnings
