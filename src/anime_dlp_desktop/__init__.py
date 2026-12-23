from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

try:
    __version__ = version("anime-dlp-desktop")
except PackageNotFoundError:
    __version__ = "0.0.0+unknown"


def run_gui(download_dir: Path) -> int:
    from anime_dlp_desktop.gtk.app import run_gui as _run_gui

    return _run_gui(download_dir)


__all__ = ["__version__", "run_gui"]
