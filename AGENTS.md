# PaperCritic development instructions

- Run commands from the repository root. Use `uv sync --locked --extra pdf` and `uv run --locked --extra pdf python -m unittest discover -v`.
- Keep orchestration in `src/papercritic/orchestration/` and scientific checks in their owning modules. Place model prompts and annotation templates under package resources.
- Preserve source documents byte-for-byte and write generated files to a separate output directory. Use synthetic examples and fixtures for tests.
- Keep remote model access opt-in. Tests must work without provider credentials or remote calls.
- Check scientific findings against their quoted evidence. Use the verification status to express unresolved claims. Disclose limits of text extraction and compilation checks.
- Keep private manuscripts, credentials, logs, and caches outside version control. Use the ignored `workspace/` for local runs.
- Use `uv lock` after changing dependency metadata. Update the relevant documentation and tests when changing the review output or CLI contract.
