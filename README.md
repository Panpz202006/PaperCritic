# PaperCritic

PaperCritic reviews a scientific manuscript in stages and produces color-coded comments in a separate annotated copy. LaTeX is the primary format. With a model backend, the pipeline builds a global profile and claim–evidence map, runs six specialized reviews, and asks a senior reviewer to consolidate the findings and propose experimental milestones. Each retained finding carries a stable ID, source location, verbatim evidence, priority, verification status, and revision instructions.

## macOS app

Open **PaperCritic.app** in Finder, choose or drop a manuscript, and click **Review**. The app bundles Python and runs offline screening by default. See the [Mac app guide](macos/README.md) for build instructions and local-model configuration.

## Run the sample

Requires Python 3.10+ and, for compilation, `latexmk` with a TeX distribution. Install the PDF extra for PDF input and extracted-text checks on compiled PDFs.

```sh
uv sync --locked --extra pdf
uv run --locked --extra pdf papercritic examples/latex/sample --config tests/fixtures/model.json --out workspace/outputs/demo --verbose
uv run --locked --extra pdf python -m unittest discover -v
```

Run the fixture command from the repository root. The sample deliberately uses a test split for threshold selection and makes a general claim from a single pilot. The deterministic fixture exercises the model interface on that sample. For arbitrary manuscripts, choose a model backend for scientific review. The default offline backend runs provisional rule-based screening and marks each finding as requiring further verification.

## Review a manuscript

```sh
uv run --locked --extra pdf papercritic /path/to/project/main.tex --project-root /path/to/project \
  --out /path/to/review-output --config configs/profiles/local.yaml \
  --venue 'Target conference' --section Results \
  --context guidelines=/path/to/guidelines.pdf \
  --context code=/path/to/research-code \
  --context results=/path/to/results.csv
```

- You can pass a LaTeX directory with one root document, a main `.tex` file, a `.docx`, or a text-searchable `.pdf`. Pass `--project-root` when the main file is nested and the project uses assets elsewhere in the tree.
- Repeat `--section` to restrict comments to exact section titles, matched case-insensitively. The profile still uses the full manuscript. For PDF, the section selectors are page labels such as `Page 2`.
- The other context kinds are `supplement`, `reference`, and `previous-review`. Pass a file or a directory with supported text, code, table, PDF, or DOCX files. LaTeX project bibliography files are included in model context when space permits. Code and results are reviewed as evidence. The pipeline does not run supplied research code.
- Use a dedicated output directory outside the LaTeX project. PaperCritic replaces its generated artifacts on reruns and retains validated model responses in `.cache`. Reuse the same directory to resume after a model or budget failure. Review files, source copies, and cache entries can contain confidential manuscript material.

## Configure the model and review

Pass a JSON or YAML file using `--config`. [The default YAML](configs/default.yaml) combines model settings and reviewer defaults. Profiles can inherit from other files using a relative `extends` path. The CLI uses offline defaults when config is omitted.

Copy [the local configuration](configs/profiles/local.yaml) and set the model and endpoint to match your local server. An OpenAI-compatible endpoint on literal loopback uses no external opt-in. For [a remote endpoint](configs/profiles/remote.yaml), configure the full HTTPS URL and model, set the API key using the named environment variable, and pass `--allow-external` to authorize transmission of the full manuscript and supplied evidence. Endpoint redirects are disabled. Keep model processes local when confidentiality requires it.

A trusted local adapter can also use `backend.type = "command"` and a JSON argument list such as `"command": ["python3", "/path/to/adapter.py"]`. The adapter receives a UTF-8 JSON object on stdin with `system` and `data` and returns the requested JSON object on stdout. Stage instructions describe the required fields. See [the fixture adapter](tests/fixtures/model.py) for the protocol. Use a network-free adapter when working with private manuscripts. Change `backend.cache_revision` after changing a model or an adapter implementation that the command arguments do not identify.

