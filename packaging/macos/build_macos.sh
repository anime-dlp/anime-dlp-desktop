#!/usr/bin/env bash
# Собирает автономный macOS dist/AnimeDlpDesktop.app (GTK4 + libadwaita + libmpv)
# и прогоняет встроенный --self-test.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
cd "$REPO_ROOT"

PYTHON_BIN="$REPO_ROOT/.venv/bin/python"
if [ ! -x "$PYTHON_BIN" ]; then
    "$REPO_ROOT/scripts/dev_setup.sh"
fi

OUT_APP="$REPO_ROOT/dist/AnimeDlpDesktop.app"
"$PYTHON_BIN" "$SCRIPT_DIR/bundle_gtk_macos.py" "$OUT_APP"

echo "==> Running --self-test on $OUT_APP..."
"$OUT_APP/Contents/MacOS/AnimeDlpDesktop" --self-test

echo "==> Created: $OUT_APP ($(du -sh "$OUT_APP" | awk '{print $1}'))"
