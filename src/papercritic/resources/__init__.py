from importlib.resources import files


def read_resource(group, name):
    return files(__package__).joinpath(group, name).read_text(encoding="utf-8")
