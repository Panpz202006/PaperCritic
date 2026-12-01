from zipfile import BadZipFile

from . import import_units
from ..utils.files import safe_files


CONTEXT_KINDS = ("guidelines", "code", "results", "supplement", "reference", "previous-review")


TEXT_SUFFIXES = {
    ".txt", ".md", ".json", ".jsonl", ".yaml", ".yml", ".toml", ".csv", ".tsv",
    ".tex", ".bib", ".py", ".r", ".jl", ".m", ".c", ".cpp", ".h", ".java", ".ipynb",
}


def load_context(args, config, bibliography=()):
    evidence, warnings = [], []
    allowance = int(config.get("max_context_chars", 30000))
    for kind, path in [*args.context, *(("bibliography", path) for path in bibliography)]:
        path = path.resolve()
        if not path.exists():
            warnings.append(f"Unavailable {kind}: {path.name}")
            continue
        files = safe_files(path) if path.is_dir() else [path]
        for file in files:
            suffix = file.suffix.lower()
            if suffix not in TEXT_SUFFIXES | {".docx", ".pdf"}:
                if not path.is_dir():
                    warnings.append(f"Unsupported evidence format: {file.name}")
                continue
            if allowance <= 0:
                warnings.append(f"Context budget exhausted while reading {path.name}.")
                break
            name = file.relative_to(path).as_posix() if path.is_dir() else file.name
            try:
                if suffix in {".docx", ".pdf"}:
                    content = "\n\n".join(f"{locator}: {text}" for locator, _, text in import_units(file))
                else:
                    with file.open(encoding="utf-8", errors="replace") as handle:
                        content = handle.read(allowance + 1)
            except (OSError, ValueError, BadZipFile) as exc:
                warnings.append(f"Could not read {name}: {exc}")
                continue
            if not content.strip():
                warnings.append(f"No extractable text in {name}.")
                continue
            if len(content) > allowance:
                warnings.append(f"Evidence truncated by context budget: {name}")
            evidence.append({"id": f"E-{len(evidence) + 1:04d}", "kind": kind, "file": name, "text": content[:allowance]})
            allowance -= min(len(content), allowance)
    supplied = {e["kind"] for e in evidence}
    return {
        "venue": args.venue, "materials": evidence,
        "unavailable": sorted(set(CONTEXT_KINDS) - supplied), "warnings": warnings,
    }