- `depth` is `quick`, `standard`, or `deep`, allowing up to 2, 6, or 12 findings per specialist. Set `categories` and `priorities` to restrict review; the defaults enable all six categories and P0–P2.
- `max_calls` controls fresh model calls per run. With all six categories, a full run takes eight calls. Cache hits do not count. `max_input_chars` caps each request, `max_output_tokens` caps remote or loopback completions, and `timeout` caps each model call. A request over the input cap fails explicitly. Raise the cap within your model's context capacity or reduce optional material with `max_context_chars`. A command adapter controls its own token budget.
- Add stage-specific instructions to `prompts` using `profile`, `meta`, or the category name. Responses with invented anchors, mismatched quotes, invalid priorities, or missing major experimental milestones fail validation.
- Set `engine` to `pdflatex`, `xelatex`, or `lualatex`. Use `compile_timeout` to set the build timeout or `--no-compile` to skip the builds.

Writing comments are red, mathematics blue, methodology green, experiments purple, technical orange, and scientific reasoning brown. P0 threatens a core claim, P1 calls for substantive revision, and P2 improves clarity or consistency. Verification status records the reviewer’s evidence assessment. Verbatim quote checks establish that cited text exists. Scientific conclusions still require author judgment.

## Deliverables and checks

- `annotated_manuscript/` contains the copied LaTeX project and `papercritic-review.tex`. Change `\reviewcommentstrue` to `\reviewcommentsfalse` in that helper to hide all comments. The original project is hashed before and after the run.
- `annotated.pdf` shows the notes. `clean.pdf` is compiled from the annotated source with comments disabled. Both are checked against a separate baseline build for auxiliary label numbers and citation records. With the PDF extra, extracted annotated IDs and clean text and pagination are also checked.
- `paper_profile.json` contains the manuscript units, selected anchor IDs, scientific profile, evidence inventory, and linked claims. `review.json` contains findings, locations, reviewer status, and experimental milestones. `review_summary.md` lays out the prioritized revision strategy.
- `overleaf_project.zip` is tested as a ZIP. Import it into Overleaf, choose the main document listed in `validation_report.json`, and select the corresponding compiler. Compatibility with the hosted TeX distribution remains a separate check.
- `validation_report.json` records compilation and citation diagnostics, source restoration hashes, annotation placement, output consistency, and unavailable evidence. Exit 0 means enabled checks passed; exit 1 means the workflow could not finish; exit 2 means deliverables were written with a compilation or validation failure. Failed build transcripts are retained.
- Word input also produces `annotated.docx` with inline color-coded notes. PDF input also produces `annotated_original.pdf` with colored page notes containing the extracted block locator. Their LaTeX project and compiled PDF outputs are text renditions.

The LaTeX parser locates paragraph breaks, standalone literal includes, sections, and balanced environments. TeX macro expansion, dynamic includes, inline section headings with nested commands, and complex custom constructs can reduce coverage. Floats can move relative to their source position when laid out. Auxiliary checks cover recorded labels and figure/table list entries. They cannot check every unlabelled equation or generated reference. Word and PDF extraction may omit equations, rasterized text, and other graphical content. PDF input requires extractable text.

Compile trusted TeX projects with their dependencies installed. Builds use temporary copies, disable shell escape, and ignore latexmk startup files. For projects requiring custom build commands or shell escape, use `--no-compile` and build in your trusted project environment. Build temporary copies and generated ZIPs include regular files in the project tree, so point `--project-root` at the manuscript project itself.

## Development

Run `scripts/setup.sh` to install the locked environment and create the ignored workspace directories. Try the [PDF](examples/pdf/sensor-drift.pdf) and [Word](examples/docx/sensor-drift.docx) samples with `--config configs/default.yaml`. Run `uv run --locked python -m scripts.run_benchmark` to check the synthetic benchmark. See [architecture](docs/architecture.md) and [contributing](CONTRIBUTING.md) for development details.
