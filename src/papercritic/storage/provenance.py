from ..utils.files import digest


def snapshot(source, files):
    return {p.relative_to(source).as_posix(): digest(p) for p in files}
