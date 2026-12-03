from dataclasses import asdict
import logging
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from ..annotation.latex import annotate, write_import
from ..annotation.native import annotate_original
from ..annotation.sections import groups_for, pdf_sections, word_sections
from ..core.config import load_config
from ..core.models import anchor
from ..ingestion import import_units
from ..ingestion.context import load_context
from ..ingestion.latex import locate_main, parse_latex
from ..providers.backend import Backend
from ..reporting.artifacts import build_zip, write_summary
from ..reporting.publication import publish
from ..storage.json_store import write_json
from ..storage.provenance import snapshot
from ..utils.files import copy_project, digest, safe_files
from ..verification.compilation import compile_project, inspect_pdfs
from .review import run_review
from .rewrite import apply_prose_edits, plan_rewrite, proposal_findings, write_placeholders


def execute(args):
    config = load_config(args.config) if args.config else {}
    source, out = args.manuscript.resolve(strict=True), args.out.resolve()
    imported = source.suffix.lower() in {".docx", ".pdf"} and source.is_file()
    if args.section_comments and not imported:
        raise ValueError("Section comments require a Word (.docx) or PDF file.")
    if imported and args.mode != "review":
        args.section_comments = True
    main_source = source if imported else locate_main(source)
    if not imported and main_source.suffix.lower() != ".tex":
        raise ValueError("Input must be a LaTeX project, .tex, .docx, or .pdf")
    root = args.project_root.resolve(strict=True) if args.project_root else (source if source.is_dir() else source.parent)
    if not imported and (not main_source.is_relative_to(root) or out.is_relative_to(root) or root.is_relative_to(out)):
        raise ValueError("The LaTeX entry point must be inside its project, and output must be outside the project tree.")
    if imported and (out == source or source.is_relative_to(out)):
        raise ValueError("Output must be separate from the input document.")
    if out.exists() and any(out.iterdir()) and not (out / ".papercritic-output").is_file():
        raise ValueError("Output must be empty or a directory created by PaperCritic.")
    engine = config.get("engine", "pdflatex")
    if engine not in {"pdflatex", "xelatex", "lualatex"}:
        raise ValueError("Unknown LaTeX engine")
    out.mkdir(parents=True, exist_ok=True)
    lock = out / ".papercritic-lock"
    try:
        lock.mkdir()
    except FileExistsError as exc:
        raise ValueError("Output is locked by another review run.") from exc
    try:
        if not args.section_comments:
            (out / ".papercritic-output").touch()
        model_config = {**config.get("backend", {}), "prompts": config.get("prompts", {})}
        with TemporaryDirectory(prefix=".papercritic-run-", dir=out) as directory:
            stage = Path(directory)
            cache = stage / ".cache" if args.section_comments else out / ".cache"
            backend = Backend(model_config, cache, args.allow_external)
            failed = build(args, config, source, root, main_source, imported, backend, stage, engine)
            publish(stage, out)
        return 2 if failed else 0
    finally:
        lock.rmdir()


