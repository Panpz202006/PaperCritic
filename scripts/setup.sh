#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")/.."
uv sync --locked --extra pdf
mkdir -p workspace/inputs workspace/outputs workspace/cache workspace/logs
