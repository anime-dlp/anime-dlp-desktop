import argparse
from importlib import resources
import os
import shutil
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

    # Проверяем GDK-Pixbuf + SVG loader (librsvg) в Windows-бандле (или при ANIME_DLP_TEST_SVG=1).
    svg_status = "skipped"
    if sys.platform == "win32" or os.environ.get("ANIME_DLP_TEST_SVG") == "1":
        gi.require_version("GdkPixbuf", "2.0")
        from gi.repository import GdkPixbuf

        svg_res = (
            resources.files("anime_dlp_desktop")
            / "assets"
            / "icons"
            / "io.github.alttux.AnimeDlp.svg"
        )
        with resources.as_file(svg_res) as svg_path:
            pixbuf = GdkPixbuf.Pixbuf.new_from_file(str(svg_path))
            if pixbuf is None or pixbuf.get_width() <= 0 or pixbuf.get_height() <= 0:
                raise RuntimeError(f"Failed to decode app SVG icon: {svg_path}")
        svg_status = "ok"

    libmpv = mpv_backend.load_libmpv()
    if libmpv is None:
        raise RuntimeError(mpv_backend.unavailable_reason() or "libmpv failed to load")

    ffmpeg_path = shutil.which("ffmpeg")
    if os.environ.get("ANIME_DLP_REQUIRE_FFMPEG") == "1" and not ffmpeg_path:
        raise RuntimeError("ffmpeg binary not found in PATH")

    print(
        f"SELF_TEST_OK desktop={__version__} core={core_version} "
        f"genres={len(GENRES)} posters={posters_ok} svg={svg_status} libmpv=ok "
        f"ffmpeg={'ok' if ffmpeg_path else 'missing'}"
    )
    return 0


def main() -> None:
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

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