def build(args, config, source, root, main_source, imported, backend, stage, engine):
    project = stage / "annotated_manuscript"
    if not args.section_comments:
        project.mkdir()
    if imported:
        original_hash = digest(source)
        units = import_units(source)
        if args.section_comments:
            main = Path(source.name)
            locators = [(line, *unit) for line, unit in enumerate(units, 1)]
            warnings = []
        else:
            entry, locators = write_import(project, units, source)
            main = entry.relative_to(project)
            warnings = ["PDF deliverables for imported documents use a re-typeset text rendition. Extraction may omit layout, math, figures or scanned text."]
        anchors = [
            anchor(main.as_posix(), line, line, section, "paragraph", text)
            for line, _, section, text in locators
        ]
        original_locations = {a.id: locator for a, (_, locator, _, _) in zip(anchors, locators)}
    else:
        files = list(safe_files(root))
        original_hash = snapshot(root, files)
        main = main_source.relative_to(root)
        copy_project(root, project, files)
        anchors, warnings = parse_latex(project, project / main)
        original_locations = {}
    if not anchors:
        raise ValueError("No reviewable text found. Check LaTeX structure or supply a text-searchable document.")
    names = {name.casefold() for name in args.section}
    if names - {a.section.casefold() for a in anchors}:
        raise ValueError("Section not found. Available sections: " + ", ".join(dict.fromkeys(a.section for a in anchors)))
    selected = [a for a in anchors if not names or a.section.casefold() in names]
    bibliography = [file for file in files if file.suffix.lower() == ".bib"] if not imported else []
    context = load_context(args, config, bibliography)
    warnings.extend(context["warnings"])
    if context["unavailable"]:
        warnings.append("Evidence not supplied or unavailable: " + ", ".join(context["unavailable"]) + ".")
    if not args.venue:
        warnings.append("Target venue was not supplied.")
    if args.mode != "review" and backend.kind == "offline":
        raise ValueError("Rewriting requires a model-backed review configuration.")
    profile, review = (None, {"findings": [], "milestones": []})
    if args.mode != "rewrite":
        profile, review = run_review(anchors, selected, context, config, backend)

    revision_failed = False
    if args.mode != "review":
        plan = plan_rewrite(backend, anchors, selected, context, profile, review)
        if args.section_comments:
            review["findings"].extend(proposal_findings(plan, selected))
        else:
            revised = stage / "revised_manuscript"
            copy_project(project, revised, safe_files(project))
            apply_prose_edits(revised, selected, plan)
            plan["placeholder_source"] = write_placeholders(revised, main, plan["placeholders"], engine)
            revised_anchors, parse_warnings = parse_latex(revised, revised / main)
            plan["warnings"] = warnings + parse_warnings
            if args.mode == "review-rewrite":
                revised_selected = [a for a in revised_anchors if not names or a.section.casefold() in names]
                if [a.text for a in revised_anchors] != [a.text for a in anchors]:
                    _, reassessment = run_review(revised_anchors, revised_selected, context, config, backend)
                else:
                    reassessment = review
                plan["initial_findings"] = review["findings"]
                plan["reassessed_findings"] = reassessment["findings"]
                plan["reassessed_milestones"] = reassessment["milestones"]
            if not args.no_compile:
                timeout = float(config.get("compile_timeout", 120))
                original, expected = compile_project(project, main, stage, "baseline", engine, timeout)
                result, actual = compile_project(revised, main, stage, "revised", engine, timeout)
                checkable = original["status"] == result["status"] == "passed"
                plan["compilation"] = {"baseline": original, "revised": result}
                plan["citations_and_numbering"] = ("matched" if expected == actual else "changed") if checkable else "unverified"
                revision_failed = not checkable or expected != actual
            else:
                plan["compilation"] = {"status": "skipped"}
                plan["citations_and_numbering"] = "unverified"
            plan["source_unchanged"] = snapshot(root, safe_files(root)) == original_hash
            revision_failed |= not plan["source_unchanged"]
            write_json(stage / "revision_report.json", plan)
            if args.mode == "rewrite":
                shutil.rmtree(project)
                (stage / "baseline.pdf").unlink(missing_ok=True)
                return revision_failed

    review["findings"].sort(key=lambda f: (f["priority"], f["location"]["file"], f["location"]["end"], f["id"]))
    for finding in review["findings"]:
        if finding["anchor"] in original_locations:
            finding["location"]["original"] = original_locations[finding["anchor"]]
    if args.section_comments:
        groups = groups_for(units, review["findings"], review["milestones"])
        word = source.suffix.lower() == ".docx"
        target = stage / ("annotated.docx" if word else "annotated_original.pdf")
        if groups:
            writer = word_sections if word else pdf_sections
            if not writer(source, target, groups):
                raise ValueError("The output failed native comment verification.")
        else:
            shutil.copyfile(source, target)
        if digest(source) != original_hash:
            raise ValueError("The input changed during review. Run the review again.")
        logging.info("Added review comments to %d section(s)", len(groups))
        return False
    profile.update({
        "schema_version": 1, "anchors": [
            {**asdict(a), **({"original": original_locations[a.id]} if a.id in original_locations else {})}
            for a in anchors
        ], "selected_anchors": [a.id for a in selected], "venue": args.venue,
        "evidence_inventory": {**context, "materials": [
            {key: value for key, value in item.items() if key != "text"} for item in context["materials"]
        ]},
    })
    review.update({"schema_version": 1, "backend": backend.kind, "warnings": warnings})
    validation = {
        "main_document": main.as_posix(), "engine": engine, "compilation": {},
        "model_calls": backend.calls, "cache_hits": backend.hits,
        "warnings": warnings, "imported_text_rendition": imported,
    }
    timeout = float(config.get("compile_timeout", 120))
    records = {}
    if not args.no_compile:
        logging.info("Compiling the original baseline")
        validation["compilation"]["baseline"], records["baseline"] = compile_project(project, main, stage, "baseline", engine, timeout)
    placements, restored = annotate(project, main, review["findings"], engine)
    validation.update({"placements": placements, "source_roundtrip": restored})
    for name in ("annotated", "clean"):
        if not args.no_compile:
            logging.info("Compiling %s manuscript", name)
            validation["compilation"][name], records[name] = compile_project(project, main, stage, name, engine, timeout, clean=name == "clean")
    passed = lambda name: validation["compilation"].get(name, {}).get("status") == "passed"
    validation["numbering_and_citations"] = {
        name: {
            "status": "matched" if records[name] == records["baseline"] else "changed",
            "baseline_label_count": len(records["baseline"]["labels"]),
            "output_label_count": len(records[name]["labels"]),
            "baseline_citation_record_count": len(records["baseline"]["citations"]),
            "output_citation_record_count": len(records[name]["citations"]),
        } if passed(name) and passed("baseline") else {"status": "unverified"}
        for name in ("annotated", "clean")
    }
    validation["pdf_text"] = (
        inspect_pdfs(stage, review["findings"]) if all(passed(name) for name in ("baseline", "clean", "annotated"))
        else {"status": "unverified", "reason": "All three PDF builds are required."}
    )
    validation["source_unchanged"] = digest(source) == original_hash if imported else snapshot(root, safe_files(root)) == original_hash
    validation["overleaf_archive"] = {
        "zip_integrity": build_zip(project, main, stage / "overleaf_project.zip"),
        "hosted_compilation": "unverified",
    }
    if args.no_compile:
        validation["compilation"] = {name: {"status": "skipped"} for name in ("baseline", "annotated", "clean")}
    if imported:
        validation["native_annotations"] = annotate_original(source, stage, review["findings"])
    failed = (
        revision_failed or not validation["source_unchanged"] or not all(restored.values())
        or (imported and not validation["native_annotations"]["verified_ids"])
        or validation["pdf_text"]["status"] == "changed"
        or not validation["overleaf_archive"]["zip_integrity"]
        or (not args.no_compile and not all(passed(name) for name in ("baseline", "annotated", "clean")))
        or any(check["status"] == "changed" for check in validation["numbering_and_citations"].values())
    )
    validation["status"] = "failed" if failed else "passed"
    write_json(stage / "paper_profile.json", profile)
    write_json(stage / "review.json", review)
    write_summary(stage / "review_summary.md", profile, review, warnings)
    write_json(stage / "validation_report.json", validation)
    return failed
