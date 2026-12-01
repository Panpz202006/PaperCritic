# Contributing

Run `scripts/setup.sh` from the repository root, then run `uv run --locked --extra pdf python -m unittest discover -v`. Install a TeX distribution with latexmk to enable compilation tests. See [the extension guide](docs/extension_guide.md) for the package boundaries.

Keep tests deterministic and use synthetic manuscripts. Include regression coverage when changing annotation, evidence validation, or caching. Update `uv.lock` after dependency changes and keep private data in the ignored workspace.
