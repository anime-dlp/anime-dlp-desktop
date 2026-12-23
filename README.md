<div align="center">

# 🖥️ anime-dlp Desktop (GTK4)

**Графический клиент anime-dlp на GTK4 + libadwaita + libmpv для Linux, macOS и Windows**

[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE.txt)
[![GTK4](https://img.shields.io/badge/UI-GTK4%20%2B%20libadwaita-4A86CF.svg)](https://gtk.org/)
[![libmpv](https://img.shields.io/badge/Player-libmpv-purple.svg)](https://mpv.io/)

Построен на базе общего Python-ядра **[anime-dlp/core](https://github.com/anime-dlp/core)**.

</div>

---

## 🧩 Экосистема anime-dlp

| Репозиторий | Назначение |
|-------------|------------|
| **[anime-dlp/core](https://github.com/anime-dlp/core)** | Общее Python-ядро (`anime_dlp.core`) и CLI (`anime-dlp`) |
| **[anime-dlp/anime-dlp-desktop](https://github.com/anime-dlp/anime-dlp-desktop)** *(этот репозиторий)* | Desktop GUI на **GTK4 + libadwaita + libmpv** (Flatpak + macOS `.dmg` + Windows `.exe` установщик) |
| **[anime-dlp/anime-dlp-apple](https://github.com/anime-dlp/anime-dlp-apple)** | Нативный Apple GUI на **SwiftUI (Liquid Glass) + AVKit** для macOS, iOS и iPadOS |
| **[anime-dlp/homebrew-tap](https://github.com/anime-dlp/homebrew-tap)** | Официальный Homebrew tap (`brew tap anime-dlp/tap`) |

---

## ✨ Возможности

- 🗂️ **Четыре раздела**: «Главное» (каталог по рейтингу Shikimori с бесконечной прокруткой), «Категории» (19 жанров с обложками), «Избранное» (с группировкой по статусу просмотра) и «Поиск» с живыми подсказками
- ▶️ **Встроенный онлайн-плеер на `libmpv` + `Gtk.GLArea`** с аппаратным ускорением, выбором качества, пропуском опенинга, запоминанием позиции и автоотметкой просмотренных серий
- ⚡ **Многопоточное скачивание** серий или всего сезона с докачкой и поддержкой HLS (`ffmpeg`)
- 🎨 **Темы и палитры**: светлая/тёмная/системная тема + цветовые схемы (Gruvbox, Catppuccin, Monokai, Tokyo Night и др.)
- 💾 **Резервное копирование** настроек, избранного, истории просмотра и токена в JSON

<p align="center">
  <img src="docs/screenshots/screenshot_1.png" width="49%" alt="Главное" />
  <img src="docs/screenshots/screenshot_2.png" width="49%" alt="Категории" />
  <img src="docs/screenshots/screenshot_3.png" width="49%" alt="Избранное" />
  <img src="docs/screenshots/screenshot_7.png" width="49%" alt="Страница аниме" />
</p>

---

## 🚀 Установка

### Linux (Flatpak)

Самый простой способ для Linux: Python, GTK4, libadwaita, **libmpv** и **ffmpeg** уже включены в пакет.

Скачайте `anime-dlp-desktop-*.flatpak` со страницы [Releases](https://github.com/anime-dlp/anime-dlp-desktop/releases) и установите:

```bash
flatpak install --user anime-dlp-desktop-*.flatpak
flatpak run io.github.alttux.AnimeDlp
```

Локальная сборка Flatpak из исходников:

```bash
./packaging/flatpak/build.sh
# или с локальным соседним репозиторием core:
./packaging/flatpak/build.sh --local-core ../core
```

### macOS (DMG и Homebrew)

Автономный **`AnimeDlp-Desktop-macOS-*-arm64.dmg`** (содержит Python, GTK4, libadwaita, `libmpv` и `ffmpeg`) собирается автоматически в CI на каждый релиз:

- **Через Homebrew**:
  ```bash
  brew tap anime-dlp/tap
  brew trust anime-dlp/tap
  brew install --cask --no-quarantine anime-dlp/tap/anime-dlp-desktop
  ```
- **Через `.dmg`**: скачайте со страницы [Releases](https://github.com/anime-dlp/anime-dlp-desktop/releases) и перетащите `AnimeDlpDesktop.app` в `Applications`.

> 💡 Для macOS также доступно нативное SwiftUI-приложение с Liquid Glass и AVKit — см. **[anime-dlp/anime-dlp-apple](https://github.com/anime-dlp/anime-dlp-apple)**.

Локальная сборка автономного macOS `.app` и `.dmg`:

```bash
brew install python@3.14 gtk4 libadwaita pygobject3 adwaita-icon-theme hicolor-icon-theme gobject-introspection librsvg mpv ffmpeg create-dmg
./packaging/macos/build_macos.sh
./packaging/macos/build_dmg.sh dist/AnimeDlpDesktop.app AnimeDlpDesktop dist/AnimeDlp-Desktop-macOS-arm64.dmg
```

### Windows (установщик `.exe`)

Автономный установщик **`AnimeDlp-Desktop-Windows-*-x64-Setup.exe`** (включает Python, GTK4, libadwaita, **`libmpv`** и **`ffmpeg`** — ничего дополнительно устанавливать не нужно) собирается автоматически в CI на каждый релиз:

1. Скачайте `AnimeDlp-Desktop-Windows-*-x64-Setup.exe` со страницы [Releases](https://github.com/anime-dlp/anime-dlp-desktop/releases).
2. Запустите установщик — по умолчанию приложение ставится для текущего пользователя без прав администратора (при желании можно выбрать установку для всех пользователей).
3. Запустите **Anime Downloader** из меню «Пуск» или с рабочего стола.

Инструкция по локальной сборке Windows-установщика через MSYS2 MinGW (UCRT64) и Inno Setup — в [docs/WINDOWS.md](docs/WINDOWS.md).

---

## 💻 Локальная разработка (отдельно и вместе с `core`)

Установите системные пакеты GTK4, libadwaita, PyGObject и libmpv (на Arch: `gtk4 libadwaita python-gobject mpv ffmpeg`; на macOS: через Homebrew).

Рекомендуемая структура каталогов:

```text
anime-dlp-org/
├── core/                 # https://github.com/anime-dlp/core
└── anime-dlp-desktop/    # этот репозиторий
```

Запустите скрипт настройки:

```bash
./scripts/dev_setup.sh
source .venv/bin/activate
anime-dlp-desktop
```

Скрипт `./scripts/dev_setup.sh` автоматически находит соседний `../core` (или путь из `ANIME_DLP_CORE_PATH`) и устанавливает его в **editable-режиме** (`pip install -e ../core`), поэтому любые правки в коде ядра применяются немедленно! Если `../core` рядом нет, скачивается релиз ядра из `core-version.txt`.

### Обновление зафиксированной версии `core` для CI/Flatpak

```bash
python3 scripts/sync_core_version.py v1.0.36
```

### Юнит-тесты

```bash
source .venv/bin/activate
python -m unittest discover -s tests -v
```

---

## 📄 Лицензия

Проект распространяется под лицензией [MIT](LICENSE.txt).
