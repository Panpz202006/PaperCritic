# PaperCritic for macOS

Open **PaperCritic.app** in Finder. Drop a manuscript into the window or choose a LaTeX project, main `.tex` file, PDF, or Word document. Click **Review**. You can open the summary and annotated files directly from the results. Each run gets a separate folder under Documents → PaperCritic Reviews by default. Use **Review Options** to change the output location.

The app starts in offline screening mode. To use a local model, choose a configured JSON or YAML file under **Review Options**. For a loopback server, start it separately and update `configs/profiles/local.yaml` with the model it serves. The app does not pass permission for external model calls.

Python, PaperCritic, and PDF/Word dependencies are bundled. For PDF compilation, install MacTeX or BasicTeX with `latexmk`. The app looks in the standard MacTeX and Homebrew locations. With TeX unavailable, it still produces a review summary, structured findings, annotated source and, for PDF or Word inputs, a native annotated copy.

## Build

On macOS 13 or newer, install Xcode Command Line Tools and `uv`, then run the following from the repository root.

```sh
scripts/build_macos_app.sh
```

The build creates `dist/PaperCritic.app` for the current Mac architecture. It uses locked Python dependencies and an ad-hoc signature for local use. Distributing the app to other Macs may require Developer ID signing and notarization.

Run the bundled executable’s smoke test to exercise the installed app runtime from the repository root.

```sh
dist/PaperCritic.app/Contents/MacOS/PaperCritic --smoke-test \
  "$PWD/examples/latex/sample" "$PWD/workspace/outputs/macos-smoke"
```
