# Запуск anime-dlp Desktop (GTK4) на Windows через MSYS2

Инструкция для запуска графического клиента `anime-dlp-desktop` (GTK4 + libadwaita + libmpv) на Windows из исходного кода.
> Если нужен только консольный интерфейс (CLI) без MSYS2 — смотрите инструкцию в [`anime-dlp/core`](https://github.com/anime-dlp/core/blob/main/docs/WINDOWS.md).

## 1. Установите и обновите MSYS2

1. Скачайте и установите [MSYS2](https://www.msys2.org/) в `C:\msys64`.
2. В терминале **MSYS2 MSYS** обновите пакеты (повторите при необходимости):
   ```bash
   pacman -Syu
   ```

## 2. Откройте терминал **MSYS2 MinGW64** и установите зависимости

```bash
pacman -S git \
          mingw-w64-x86_64-python \
          mingw-w64-x86_64-python-pip \
          mingw-w64-x86_64-python-gobject \
          mingw-w64-x86_64-gtk4 \
          mingw-w64-x86_64-libadwaita \
          mingw-w64-x86_64-gsettings-desktop-schemas \
          mingw-w64-x86_64-adwaita-icon-theme \
          mingw-w64-x86_64-hicolor-icon-theme \
          mingw-w64-x86_64-mpv \
          mingw-w64-x86_64-ffmpeg
```

## 3. Клонируйте и установите `anime-dlp-desktop`

```bash
git clone https://github.com/anime-dlp/anime-dlp-desktop.git
cd anime-dlp-desktop
CORE_TAG="$(tr -d '[:space:]' < core-version.txt)"
python -m pip install --no-build-isolation --break-system-packages "git+https://github.com/anime-dlp/core.git@${CORE_TAG}"
python -m pip install --no-deps --no-build-isolation --break-system-packages .
```

## 4. Запустите

```bash
anime-dlp-desktop
```

## Быстрый ярлык `.bat`

Создайте `anime-dlp-desktop.bat` на рабочем столе:

```bat
@echo off
C:\msys64\usr\bin\bash.exe -lc "anime-dlp-desktop"
```
