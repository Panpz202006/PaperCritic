import hashlib
import shutil


def safe_files(root):
    for path in sorted(root.rglob("*")):
        if set(path.relative_to(root).parts) & {".git", ".hg", ".svn", "__pycache__"}:
            continue
        if path.is_symlink():
            raise ValueError(f"Project contains a symbolic link: {path.relative_to(root)}")
        if path.is_file():
            yield path


def digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest() if hasattr(hashlib, "file_digest") else hashlib.sha256(handle.read()).hexdigest()


def copy_project(root, target, files):
    for source in files:
        out = target / source.relative_to(root)
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, out)
