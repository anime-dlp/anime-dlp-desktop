#!/usr/bin/env bash
# Собирает Flatpak-пакет anime-dlp-desktop и кладёт готовый .flatpak в dist/.
#
# Использование:
#   ./packaging/flatpak/build.sh                    # берёт core по тегу из манифеста (или ../core, если задан --local-core)
#   ./packaging/flatpak/build.sh --local-core ../core
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
APP_ID="io.github.alttux.AnimeDlp"
BASE_MANIFEST="$SCRIPT_DIR/$APP_ID.yml"
MANIFEST="$BASE_MANIFEST"
OUT_FILE="$REPO_ROOT/dist/anime-dlp-desktop.flatpak"
LOCAL_CORE=""

while [ "$#" -gt 0 ]; do
    case "$1" in
        --local-core)
            LOCAL_CORE="$(cd "${2:?Укажите путь к локальному core}" && pwd)"
            shift 2
            ;;
        *)
            echo "Неизвестный аргумент: $1" >&2
            exit 1
            ;;
    esac
done

cd "$SCRIPT_DIR"
mkdir -p "$REPO_ROOT/dist"

for cmd in flatpak flatpak-builder; do
    if ! command -v "$cmd" >/dev/null 2>&1; then
        echo "Ошибка: не найдена команда '$cmd'. Установите flatpak и flatpak-builder." >&2
        exit 1
    fi
done

if [ -n "$LOCAL_CORE" ]; then
    echo "==> Использую локальный core из $LOCAL_CORE"
    MANIFEST="$SCRIPT_DIR/$APP_ID.local.yml"
    python3 - "$BASE_MANIFEST" "$MANIFEST" "$LOCAL_CORE" <<'PYEOF'
import re, sys
from pathlib import Path

src = Path(sys.argv[1]).read_text(encoding="utf-8")
local_core = sys.argv[3]
pattern = re.compile(
    r"(- name: anime-dlp-core\n.*?sources:\n)(?:\s*#.*\n)*\s*- type: git\n\s*url: [^\n]+\n\s*tag: [^\n]+(?:\n\s*commit: [^\n]+)?",
    re.DOTALL,
)
replacement = (
    r"\1"
    f"      - type: dir\n"
    f"        path: {local_core}\n"
    f"        skip:\n"
    f"          - .git\n"
    f"          - .venv\n"
    f"          - build\n"
    f"          - dist"
)
out, count = pattern.subn(replacement, src, count=1)
if count != 1:
    sys.exit("Не удалось подставить локальный core в Flatpak-манифест")
Path(sys.argv[2]).write_text(out, encoding="utf-8")
PYEOF
    trap 'rm -f "$MANIFEST"' EXIT
fi

echo "==> Проверка remote flathub"
flatpak remote-add --if-not-exists --user flathub https://dl.flathub.org/repo/flathub.flatpakrepo

echo "==> Проверка рантайма и SDK"
flatpak install --user --noninteractive flathub \
    org.gnome.Platform//49 org.gnome.Sdk//49

echo "==> Сборка и установка пакета"
flatpak-builder --force-clean --user --install --repo=repo build-dir "$MANIFEST"

echo "==> Упаковка в один .flatpak файл"
flatpak build-bundle repo "$OUT_FILE" "$APP_ID"

echo "==> Готово: $OUT_FILE"
