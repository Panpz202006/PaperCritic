# PaperCritic

PaperCritic is a Mac app that reviews research manuscripts, adds review comments by section, and saves an annotated copy in the original format. It leaves your original manuscript untouched.

## Use the app

1. Open **PaperCritic.app** in Finder.
2. Drop in a Word (.docx) document or text-searchable PDF.
3. Choose **Review**, **Suggest Rewrites**, or **Both**. Enter your OpenAI API key, click **Review with OpenAI**, and confirm. Open the annotated draft when it is ready.

Results go to **Documents → PaperCritic Reviews** unless you choose another folder. The app sends extracted manuscript text to the OpenAI API and uses GPT-6.2 Astra for the review. Your API key stays in memory for the app session. Word comments appear beside section headings. PDF notes appear on the first page of the detected section. A Word document without headings is reviewed as one section. PDFs without recognizable headings are grouped by page.

Review comments explain the evidence, impact, and next action. Rewrite suggestions preserve findings and flag substantive changes for author approval. Planned experiments and unfilled figure or table ideas are clearly marked in the comments.

## Build from source

On macOS 13 or newer, install Xcode Command Line Tools and `uv`, then run from the repository root:

```sh
./scripts/build_macos_app.sh
```

Open `dist/PaperCritic.app` in Finder. The app bundles Python and its dependencies. The build is signed for local use.

## Project layout

- `macos/` contains the Mac interface, and `src/papercritic/` contains the review engine and CLI.
- `configs/` contains review presets, and `examples/` contains sample manuscripts.
- `tests/` and `benchmarks/` contain automated checks and sample cases.
- `scripts/` contains build and setup commands. Local artifacts go in the ignored `dist/` and `workspace/` folders.

The CLI also supports LaTeX. Use `--mode rewrite` to create a separate revised project and revision report, or `--mode review-rewrite` to review first and reassess the edited copy. Only eligible prose edits are applied automatically. Changes to methods, claims, citations, or reported results require author review. Provide reference papers as context for evidence checks.

Run the CLI sample with `uv run --locked --extra pdf papercritic examples/pdf/sensor-drift.pdf --section-comments --out workspace/outputs/review`. Run tests with `uv run --locked --extra pdf python -m unittest discover -v`.

PaperCritic is [MIT licensed](LICENSE).
