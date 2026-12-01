import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

from ..annotation.latex import STYLE
from ..utils.files import copy_project, safe_files


def compile_project(project, main, output, name, engine, timeout, clean=False):
    latexmk = shutil.which("latexmk")
    if not latexmk:
        return {"status": "unavailable", "reason": "latexmk is missing."}, {}
    if not shutil.which(engine):
        return {"status": "unavailable", "reason": f"{engine} is missing."}, {}
    with TemporaryDirectory(prefix="papercritic-tex-") as directory:
        work = Path(directory)
        build = work / "project"
        copy_project(project, build, safe_files(project))
        if clean:
            style = build / main.parent / "papercritic-review.tex"
            if style.exists():
                style.write_text(STYLE.replace("\\reviewcommentstrue", "\\reviewcommentsfalse"), encoding="utf-8")
        cwd = build / main.parent
        bundle = work / "build"
        flag = {"pdflatex": "-pdf", "xelatex": "-xelatex", "lualatex": "-lualatex"}[engine]
        command = [
            latexmk, "-norc", flag, "-g", "-interaction=nonstopmode", "-halt-on-error",
            "-latexoption=-no-shell-escape", f"-outdir={bundle}", "./" + main.name,
        ]
        env = {**os.environ, "openout_any": "p"}
        try:
            result = subprocess.run(command, cwd=cwd, env=env, capture_output=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            return {"status": "failed", "reason": f"Compilation exceeded {timeout} seconds."}, {}
        log = bundle / main.with_suffix(".log").name
        transcript = result.stdout + b"\n" + result.stderr
        if log.is_file():
            compiler_log = log.read_text(encoding="utf-8", errors="replace")
        else:
            compiler_log = transcript.decode("utf-8", errors="replace")
        diagnostics = [
            line.strip() for line in compiler_log.splitlines()
            if re.search(r"undefined|multiply defined|not found|^!|rerun", line, re.I)
        ]
        report = {
            "status": "passed" if result.returncode == 0 else "failed",
            "exit_code": result.returncode, "diagnostics": diagnostics,
            "references": "warnings" if any(re.search(r"undefined|multiply defined", ln, re.I) for ln in diagnostics) else "no detected warnings",
        }
        pdf = bundle / main.with_suffix(".pdf").name
        if report["status"] == "passed" and pdf.is_file():
            shutil.copyfile(pdf, output / f"{name}.pdf")
        else:
            report["status"] = "failed"
            report["log"] = f"{name}.log"
            (output / report["log"]).write_bytes(transcript + b"\n" + compiler_log.encode())
        labels = {}
        citations, float_numbers = [], []
        for aux in sorted(bundle.rglob("*.aux")):
            content = aux.read_text(encoding="utf-8", errors="replace")
            for key, numbering in re.findall(r"(?m)^\\newlabel\{([^{}]+)\}\{\{([^{}]*)\}", content):
                labels[key] = numbering
            float_numbers.extend(re.findall(
                r"\\@writefile\{(lof|lot)\}\{\\contentsline\s*\{[^{}]+\}\{\\numberline\s*\{([^{}]*)\}", content
            ))
            citations.extend(re.findall(r"(?m)^\\(?:citation|bibcite|abx@aux@cite)\b.*", content))
        return report, {"labels": labels, "citations": sorted(set(citations)), "float_numbers": float_numbers}


def inspect_pdfs(output, findings):
    """Check visible IDs and compare baseline and clean text where extraction is available."""
    try:
        from pypdf import PdfReader
    except ImportError:
        return {"status": "unverified", "reason": "Install the pdf extra to check extracted PDF text."}

    def read(name):
        pages = PdfReader(output / f"{name}.pdf").pages
        return ["".join((page.extract_text() or "").split()) for page in pages]

    try:
        annotated = "".join(read("annotated"))
        clean = read("clean")
        baseline = read("baseline")
    except Exception as exc:
        return {"status": "unverified", "reason": f"PDF text extraction failed: {exc}"}
    missing = [finding["id"] for finding in findings if finding["id"] not in annotated]
    leaked = [finding["id"] for finding in findings if finding["id"] in "".join(clean)]
    same = clean == baseline
    return {
        "status": "matched" if same and not missing and not leaked else "changed",
        "clean_text_and_pagination_match_baseline": same,
        "missing_annotated_ids": missing,
        "ids_in_clean_pdf": leaked,
    }
