#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

if [[ "$(uname -s)" != Darwin ]]; then
    echo "Build the app on macOS." >&2
    exit 1
fi

uv python install --no-bin 3.12
python="$(uv python find --managed-python --no-project 3.12)"
runtime="$(cd "$(dirname "$python")/.." && pwd -P)"

mkdir -p dist
stage="$(mktemp -d "$PWD/dist/.papercritic-build.XXXXXXXX")"
trap 'rm -rf "$stage"' EXIT
app="$stage/PaperCritic.app"
resources="$app/Contents/Resources"
mkdir -p "$app/Contents/MacOS" "$resources/packages"

cp macos/Info.plist "$app/Contents/Info.plist"
cp macos/run_review.py configs/profiles/openai.yaml LICENSE "$resources/"
cp -R "$runtime" "$resources/Python"
UV_PROJECT_ENVIRONMENT="$stage/env" uv sync --quiet --locked --extra pdf --no-dev --no-install-project --python "$python"
site_packages="$("$stage/env/bin/python" -c 'import sysconfig; print(sysconfig.get_path("purelib"))')"
cp -R "$site_packages/." "$resources/packages/"
uv build --quiet --wheel --out-dir "$stage"
"$python" -m zipfile --extract "$stage"/*.whl "$resources/packages"

swiftc -O -parse-as-library \
    -module-cache-path "$stage/swift-cache" \
    -target "$(uname -m)-apple-macos13.0" \
    macos/ReviewRunner.swift macos/PaperCriticApp.swift \
    -o "$app/Contents/MacOS/PaperCritic"

codesign --force --deep --sign - "$app"
codesign --verify --deep --strict "$app"

if [[ -e dist/PaperCritic.app ]]; then
    mv dist/PaperCritic.app "$stage/previous.app"
fi
mv "$app" dist/PaperCritic.app
printf '%s\n' "$PWD/dist/PaperCritic.app"
