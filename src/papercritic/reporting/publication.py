import shutil


PROJECTS = {"annotated_manuscript", "revised_manuscript"}

ARTIFACTS = (
    "annotated_manuscript", "annotated.pdf", "clean.pdf", "annotated.log", "clean.log",
    "baseline.log", "paper_profile.json", "review.json", "review_summary.md",
    "overleaf_project.zip", "validation_report.json", "annotated.docx",
    "annotated_original.pdf", "revised_manuscript", "revised.pdf", "revised.log", "revision_report.json",
)


def publish(stage, out):
    for name in ARTIFACTS:
        old = out / name
        if old.is_symlink() or (old.exists() and old.is_dir() != (name in PROJECTS)):
            raise ValueError(f"Unexpected existing output: {old}")
    for name in ARTIFACTS:
        old, new = out / name, stage / name
        if old.is_dir():
            shutil.rmtree(old)
        if new.exists():
            new.replace(old)
        elif old.is_file():
            old.unlink()
