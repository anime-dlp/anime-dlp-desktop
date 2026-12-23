#!/usr/bin/env bash
# Собирает автономный Windows-бандл dist/AnimeDlpDesktop (MSYS2 UCRT64: GTK4 + libadwaita + libmpv + ffmpeg)
# и прогоняет изолированный --self-test без MSYS2 в PATH.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
cd "$REPO_ROOT"

OUT_DIR="${1:-$REPO_ROOT/dist/AnimeDlpDesktop}"
BUILD_DIR="$REPO_ROOT/build/windows"
DEPS_DIR="$BUILD_DIR/deps-site"

rm -rf "$DEPS_DIR"
mkdir -p "$DEPS_DIR"

echo "==> Staging anime-dlp core & pure-Python dependencies into $DEPS_DIR..."
if [ -n "${ANIME_DLP_CORE_PATH:-}" ] && [ -f "$ANIME_DLP_CORE_PATH/pyproject.toml" ]; then
    python -m pip install --prefer-binary --no-compile --target "$DEPS_DIR" "$ANIME_DLP_CORE_PATH"
elif [ -f "$REPO_ROOT/../core/pyproject.toml" ]; then
    python -m pip install --prefer-binary --no-compile --target "$DEPS_DIR" "$REPO_ROOT/../core"
else
    CORE_TAG="$(tr -d '[:space:]' < "$REPO_ROOT/core-version.txt")"
    CORE_VER="${CORE_TAG#v}"
    WHEEL_URL="https://github.com/anime-dlp/core/releases/download/${CORE_TAG}/anime_dlp-${CORE_VER}-py3-none-any.whl"
    python -m pip install --prefer-binary --no-compile --target "$DEPS_DIR" "$WHEEL_URL" \
        || python -m pip install --prefer-binary --no-compile --target "$DEPS_DIR" "git+https://github.com/anime-dlp/core.git@${CORE_TAG}"
fi

echo "==> Assembling standalone Windows bundle at $OUT_DIR..."
python "$SCRIPT_DIR/bundle_gtk_windows.py" "$OUT_DIR" \
    --build-dir "$BUILD_DIR" \
    --deps-site "$DEPS_DIR"

echo "==> Running isolated --self-test (clean Windows PATH without MSYS2)..."
WIN_CLI="$(cygpath -w "$OUT_DIR/bin/anime-dlp-desktop-cli.exe")"
env -i \
    SYSTEMROOT="${SYSTEMROOT:-C:\\Windows}" \
    WINDIR="${WINDIR:-C:\\Windows}" \
    TEMP="${TEMP:-C:\\Windows\\Temp}" \
    TMP="${TMP:-C:\\Windows\\Temp}" \
    USERPROFILE="${USERPROFILE:-C:\\Users\\Default}" \
    APPDATA="${APPDATA:-C:\\Users\\Default\\AppData\\Roaming}" \
    LOCALAPPDATA="${LOCALAPPDATA:-C:\\Users\\Default\\AppData\\Local}" \
    PATH="/c/Windows/System32:/c/Windows" \
    ANIME_DLP_REQUIRE_FFMPEG=1 \
    "$OUT_DIR/bin/anime-dlp-desktop-cli.exe" --self-test

echo "==> Created standalone Windows bundle: $OUT_DIR ($(du -sh "$OUT_DIR" | awk '{print $1}'))"
echo "==> CLI binary: $WIN_CLI"
