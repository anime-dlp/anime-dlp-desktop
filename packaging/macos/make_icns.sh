#!/usr/bin/env bash
# Генерирует AnimeDlpDesktop.icns из PNG-иконки пакета.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
SRC_PNG="${1:-$REPO_ROOT/src/anime_dlp_desktop/assets/icons/io.github.alttux.AnimeDlp.png}"
OUT_ICNS="${2:-$SCRIPT_DIR/AnimeDlpDesktop.icns}"

if [ ! -f "$SRC_PNG" ]; then
    echo "error: source icon not found: $SRC_PNG" >&2
    exit 1
fi

TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT
ICONSET="$TMP_DIR/AnimeDlpDesktop.iconset"
mkdir -p "$ICONSET"

for sz in 16 32 128 256 512; do
    sips -z "$sz" "$sz" "$SRC_PNG" --out "$ICONSET/icon_${sz}x${sz}.png" >/dev/null
    sz2=$((sz * 2))
    sips -z "$sz2" "$sz2" "$SRC_PNG" --out "$ICONSET/icon_${sz}x${sz}@2x.png" >/dev/null
done

iconutil -c icns "$ICONSET" -o "$OUT_ICNS"
echo "==> Generated $OUT_ICNS"
