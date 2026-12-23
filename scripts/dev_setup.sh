#!/usr/bin/env bash
# Настройка окружения для локальной разработки anime-dlp-desktop.
# Автоматически подключает соседний ../core (или $ANIME_DLP_CORE_PATH) в editable-режиме (-e),
# чтобы правки в ядре применялись мгновенно без переустановки.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$REPO_ROOT"

PYTHON_BIN="${PYTHON_BIN:-}"
if [ -z "$PYTHON_BIN" ]; then
    if [ "$(uname -s)" = "Darwin" ] && command -v brew >/dev/null 2>&1; then
        BREW_PY="$(brew --prefix python3 2>/dev/null || true)/bin/python3"
        if [ -x "$BREW_PY" ]; then
            PYTHON_BIN="$BREW_PY"
        fi
    fi
fi
PYTHON_BIN="${PYTHON_BIN:-$(command -v python3)}"

echo "==> Создаю .venv (--system-site-packages) через $PYTHON_BIN"
"$PYTHON_BIN" -m venv --system-site-packages .venv

VENV_PY="$REPO_ROOT/.venv/bin/python"
"$VENV_PY" -m pip install --upgrade pip wheel setuptools

CORE_DIR="${ANIME_DLP_CORE_PATH:-$REPO_ROOT/../core}"
if [ -f "$CORE_DIR/pyproject.toml" ]; then
    echo "==> Найден локальный core в $CORE_DIR — подключаю в editable-режиме (-e)"
    if [ -f "$CORE_DIR/requirements.txt" ]; then
        "$VENV_PY" -m pip install -r "$CORE_DIR/requirements.txt"
    fi
    "$VENV_PY" -m pip install --no-deps -e "$CORE_DIR"
else
    CORE_TAG="$(tr -d '[:space:]' < "$REPO_ROOT/core-version.txt")"
    CORE_VER="${CORE_TAG#v}"
    WHEEL_URL="https://github.com/anime-dlp/core/releases/download/${CORE_TAG}/anime_dlp-${CORE_VER}-py3-none-any.whl"
    echo "==> Локальный ../core не найден — устанавливаю core ${CORE_TAG} из GitHub"
    "$VENV_PY" -m pip install "$WHEEL_URL" || \
        "$VENV_PY" -m pip install "git+https://github.com/anime-dlp/core.git@${CORE_TAG}"
fi

echo "==> Устанавливаю anime-dlp-desktop в editable-режиме (-e)"
"$VENV_PY" -m pip install --no-deps -e "$REPO_ROOT"

echo "==> Готово! Активируйте окружение: source .venv/bin/activate && anime-dlp-desktop"
