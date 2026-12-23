# anime-dlp-desktop — Архитектура и инструкции

Desktop-клиент **anime-dlp** на базе **GTK4 + libadwaita + libmpv**, использующий ядро `anime-dlp` из репозитория [`anime-dlp/core`](https://github.com/anime-dlp/core).

## Структура
```
anime-dlp-desktop/
├── src/anime_dlp_desktop/
│   ├── __init__.py          # __version__, run_gui
│   ├── main.py              # CLI точка входа (-d, --logging, -V, --self-test)
│   ├── about.py             # Сведения о приложении (+ библиотеки из core, GTK4, libmpv)
│   ├── desktop.py           # «Показать в папке» средствами ОС
│   ├── assets/icons/        # Иконки приложения (SVG/PNG)
│   └── gtk/                 # Все экраны и виджеты GTK4/libadwaita + mpv_backend.py
├── packaging/
│   ├── flatpak/             # io.github.alttux.AnimeDlp.yml, python3-deps.json, build.sh
│   ├── linux/               # .desktop, .metainfo.xml, .svg иконка
│   ├── macos/               # bundle_gtk_macos.py, build_macos.sh, build_dmg.sh, make_icns.sh
│   └── windows/             # launcher.c, bundle_gtk_windows.py, build_windows.sh, installer.iss
├── scripts/
│   ├── dev_setup.sh         # Настройка .venv с автоматическим editable ../core
│   ├── bump_version.py      # Инкремент версии в pyproject.toml + metainfo.xml (CI)
│   └── sync_core_version.py # Синхронизация тега core в core-version.txt и Flatpak-манифесте
├── core-version.txt         # Зафиксированный релизный тег anime-dlp/core для CI
└── tests/                   # GTK4 unit-тесты (python -m unittest discover -s tests)
```

## Правила разработки
- Вся бизнес-логика (Kodik API, скачивание, избранное, история, настройки, обложки жанров, `prefetch`, `refresh`, `formatting`) живёт в `anime-dlp/core` и импортируется из `anime_dlp.core`.
- При локальной разработке держите `../core` рядом и пользуйтесь `./scripts/dev_setup.sh`.
- Версию в `pyproject.toml` и `metainfo.xml` вручную не бампать — это делает `.github/workflows/release.yml`.
