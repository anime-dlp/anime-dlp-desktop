import argparse
import sys
from pathlib import Path

from anime_dlp.config import DOWNLOAD_DIR
from anime_dlp.logger import ConsoleLogger
from anime_dlp_desktop import __version__, run_gui


def _run_self_test() -> int:
    """Проверяет работоспособность окружения/бандла без открытия GUI-окна."""
    import gi

    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    from gi.repository import Adw, Gtk  # noqa: F401

    from anime_dlp import __version__ as core_version
    from anime_dlp.core import GENRES, get_genre_poster
    from anime_dlp_desktop.gtk import mpv_backend

    posters_ok = sum(1 for g in GENRES if len(get_genre_poster(g)) > 1000)
    if posters_ok != len(GENRES):
        raise RuntimeError(f"Expected {len(GENRES)} genre posters, got {posters_ok}")

    libmpv = mpv_backend.load_libmpv()
    if libmpv is None:
        raise RuntimeError(mpv_backend.unavailable_reason() or "libmpv failed to load")

    print(
        f"SELF_TEST_OK desktop={__version__} core={core_version} "
        f"genres={len(GENRES)} posters={posters_ok} libmpv=ok"
    )
    return 0


def main() -> None:
    sys.stdin.reconfigure(encoding="utf-8", errors="replace")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="Anime Downloader Desktop (GTK4)")
    parser.add_argument(
        "-V",
        "--version",
        action="version",
        version=f"anime-dlp-desktop {__version__}",
    )
    parser.add_argument(
        "-d", "--dir", default=None, help="Директория для скачивания"
    )
    parser.add_argument(
        "--logging",
        action="store_true",
        help="Сохранять вывод в anime-dlp.log внутри директории загрузки",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Проверить GTK4, libadwaita, libmpv и ядро anime-dlp и выйти",
    )
    args = parser.parse_args()

    if args.self_test:
        sys.exit(_run_self_test())

    download_dir = Path(args.dir) if args.dir else DOWNLOAD_DIR
    download_dir.mkdir(parents=True, exist_ok=True)

    if args.logging:
        log_path = download_dir / "anime-dlp.log"
        with ConsoleLogger(log_path):
            sys.exit(run_gui(download_dir))
    else:
        sys.exit(run_gui(download_dir))


if __name__ == "__main__":
    main()
