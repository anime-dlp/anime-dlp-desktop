# anime-dlp Desktop для Windows (установщик и сборка из исходников)

## Установка для пользователей (рекомендуется)

Для Windows 10 и Windows 11 (x64) доступен готовый автономный установщик — **никакие дополнительные зависимости (MSYS2, Python, GTK4, libmpv, ffmpeg) устанавливать не нужно**.

1. Скачайте `AnimeDlp-Desktop-Windows-*-x64-Setup.exe` со страницы [Releases](https://github.com/anime-dlp/anime-dlp-desktop/releases).
2. Запустите установщик:
   - по умолчанию установка выполняется в `%LOCALAPPDATA%\Programs\Anime Downloader` **без прав администратора**;
   - при желании можно переключить режим на «Для всех пользователей» (`Program Files`).
3. Запускайте **Anime Downloader** через меню «Пуск» или ярлык на рабочем столе.

Удаление выполняется стандартно через **«Параметры → Приложения → Установленные приложения»**; пользовательские настройки, избранное и история просмотра сохраняются при обновлении поверх старой версии.

> Если нужен только консольный интерфейс (CLI) — смотрите инструкцию в [`anime-dlp/core`](https://github.com/anime-dlp/core/blob/main/docs/WINDOWS.md).

---

## Локальная сборка автономного бандла и установщика (MSYS2 UCRT64 + Inno Setup)

### 1. Установите инструменты сборки

1. Установите [MSYS2](https://www.msys2.org/) (например, в `C:\msys64`).
2. Установите [Inno Setup 6](https://jrsoftware.org/isinfo.php) (нужен `ISCC.exe`).
3. Откройте терминал **MSYS2 UCRT64**, обновите пакеты (`pacman -Syu`) и установите зависимости:

```bash
pacman -S --needed \
  git \
  mingw-w64-ucrt-x86_64-gcc \
  mingw-w64-ucrt-x86_64-binutils \
  mingw-w64-ucrt-x86_64-python \
  mingw-w64-ucrt-x86_64-python-pip \
  mingw-w64-ucrt-x86_64-python-setuptools \
  mingw-w64-ucrt-x86_64-python-wheel \
  mingw-w64-ucrt-x86_64-python-pillow \
  mingw-w64-ucrt-x86_64-python-gobject \
  mingw-w64-ucrt-x86_64-python-cairo \
  mingw-w64-ucrt-x86_64-gtk4 \
  mingw-w64-ucrt-x86_64-libadwaita \
  mingw-w64-ucrt-x86_64-gsettings-desktop-schemas \
  mingw-w64-ucrt-x86_64-adwaita-icon-theme \
  mingw-w64-ucrt-x86_64-hicolor-icon-theme \
  mingw-w64-ucrt-x86_64-librsvg \
  mingw-w64-ucrt-x86_64-mpv \
  mingw-w64-ucrt-x86_64-ffmpeg
```

### 2. Соберите автономный бандл и прогоните `--self-test`

В терминале **MSYS2 UCRT64** из корня репозитория:

```bash
./packaging/windows/build_windows.sh
```

Скрипт:
- скомпилирует нативный GUI-лаунчер `dist/AnimeDlpDesktop/bin/AnimeDlpDesktop.exe` и CLI-утилиту `anime-dlp-desktop-cli.exe`;
- упакует Python, `anime-dlp` (core), `anime-dlp-desktop`, GTK4, libadwaita, `libmpv-2.dll`, `ffmpeg.exe`, иконки, схемы, русскую локализацию и все транзитивные MinGW DLL;
- запустит изолированный `--self-test` с очищенным `PATH` (без MSYS2).

### 3. Соберите установщик Inno Setup

В PowerShell из корня репозитория:

```powershell
$version = (Select-String -Path pyproject.toml -Pattern '^version\s*=\s*"([^"]+)"').Matches[0].Groups[1].Value
& "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" `
  "/DMyAppVersion=$version" `
  "/DSourceDir=$PWD\dist\AnimeDlpDesktop" `
  "/DOutputDir=$PWD\dist" `
  "/DOutputBaseFilename=AnimeDlp-Desktop-Windows-$version-x64-Setup" `
  "/DIconFile=$PWD\build\windows\AnimeDlpDesktop.ico" `
  "$PWD\packaging\windows\installer.iss"
```

Готовый установщик появится в `dist\AnimeDlp-Desktop-Windows-<version>-x64-Setup.exe`.
