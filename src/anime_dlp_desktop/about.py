"""Сведения о приложении anime-dlp-desktop (GTK4 + libadwaita + libmpv)."""

from anime_dlp import __version__ as CORE_VERSION
from anime_dlp import about as core_about
from anime_dlp_desktop import __version__

APP_NAME = "Anime Downloader"
APP_ID = "io.github.alttux.AnimeDlp"
VERSION = __version__
APP_TITLE = f"Anime Downloader v{VERSION}"
SUMMARY = "Desktop-клиент для просмотра и скачивания аниме с плеера Kodik (GTK4 + libadwaita)"
DEVELOPER = "alttux"

WEBSITE = "https://github.com/anime-dlp/anime-dlp-desktop"
ISSUE_URL = f"{WEBSITE}/issues"

LICENSE_NAME = "MIT"
LICENSE_URL = f"{WEBSITE}/blob/main/LICENSE.txt"

LIBRARIES: list[tuple[str, str, str]] = [
    (
        f"anime-dlp core ({CORE_VERSION})",
        "https://github.com/anime-dlp/core",
        "ядро поиска, каталога, скачивания и истории просмотра",
    ),
    *core_about.LIBRARIES,
    (
        "PyGObject + GTK4/libadwaita",
        "https://pygobject.gnome.org/",
        "графический интерфейс на Linux, macOS и Windows",
    ),
    (
        "libmpv",
        "https://mpv.io/",
        "встроенный видеоплеер с аппаратным ускорением",
    ),
]
