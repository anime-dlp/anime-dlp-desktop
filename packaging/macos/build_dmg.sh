#!/usr/bin/env bash
# Создаёт .dmg-установщик для AnimeDlpDesktop.app.
set -euo pipefail

APP_PATH="${1:?Укажите путь к AnimeDlpDesktop.app}"
VOL_NAME="${2:-AnimeDlpDesktop}"
DMG_PATH="${3:-dist/AnimeDlp-Desktop-macOS-arm64.dmg}"

mkdir -p "$(dirname "$DMG_PATH")"
rm -f "$DMG_PATH"

if command -v create-dmg >/dev/null 2>&1; then
    create-dmg \
        --volname "$VOL_NAME" \
        --window-size 600 400 \
        --icon-size 100 \
        --icon "$(basename "$APP_PATH")" 150 190 \
        --app-drop-link 450 190 \
        "$DMG_PATH" \
        "$APP_PATH" || true
fi

if [ ! -f "$DMG_PATH" ]; then
    DMG_STAGING="$(mktemp -d)"
    trap 'rm -rf "$DMG_STAGING"' EXIT
    cp -R "$APP_PATH" "$DMG_STAGING/"
    ln -s /Applications "$DMG_STAGING/Applications"
    hdiutil create \
        -volname "$VOL_NAME" \
        -srcfolder "$DMG_STAGING" \
        -ov \
        -format UDZO \
        "$DMG_PATH"
fi

echo "==> DMG готов: $DMG_PATH"
