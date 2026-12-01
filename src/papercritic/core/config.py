"""Load JSON or YAML review configurations, with optional relative inheritance."""

from pathlib import Path

import yaml


def merge_config(base, override):
    merged = base.copy()
    for key, value in override.items():
        previous = merged.get(key)
        merged[key] = merge_config(previous, value) if isinstance(previous, dict) and isinstance(value, dict) else value
    return merged


def load_config(path, ancestors=()):
    path = Path(path).resolve()
    if path in ancestors:
        raise ValueError(f"Circular configuration inheritance: {path}")
    try:
        config = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ValueError(f"Invalid configuration in {path}: {exc}") from exc
    if not isinstance(config, dict):
        raise ValueError(f"Expected a configuration mapping in {path}")
    parents = config.pop("extends", [])
    if isinstance(parents, str):
        parents = [parents]
    if not isinstance(parents, list) or any(not isinstance(parent, str) for parent in parents):
        raise ValueError(f"Expected extends to name one or more configuration files in {path}")
    base = {}
    for parent in parents:
        base = merge_config(base, load_config(path.parent / parent, (*ancestors, path)))
    return merge_config(base, config)
