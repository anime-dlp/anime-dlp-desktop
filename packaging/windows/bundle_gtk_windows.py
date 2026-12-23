#!/usr/bin/env python3
"""Собирает автономный Windows-бандл AnimeDlpDesktop (MinGW UCRT64: GTK4 + libadwaita + libmpv + ffmpeg + Python).

Копирует и собирает:
  * Нативные лаунчеры bin/AnimeDlpDesktop.exe (-mwindows, иконка .ico, VERSIONINFO, DPI manifest)
    и bin/anime-dlp-desktop-cli.exe (-mconsole) со встроенным CPython
  * Python stdlib + lib-dynload (без test/tkinter/idlelib) + site-packages
  * PyGObject (gi), pycairo, anime-dlp (core), anime-dlp-desktop и все их Python-зависимости
  * GTK4, libadwaita, GObject-Introspection typelibs, GDK-Pixbuf loaders (+ librsvg) с переносимым
    loaders.cache, GSettings schemas, темы иконок Adwaita & hicolor, русскую локализацию GTK4/Adwaita
  * libmpv-2.dll, ffmpeg.exe, gspawn-win64-helper*.exe
  * Все транзитивные не-системные MinGW UCRT64 .dll через статический анализ PE-импортов (objdump -p)
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import sysconfig
from pathlib import Path

APP_NAME = "AnimeDlpDesktop"
DLL_IMPORT_RE = re.compile(r"^\s*DLL Name:\s*(\S+)\s*$", re.MULTILINE)


def run(cmd: list[str], *, check: bool = True, capture: bool = False) -> subprocess.CompletedProcess:
    print("+", " ".join(cmd), flush=True)
    return subprocess.run(
        cmd,
        check=check,
        text=True,
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.PIPE if capture else None,
    )


def get_version(repo_root: Path) -> str:
    pyproject = (repo_root / "pyproject.toml").read_text(encoding="utf-8")
    m = re.search(r'^version\s*=\s*"([^"]+)"', pyproject, re.M)
    return m.group(1) if m else "0.0.0"


def parse_version_tuple(version: str) -> tuple[int, int, int, int]:
    parts = [int(p) for p in re.findall(r"\d+", version)[:4]]
    while len(parts) < 4:
        parts.append(0)
    return parts[0], parts[1], parts[2], parts[3]


def generate_icon_and_resources(
    repo_root: Path,
    build_dir: Path,
    version: str,
) -> tuple[Path, Path]:
    win_pkg_dir = repo_root / "packaging" / "windows"
    src_png = repo_root / "src" / "anime_dlp_desktop" / "assets" / "icons" / "io.github.alttux.AnimeDlp.png"
    ico_path = build_dir / f"{APP_NAME}.ico"
    build_dir.mkdir(parents=True, exist_ok=True)

    run([sys.executable, str(win_pkg_dir / "make_ico.py"), str(src_png), str(ico_path)])

    v1, v2, v3, v4 = parse_version_tuple(version)
    rc_template = (win_pkg_dir / "app.rc.in").read_text(encoding="utf-8")
    manifest_src = win_pkg_dir / "app.manifest"
    rc_content = (
        rc_template.replace("@ICON_FILE@", ico_path.as_posix())
        .replace("@MANIFEST_FILE@", manifest_src.as_posix())
        .replace("@VER_COMMA@", f"{v1},{v2},{v3},{v4}")
        .replace("@VER_STR@", version)
    )
    rc_path = build_dir / "app.rc"
    rc_path.write_text(rc_content, encoding="utf-8")

    res_obj = build_dir / "app_res.o"
    windres = shutil.which("windres")
    if not windres:
        raise RuntimeError("windres not found in PATH (install mingw-w64-ucrt-x86_64-binutils)")
    run([windres, str(rc_path), "-O", "coff", "-o", str(res_obj)])
    return ico_path, res_obj


def build_launchers(
    repo_root: Path,
    prefix: Path,
    out_bin: Path,
    res_obj: Path,
) -> None:
    gcc = shutil.which("gcc")
    if not gcc:
        raise RuntimeError("gcc not found in PATH (install mingw-w64-ucrt-x86_64-gcc)")

    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}"
    include_dir = Path(sysconfig.get_path("include"))
    libpython_dll = prefix / "bin" / f"libpython{py_ver}.dll"
    libpython_import = prefix / "lib" / f"libpython{py_ver}.dll.a"

    if libpython_import.exists():
        py_link_args = [f"-L{prefix / 'lib'}", f"-lpython{py_ver}"]
    elif libpython_dll.exists():
        py_link_args = [str(libpython_dll)]
    else:
        raise RuntimeError(f"libpython for Python {py_ver} not found under {prefix}")

    launcher_src = repo_root / "packaging" / "windows" / "launcher.c"
    common_flags = [
        gcc,
        "-O2",
        "-Wall",
        "-Wextra",
        "-finput-charset=UTF-8",
        "-municode",
        f"-I{include_dir}",
        str(launcher_src),
        str(res_obj),
    ]
    tail_flags = [*py_link_args, "-lshell32", "-lole32"]

    # 1. GUI launcher (no console window)
    gui_exe = out_bin / f"{APP_NAME}.exe"
    run([*common_flags, "-mwindows", "-DANIME_DLP_GUI", "-o", str(gui_exe), *tail_flags])

    # 2. CLI/diagnostic launcher (console attached for --self-test / --logging / -V)
    cli_exe = out_bin / "anime-dlp-desktop-cli.exe"
    run([*common_flags, "-mconsole", "-o", str(cli_exe), *tail_flags])


def copy_python_runtime(
    repo_root: Path,
    prefix: Path,
    out_dir: Path,
    deps_site: Path | None,
) -> None:
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}"
    stdlib_src = prefix / "lib" / f"python{py_ver}"
    stdlib_dst = out_dir / "lib" / f"python{py_ver}"
    if not stdlib_src.is_dir():
        raise RuntimeError(f"Python stdlib not found at {stdlib_src}")

    print(f"==> Copying Python {py_ver} stdlib from {stdlib_src}")
    shutil.copytree(
        stdlib_src,
        stdlib_dst,
        ignore=shutil.ignore_patterns(
            "__pycache__",
            "*.pyc",
            "*.pyo",
            "test",
            "tests",
            "tkinter",
            "idlelib",
            "turtledemo",
            "ensurepip",
            "venv",
            "site-packages",
        ),
    )

    dest_site = out_dir / "lib" / "site-packages"
    dest_site.mkdir(parents=True, exist_ok=True)

    # 1. Copy MSYS2 binary Python bindings (PyGObject + pycairo)
    msys_site = stdlib_src / "site-packages"
    msys_wanted = ("gi", "pygtkcompat", "PyGObject", "pygobject", "cairo", "pycairo")
    if msys_site.is_dir():
        for entry in msys_site.iterdir():
            name = entry.name
            if name == "__pycache__" or name.endswith(".pyc"):
                continue
            if not any(name == p or name.startswith(f"{p}-") or name.startswith(f"{p}.") for p in msys_wanted):
                continue
            dst = dest_site / name
            if entry.is_dir():
                shutil.copytree(entry, dst, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            else:
                shutil.copy2(entry, dst)

    # 2. Copy/install anime-dlp (core), its pure-Python dependencies, and anime-dlp-desktop
    if deps_site is not None and deps_site.is_dir():
        print(f"==> Copying pre-staged Python dependencies from {deps_site}")
        for entry in deps_site.iterdir():
            name = entry.name
            if name in ("__pycache__", "bin") or name.endswith(".pyc") or name.startswith("__editable__"):
                continue
            dst = dest_site / name
            if entry.is_dir():
                shutil.copytree(entry, dst, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            else:
                shutil.copy2(entry, dst)
    else:
        wanted_prefixes = (
            "anime_parsers_ru",
            "bs4",
            "beautifulsoup4",
            "certifi",
            "charset_normalizer",
            "idna",
            "markdown_it",
            "mdurl",
            "pygments",
            "Pygments",
            "socks",
            "PySocks",
            "requests",
            "rich",
            "soupsieve",
            "typing_extensions",
            "urllib3",
            "anime_dlp",
        )
        if msys_site.is_dir():
            for entry in msys_site.iterdir():
                name = entry.name
                if name == "__pycache__" or name.endswith(".pyc") or name.startswith("__editable__"):
                    continue
                if not any(name == p or name.startswith(f"{p}-") or name.startswith(f"{p}.") for p in wanted_prefixes):
                    continue
                dst = dest_site / name
                if dst.exists():
                    continue
                if entry.is_dir():
                    shutil.copytree(entry, dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
                else:
                    shutil.copy2(entry, dst)

    # Always install anime-dlp-desktop cleanly into dest_site
    run(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "--no-deps",
            "--no-build-isolation",
            "--target",
            str(dest_site),
            "--no-compile",
            "--upgrade",
            str(repo_root),
        ]
    )


def copy_gtk_and_runtime_data(repo_root: Path, prefix: Path, out_dir: Path) -> None:
    prefix_bin = prefix / "bin"
    out_bin = out_dir / "bin"
    out_bin.mkdir(parents=True, exist_ok=True)
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}"

    # 1. Seed DLLs and helper executables
    seed_files = [
        f"libpython{py_ver}.dll",
        "libgtk-4-1.dll",
        "libadwaita-1-0.dll",
        "libgirepository-2.0-0.dll",
        "libgirepository-1.0-1.dll",
        "libmpv-2.dll",
        "librsvg-2-2.dll",
        "libepoxy-0.dll",
        "libgdk_pixbuf-2.0-0.dll",
        "libgio-2.0-0.dll",
        "libglib-2.0-0.dll",
        "libgobject-2.0-0.dll",
        "libssl-3-x64.dll",
        "libcrypto-3-x64.dll",
        "ffmpeg.exe",
        "gspawn-win64-helper.exe",
        "gspawn-win64-helper-console.exe",
        "gdbus.exe",
    ]
    for name in seed_files:
        src = prefix_bin / name
        if src.is_file():
            shutil.copy2(src, out_bin / name)

    # 2. GI typelibs
    typelib_src = prefix / "lib" / "girepository-1.0"
    typelib_dst = out_dir / "lib" / "girepository-1.0"
    typelib_dst.mkdir(parents=True, exist_ok=True)
    needed_typelibs = (
        "Adw-1.typelib",
        "Gtk-4.0.typelib",
        "Gdk-4.0.typelib",
        "GdkWin32-4.0.typelib",
        "Gsk-4.0.typelib",
        "Gio-2.0.typelib",
        "GioWin32-2.0.typelib",
        "GLib-2.0.typelib",
        "GLibWin32-2.0.typelib",
        "GObject-2.0.typelib",
        "GModule-2.0.typelib",
        "GdkPixbuf-2.0.typelib",
        "Graphene-1.0.typelib",
        "HarfBuzz-0.0.typelib",
        "Pango-1.0.typelib",
        "PangoCairo-1.0.typelib",
        "PangoFT2-1.0.typelib",
        "PangoWin32-1.0.typelib",
        "cairo-1.0.typelib",
        "freetype2-2.0.typelib",
        "win32-1.0.typelib",
        "Vulkan-1.0.typelib",
    )
    for tl in needed_typelibs:
        src = typelib_src / tl
        if src.is_file():
            shutil.copy2(src, typelib_dst / tl)

    # 3. GDK-Pixbuf loaders (SVG via librsvg + PNG/JPEG/ICO/etc.)
    pixbuf_src = prefix / "lib" / "gdk-pixbuf-2.0" / "2.10.0"
    pixbuf_dst = out_dir / "lib" / "gdk-pixbuf-2.0" / "2.10.0"
    loaders_src = pixbuf_src / "loaders"
    loaders_dst = pixbuf_dst / "loaders"
    if loaders_src.is_dir():
        loaders_dst.mkdir(parents=True, exist_ok=True)
        for loader in loaders_src.glob("*.dll"):
            shutil.copy2(loader, loaders_dst / loader.name)

        query_loaders = shutil.which("gdk-pixbuf-query-loaders")
        cache_text = ""
        if query_loaders:
            res = run([query_loaders], check=False, capture=True)
            if res.returncode == 0 and res.stdout.strip():
                cache_text = res.stdout
        if not cache_text and (pixbuf_src / "loaders.cache").is_file():
            cache_text = (pixbuf_src / "loaders.cache").read_text(encoding="utf-8")

        if cache_text:
            # Нормализуем пути в loaders.cache к относительным lib\gdk-pixbuf-2.0\2.10.0\loaders\...
            prefix_variants = {
                str(prefix) + "\\",
                str(prefix).replace("\\", "/") + "/",
                str(prefix).replace("\\", "\\\\") + "\\\\",
                "/ucrt64/",
                "/mingw64/",
            }
            for variant in sorted(prefix_variants, key=len, reverse=True):
                cache_text = cache_text.replace(variant, "")
            # Удаляем ведущие слеши внутри кавычек, если остались
            cache_text = re.sub(r'^"[/\\]+(lib[/\\]+gdk-pixbuf-2\.0)', r'"\1', cache_text, flags=re.M)
            (pixbuf_dst / "loaders.cache").write_text(cache_text, encoding="utf-8")

    # 4. GSettings schemas
    schemas_src = prefix / "share" / "glib-2.0" / "schemas"
    schemas_dst = out_dir / "share" / "glib-2.0" / "schemas"
    if schemas_src.is_dir():
        schemas_dst.mkdir(parents=True, exist_ok=True)
        for schema in schemas_src.glob("*.xml"):
            shutil.copy2(schema, schemas_dst / schema.name)
        compile_schemas = shutil.which("glib-compile-schemas")
        if compile_schemas:
            run([compile_schemas, str(schemas_dst)])

    # 5. Icon themes (Adwaita & hicolor) + app icon
    icons_dst = out_dir / "share" / "icons"
    for theme_name in ("Adwaita", "hicolor"):
        theme_src = prefix / "share" / "icons" / theme_name
        if theme_src.is_dir():
            shutil.copytree(theme_src, icons_dst / theme_name, dirs_exist_ok=True)

    app_icons_src = repo_root / "src" / "anime_dlp_desktop" / "assets" / "icons"
    scalable_dst = icons_dst / "hicolor" / "scalable" / "apps"
    scalable_dst.mkdir(parents=True, exist_ok=True)
    for icon_file in app_icons_src.glob("*"):
        shutil.copy2(icon_file, scalable_dst / icon_file.name)

    update_icon_cache = shutil.which("gtk4-update-icon-cache")
    if update_icon_cache:
        for theme_name in ("Adwaita", "hicolor"):
            theme_dir = icons_dst / theme_name
            if (theme_dir / "index.theme").is_file():
                run([update_icon_cache, "-f", "-t", str(theme_dir)], check=False)

    # 6. Russian translations for GTK4 / libadwaita / GLib / GdkPixbuf
    locale_src = prefix / "share" / "locale" / "ru" / "LC_MESSAGES"
    locale_dst = out_dir / "share" / "locale" / "ru" / "LC_MESSAGES"
    if locale_src.is_dir():
        locale_dst.mkdir(parents=True, exist_ok=True)
        for pattern in ("gtk40*.mo", "libadwaita*.mo", "glib20*.mo", "gdk-pixbuf*.mo"):
            for mo_file in locale_src.glob(pattern):
                shutil.copy2(mo_file, locale_dst / mo_file.name)

    # 7. Fontconfig (if used by freetype/pangoft2/libass) + GTK4 settings
    fonts_src = prefix / "etc" / "fonts"
    if fonts_src.is_dir():
        shutil.copytree(fonts_src, out_dir / "etc" / "fonts", dirs_exist_ok=True)

    gtk_etc = out_dir / "etc" / "gtk-4.0"
    gtk_etc.mkdir(parents=True, exist_ok=True)
    (gtk_etc / "settings.ini").write_text(
        "[Settings]\ngtk-icon-theme-name=Adwaita\ngtk-hint-font-metrics=1\n",
        encoding="utf-8",
    )

    # 8. License
    license_src = repo_root / "LICENSE.txt"
    if license_src.is_file():
        shutil.copy2(license_src, out_dir / "LICENSE.txt")


def collect_mingw_dlls(prefix: Path, out_dir: Path) -> None:
    """Рекурсивно копирует все не-системные DLL из <prefix>/bin по таблице PE-импортов."""
    objdump = shutil.which("objdump")
    if not objdump:
        raise RuntimeError("objdump not found in PATH (install mingw-w64-ucrt-x86_64-binutils)")

    prefix_bin = prefix / "bin"
    out_bin = out_dir / "bin"
    available_dlls: dict[str, Path] = {
        p.name.lower(): p for p in prefix_bin.glob("*.dll") if p.is_file()
    }

    pe_suffixes = {".exe", ".dll", ".pyd"}
    queue: list[Path] = [
        p for p in out_dir.rglob("*") if p.is_file() and p.suffix.lower() in pe_suffixes
    ]
    scanned: set[Path] = set()
    copied_count = 0

    idx = 0
    while idx < len(queue):
        binary = queue[idx]
        idx += 1
        if binary in scanned:
            continue
        scanned.add(binary)

        res = subprocess.run(
            [objdump, "-p", str(binary)],
            check=False,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        if res.returncode != 0:
            continue

        for dll_name in DLL_IMPORT_RE.findall(res.stdout):
            src_dll = available_dlls.get(dll_name.lower())
            if src_dll is None:
                continue
            dst_dll = out_bin / src_dll.name
            if not dst_dll.exists():
                shutil.copy2(src_dll, dst_dll)
                copied_count += 1
                queue.append(dst_dll)

    print(f"==> Scanned {len(scanned)} PE binaries, copied {copied_count} transitive MinGW DLLs")


def verify_bundle_layout(out_dir: Path) -> None:
    required = [
        out_dir / "bin" / f"{APP_NAME}.exe",
        out_dir / "bin" / "anime-dlp-desktop-cli.exe",
        out_dir / "bin" / "libgtk-4-1.dll",
        out_dir / "bin" / "libadwaita-1-0.dll",
        out_dir / "bin" / "libmpv-2.dll",
        out_dir / "bin" / "ffmpeg.exe",
        out_dir / "bin" / "gspawn-win64-helper.exe",
        out_dir / "lib" / "girepository-1.0" / "Gtk-4.0.typelib",
        out_dir / "lib" / "girepository-1.0" / "Adw-1.typelib",
        out_dir / "lib" / "gdk-pixbuf-2.0" / "2.10.0" / "loaders.cache",
        out_dir / "share" / "glib-2.0" / "schemas" / "gschemas.compiled",
        out_dir / "lib" / "site-packages" / "certifi" / "cacert.pem",
        out_dir / "lib" / "site-packages" / "anime_dlp" / "__init__.py",
        out_dir / "lib" / "site-packages" / "anime_dlp_desktop" / "__init__.py",
    ]
    missing = [str(p.relative_to(out_dir)) for p in required if not p.is_file()]
    if missing:
        raise RuntimeError(f"Bundle verification failed, missing files: {', '.join(missing)}")


def build_bundle(repo_root: Path, out_dir: Path, build_dir: Path, deps_site: Path | None) -> None:
    prefix = Path(sys.prefix).resolve()
    version = get_version(repo_root)
    print(f"==> Building Windows bundle {APP_NAME} v{version} using prefix {prefix}")

    if out_dir.exists():
        shutil.rmtree(out_dir)
    (out_dir / "bin").mkdir(parents=True, exist_ok=True)

    ico_path, res_obj = generate_icon_and_resources(repo_root, build_dir, version)
    build_launchers(repo_root, prefix, out_dir / "bin", res_obj)
    copy_python_runtime(repo_root, prefix, out_dir, deps_site)
    copy_gtk_and_runtime_data(repo_root, prefix, out_dir)
    collect_mingw_dlls(prefix, out_dir)
    verify_bundle_layout(out_dir)

    # Сохраняем копию .ico рядом с build_dir (удобно для Inno Setup)
    print(f"==> Icon ready: {ico_path}")
    print(f"==> Successfully assembled Windows bundle at {out_dir}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build standalone Windows GTK4/libmpv bundle via MSYS2 MinGW")
    parser.add_argument("out_dir", nargs="?", default=None, help="Output bundle directory (default: dist/AnimeDlpDesktop)")
    parser.add_argument("--build-dir", default=None, help="Intermediate build directory (default: build/windows)")
    parser.add_argument("--deps-site", default=None, help="Pre-staged site-packages directory with anime-dlp & deps")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[2]
    out_dir = Path(args.out_dir) if args.out_dir else (repo_root / "dist" / APP_NAME)
    build_dir = Path(args.build_dir) if args.build_dir else (repo_root / "build" / "windows")
    deps_site = Path(args.deps_site) if args.deps_site else None
    build_bundle(repo_root, out_dir, build_dir, deps_site)


if __name__ == "__main__":
    main()
