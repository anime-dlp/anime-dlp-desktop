#!/usr/bin/env python3
"""Собирает автономный macOS-бандл AnimeDlpDesktop.app (GTK4 + libadwaita + libmpv + Python).

Копирует:
  * Python.framework (из текущего интерпретатора / Homebrew) + site-packages
  * PyGObject (gi), pycairo, anime-dlp (core), anime-dlp-desktop
  * GTK4, libadwaita, GObject-Introspection typelibs, GDK-Pixbuf loaders (+ librsvg),
    GSettings schemas, темы иконок Adwaita & hicolor
  * libmpv.2.dylib и ffmpeg
  * Все транзитивные не-системные .dylib из Homebrew с релокацией через install_name_tool
    и ad-hoc подписью codesign (обязательно для Apple Silicon).
"""

from __future__ import annotations

import os
import plistlib
import shutil
import stat
import subprocess
import sys
from pathlib import Path

APP_NAME = "AnimeDlpDesktop"
BUNDLE_ID = "io.github.alttux.AnimeDlp.desktop"


def run(cmd: list[str], *, check: bool = True, capture: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run(
        cmd,
        check=check,
        text=True,
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.PIPE if capture else None,
    )


def brew_prefix(formula: str | None = None) -> Path:
    cmd = ["brew", "--prefix"] + ([formula] if formula else [])
    res = run(cmd, capture=True)
    return Path(res.stdout.strip())


def is_macho(path: Path) -> bool:
    if path.is_symlink() or not path.is_file():
        return False
    try:
        with path.open("rb") as fh:
            magic = fh.read(4)
        return magic in (
            b"\xcf\xfa\xed\xfe",  # MH_MAGIC_64
            b"\xce\xfa\xed\xfe",  # MH_MAGIC
            b"\xca\xfe\xba\xbe",  # FAT_MAGIC
            b"\xbe\xba\xfe\xca",  # FAT_CIGAM
        )
    except OSError:
        return False


def otool_deps(path: Path) -> list[str]:
    res = run(["otool", "-L", str(path)], check=False, capture=True)
    if res.returncode != 0:
        return []
    deps: list[str] = []
    for line in res.stdout.splitlines()[1:]:
        dep = line.strip().split(" (", 1)[0].strip()
        if dep:
            deps.append(dep)
    return deps


def otool_rpaths(path: Path) -> list[str]:
    res = run(["otool", "-l", str(path)], check=False, capture=True)
    if res.returncode != 0:
        return []
    rpaths: list[str] = []
    lines = res.stdout.splitlines()
    for i, line in enumerate(lines):
        if "cmd LC_RPATH" in line:
            for sub in lines[i + 1 : i + 6]:
                if "path " in sub:
                    rpaths.append(sub.strip().split("path ", 1)[1].split(" (", 1)[0].strip())
                    break
    return rpaths


def is_system_lib(dep: str) -> bool:
    return (
        dep.startswith("/usr/lib/")
        or dep.startswith("/System/Library/")
        or dep.startswith("/Library/Apple/")
    )


def resolve_dep(dep: str, source_binary: Path, search_dirs: list[Path]) -> Path | None:
    if is_system_lib(dep):
        return None
    if dep.startswith("/"):
        p = Path(dep)
        return p.resolve() if p.exists() else None
    if dep.startswith("@loader_path/"):
        rel = dep[len("@loader_path/") :]
        cand = (source_binary.parent / rel).resolve()
        if cand.exists():
            return cand
    if dep.startswith("@executable_path/"):
        rel = dep[len("@executable_path/") :]
        cand = (source_binary.parent / rel).resolve()
        if cand.exists():
            return cand
    if dep.startswith("@rpath/"):
        rel = dep[len("@rpath/") :]
        for rp in otool_rpaths(source_binary):
            if rp.startswith("@loader_path"):
                base = source_binary.parent / rp[len("@loader_path") :].lstrip("/")
            elif rp.startswith("@executable_path"):
                base = source_binary.parent / rp[len("@executable_path") :].lstrip("/")
            else:
                base = Path(rp)
            cand = (base / rel).resolve()
            if cand.exists():
                return cand
        for d in search_dirs:
            cand = (d / rel).resolve()
            if cand.exists():
                return cand
            cand_name = (d / Path(rel).name).resolve()
            if cand_name.exists():
                return cand_name
    return None


def make_writable(path: Path) -> None:
    try:
        mode = path.stat().st_mode
        if not (mode & stat.S_IWUSR):
            path.chmod(mode | stat.S_IWUSR)
    except OSError:
        pass


def copy_python_runtime(repo_root: Path, frameworks_dir: Path, resources_dir: Path) -> Path:
    """Копирует Python.framework или интерпретатор + stdlib внутрь бандла."""
    py_exe = Path(sys.executable).resolve()
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}"

    # Homebrew Python живёт в .../Frameworks/Python.framework/Versions/3.X/bin/python3.X
    fw_root = None
    for parent in py_exe.parents:
        if parent.name == "Python.framework":
            fw_root = parent
            break

    if fw_root is None:
        raise RuntimeError(f"Ожидался framework-сборка Python (Homebrew), получено: {py_exe}")

    ver_dir = fw_root / "Versions" / py_ver
    dest_ver_dir = frameworks_dir / "Python.framework" / "Versions" / py_ver
    dest_ver_dir.parent.mkdir(parents=True, exist_ok=True)

    # Копируем минимально необходимую часть Python.framework (без test/tkinter/idlelib)
    for sub in ("bin", "lib", "Resources"):
        src_sub = ver_dir / sub
        if src_sub.exists():
            shutil.copytree(
                src_sub,
                dest_ver_dir / sub,
                symlinks=True,
                ignore=shutil.ignore_patterns(
                    "__pycache__",
                    "*.pyc",
                    "test",
                    "tests",
                    "tkinter",
                    "idlelib",
                    "turtledemo",
                    "ensurepip",
                    "site-packages",
                ),
            )

    py_lib_src = ver_dir / "Python"
    if py_lib_src.exists():
        shutil.copy2(py_lib_src, dest_ver_dir / "Python")

    # Создаём симлинк Current -> 3.X и корневой Python
    current_link = frameworks_dir / "Python.framework" / "Versions" / "Current"
    if not current_link.exists():
        current_link.symlink_to(py_ver)
    root_py = frameworks_dir / "Python.framework" / "Python"
    if not root_py.exists():
        root_py.symlink_to(f"Versions/Current/Python")

    # Копируем зависимости из site-packages (кроме editable-установок anime_dlp / anime_dlp_desktop)
    dest_site = resources_dir / "site-packages"
    dest_site.mkdir(parents=True, exist_ok=True)

    import site

    site_dirs = list(dict.fromkeys([Path(p) for p in site.getsitepackages() if Path(p).is_dir()]))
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
        "gi",
        "pygtkcompat",
        "PyGObject",
        "cairo",
        "pycairo",
        "_cffi",
    )

    for sp in site_dirs:
        for entry in sp.iterdir():
            name = entry.name
            if name in ("__pycache__",) or name.endswith(".pyc") or name.startswith("__editable__"):
                continue
            if not any(name == p or name.startswith(f"{p}-") or name.startswith(f"{p}.") for p in wanted_prefixes):
                continue
            dst = dest_site / name
            if dst.exists():
                continue
            if entry.is_dir():
                shutil.copytree(entry, dst, symlinks=True, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            else:
                shutil.copy2(entry, dst)

    # Устанавливаем anime_dlp (core) и anime_dlp_desktop физически в dest_site
    # (работает одинаково и при editable -e ../core, и при обычной установке в CI)
    import anime_dlp as _core_pkg

    core_pkg_dir = Path(_core_pkg.__file__).resolve().parent
    # Если core установлен в editable-режиме (.../core/src/anime_dlp), берём корень репозитория core
    core_repo_candidate = core_pkg_dir.parent.parent
    if (core_repo_candidate / "pyproject.toml").exists():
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
                str(core_repo_candidate),
            ]
        )
    else:
        shutil.copytree(
            core_pkg_dir,
            dest_site / "anime_dlp",
            symlinks=True,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )
        for sp in site_dirs:
            for dist_info in sp.glob("anime_dlp-*.dist-info"):
                shutil.copytree(dist_info, dest_site / dist_info.name, dirs_exist_ok=True)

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

    return dest_ver_dir / "bin" / f"python{py_ver}"


def collect_and_relocate_dylibs(
    app_dir: Path,
    frameworks_dir: Path,
    search_dirs: list[Path],
) -> None:
    """Собирает все транзитивные не-системные dylib в Contents/Frameworks и релоцирует пути."""
    # Карта: реальный путь в системе -> имя файла в Contents/Frameworks/
    copied_by_name: dict[str, Path] = {}
    orig_by_dest: dict[Path, Path] = {}

    # Seed: уже лежащие в Frameworks dylib
    for p in frameworks_dir.glob("*.dylib"):
        if not p.is_symlink():
            copied_by_name[p.name] = p

    # Все Mach-O в бандле (кроме внутри Python.framework stdlib, которые мы тоже просканируем)
    queue: list[tuple[Path, Path]] = []  # (bundle_file, original_source_path)
    for root_dir in (app_dir / "Contents",):
        for p in root_dir.rglob("*"):
            if is_macho(p):
                queue.append((p, p))

    processed: set[Path] = set()
    idx = 0
    while idx < len(queue):
        bundle_bin, orig_src = queue[idx]
        idx += 1
        if bundle_bin in processed:
            continue
        processed.add(bundle_bin)

        for dep in otool_deps(bundle_bin):
            if is_system_lib(dep):
                continue
            if "Python.framework" in dep:
                continue
            resolved = resolve_dep(dep, orig_src, search_dirs)
            if resolved is None:
                continue
            # Сохраняем исходное имя (basename ссылки, например libmpv.2.dylib), чтобы dlopen/dyld находил его
            dep_basename = Path(dep).name
            dest = frameworks_dir / dep_basename
            if not dest.exists():
                shutil.copy2(resolved, dest)
                make_writable(dest)
                copied_by_name[dep_basename] = dest
                orig_by_dest[dest] = resolved
                queue.append((dest, resolved))
            # Также создаём симлинк по реальному имени, если отличается
            real_name = resolved.name
            if real_name != dep_basename and not (frameworks_dir / real_name).exists():
                (frameworks_dir / real_name).symlink_to(dep_basename)

    # Переписываем install_name и зависимости для всех собранных Mach-O
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}"
    for bundle_bin in processed:
        make_writable(bundle_bin)
        rel_to_fw = os.path.relpath(frameworks_dir, bundle_bin.parent)
        loader_prefix = "@loader_path" if rel_to_fw == "." else f"@loader_path/{rel_to_fw}"

        if bundle_bin.parent == frameworks_dir and bundle_bin.suffix == ".dylib":
            run(["install_name_tool", "-id", f"@loader_path/{bundle_bin.name}", str(bundle_bin)], check=False)

        for dep in otool_deps(bundle_bin):
            if is_system_lib(dep):
                continue
            if "Python.framework" in dep and dep.endswith("/Python"):
                new_ref = f"{loader_prefix}/Python.framework/Versions/{py_ver}/Python"
                run(["install_name_tool", "-change", dep, new_ref, str(bundle_bin)], check=False)
                continue
            dep_basename = Path(dep).name
            if (frameworks_dir / dep_basename).exists():
                new_ref = f"{loader_prefix}/{dep_basename}"
                if new_ref != dep:
                    run(["install_name_tool", "-change", dep, new_ref, str(bundle_bin)], check=False)

    # Ad-hoc подпись всех Mach-O (обязательно на Apple Silicon после install_name_tool)
    for bundle_bin in processed:
        run(["codesign", "--force", "--sign", "-", str(bundle_bin)], check=False)


def build_bundle(repo_root: Path, out_app: Path, version: str) -> None:
    hb = brew_prefix()
    print(f"==> Building {APP_NAME}.app v{version} using Homebrew prefix {hb}")

    if out_app.exists():
        shutil.rmtree(out_app)

    contents = out_app / "Contents"
    macos_dir = contents / "MacOS"
    frameworks_dir = contents / "Frameworks"
    resources_dir = contents / "Resources"
    for d in (macos_dir, frameworks_dir, resources_dir):
        d.mkdir(parents=True, exist_ok=True)

    # 1. Python.framework + site-packages
    bundled_py = copy_python_runtime(repo_root, frameworks_dir, resources_dir)
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}"
    print(f"==> Bundled Python {py_ver} at {bundled_py.relative_to(out_app)}")

    # 2. Seed native libraries (GTK4, libadwaita, GI, libmpv, librsvg, cairo)
    hb_lib = hb / "lib"
    seed_libs = [
        "libgtk-4.1.dylib",
        "libadwaita-1.0.dylib",
        "libgirepository-2.0.0.dylib",
        "libgirepository-1.0.1.dylib",
        "libmpv.2.dylib",
        "librsvg-2.2.dylib",
        "libepoxy.0.dylib",
    ]
    for lib_name in seed_libs:
        src = hb_lib / lib_name
        if src.exists():
            dst = frameworks_dir / lib_name
            shutil.copy2(src.resolve(), dst)
            make_writable(dst)

    # 3. Bundle ffmpeg binary (для HLS-загрузок)
    ffmpeg_bin = shutil.which("ffmpeg")
    if ffmpeg_bin:
        bin_dir = resources_dir / "bin"
        bin_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(Path(ffmpeg_bin).resolve(), bin_dir / "ffmpeg")
        make_writable(bin_dir / "ffmpeg")

    # 4. GI typelibs
    typelib_src = hb / "lib" / "girepository-1.0"
    typelib_dst = resources_dir / "lib" / "girepository-1.0"
    typelib_dst.mkdir(parents=True, exist_ok=True)
    needed_typelibs = (
        "Adw-1.typelib",
        "Gtk-4.0.typelib",
        "Gdk-4.0.typelib",
        "Gsk-4.0.typelib",
        "Gio-2.0.typelib",
        "GLib-2.0.typelib",
        "GObject-2.0.typelib",
        "GModule-2.0.typelib",
        "GdkPixbuf-2.0.typelib",
        "Graphene-1.0.typelib",
        "HarfBuzz-0.0.typelib",
        "Pango-1.0.typelib",
        "PangoCairo-1.0.typelib",
        "cairo-1.0.typelib",
        "freetype2-2.0.typelib",
        "xlib-2.0.typelib",
    )
    for tl in needed_typelibs:
        src = typelib_src / tl
        if src.exists():
            shutil.copy2(src.resolve(), typelib_dst / tl)

    # 5. GDK-Pixbuf loaders (SVG/PNG/JPEG)
    pixbuf_root = hb / "lib" / "gdk-pixbuf-2.0" / "2.10.0"
    pixbuf_loaders_src = pixbuf_root / "loaders"
    pixbuf_loaders_dst = resources_dir / "lib" / "gdk-pixbuf-2.0" / "loaders"
    if pixbuf_loaders_src.is_dir():
        pixbuf_loaders_dst.mkdir(parents=True, exist_ok=True)
        for loader in pixbuf_loaders_src.glob("*.so"):
            shutil.copy2(loader.resolve(), pixbuf_loaders_dst / loader.name)
            make_writable(pixbuf_loaders_dst / loader.name)
        cache_src = pixbuf_root / "loaders.cache"
        if cache_src.exists():
            cache_text = cache_src.read_text(encoding="utf-8")
            # Заменяем абсолютный путь Homebrew на плейсхолдер @LOADERS_DIR@ — лаунчер подставит путь при старте
            cache_text = cache_text.replace(str(pixbuf_loaders_src), "@LOADERS_DIR@")
            cache_text = cache_text.replace(str(pixbuf_loaders_src.resolve()), "@LOADERS_DIR@")
            (resources_dir / "lib" / "gdk-pixbuf-2.0" / "loaders.cache.in").write_text(
                cache_text, encoding="utf-8"
            )

    # 6. GSettings schemas
    schemas_src = hb / "share" / "glib-2.0" / "schemas"
    schemas_dst = resources_dir / "share" / "glib-2.0" / "schemas"
    if schemas_src.is_dir():
        schemas_dst.mkdir(parents=True, exist_ok=True)
        for schema in schemas_src.glob("*.xml"):
            shutil.copy2(schema.resolve(), schemas_dst / schema.name)
        compile_schemas = shutil.which("glib-compile-schemas")
        if compile_schemas:
            run([compile_schemas, str(schemas_dst)], check=False)

    # 7. Icon themes (Adwaita & hicolor) + app icon
    icons_dst = resources_dir / "share" / "icons"
    for theme_name in ("Adwaita", "hicolor"):
        theme_src = hb / "share" / "icons" / theme_name
        if theme_src.is_dir():
            shutil.copytree(theme_src, icons_dst / theme_name, symlinks=True, dirs_exist_ok=True)

    app_icons_src = repo_root / "src" / "anime_dlp_desktop" / "assets" / "icons"
    scalable_dst = icons_dst / "hicolor" / "scalable" / "apps"
    scalable_dst.mkdir(parents=True, exist_ok=True)
    for icon_file in app_icons_src.glob("*"):
        shutil.copy2(icon_file, scalable_dst / icon_file.name)

    # 8. App .icns
    icns_path = repo_root / "packaging" / "macos" / "AnimeDlpDesktop.icns"
    if not icns_path.exists():
        run(["bash", str(repo_root / "packaging" / "macos" / "make_icns.sh"), str(app_icons_src / "io.github.alttux.AnimeDlp.png"), str(icns_path)])
    if icns_path.exists():
        shutil.copy2(icns_path, resources_dir / "AnimeDlpDesktop.icns")

    # 9. Collect & relocate all transitive Homebrew dylibs
    search_dirs = [hb_lib, hb / "opt"]
    collect_and_relocate_dylibs(out_app, frameworks_dir, search_dirs)

    # 10. Info.plist
    info_plist = {
        "CFBundleDevelopmentRegion": "ru",
        "CFBundleDisplayName": "Anime DLP Desktop",
        "CFBundleExecutable": APP_NAME,
        "CFBundleIconFile": "AnimeDlpDesktop.icns",
        "CFBundleIdentifier": BUNDLE_ID,
        "CFBundleInfoDictionaryVersion": "6.0",
        "CFBundleName": "Anime DLP Desktop",
        "CFBundlePackageType": "APPL",
        "CFBundleShortVersionString": version,
        "CFBundleVersion": version,
        "LSApplicationCategoryType": "public.app-category.video",
        "LSMinimumSystemVersion": "14.0",
        "NSHighResolutionCapable": True,
    }
    with (contents / "Info.plist").open("wb") as fh:
        plistlib.dump(info_plist, fh)

    # 11. Launcher executable
    launcher = macos_dir / APP_NAME
    launcher.write_text(
        f"""#!/usr/bin/env bash
set -euo pipefail

APP_DIR="$(cd "$(dirname "$0")/.." && pwd)"
FW_DIR="$APP_DIR/Frameworks"
RES_DIR="$APP_DIR/Resources"
PY_HOME="$FW_DIR/Python.framework/Versions/{py_ver}"
PY_BIN="$PY_HOME/bin/python{py_ver}"

export PYTHONHOME="$PY_HOME"
export PYTHONPATH="$RES_DIR/site-packages"
export PYTHONNOUSERSITE=1
export PYTHONDONTWRITEBYTECODE=1
export PYTHONUTF8=1

export DYLD_FALLBACK_LIBRARY_PATH="$FW_DIR:/usr/lib"
export GI_TYPELIB_PATH="$RES_DIR/lib/girepository-1.0"
export GSETTINGS_SCHEMA_DIR="$RES_DIR/share/glib-2.0/schemas"
export GTK_DATA_PREFIX="$RES_DIR"
export XDG_DATA_DIRS="$RES_DIR/share:${{XDG_DATA_DIRS:-/usr/local/share:/usr/share}}"
export ANIME_DLP_LIBMPV="$FW_DIR/libmpv.2.dylib"
export PATH="$RES_DIR/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"

CERT_FILE="$RES_DIR/site-packages/certifi/cacert.pem"
if [ -f "$CERT_FILE" ]; then
    export SSL_CERT_FILE="$CERT_FILE"
    export REQUESTS_CA_BUNDLE="$CERT_FILE"
fi

if [ -f "$RES_DIR/lib/gdk-pixbuf-2.0/loaders.cache.in" ]; then
    CACHE_TMP="${{TMPDIR:-/tmp}}/anime-dlp-desktop-loaders-$$.cache"
    sed "s|@LOADERS_DIR@|$RES_DIR/lib/gdk-pixbuf-2.0/loaders|g" \\
        "$RES_DIR/lib/gdk-pixbuf-2.0/loaders.cache.in" > "$CACHE_TMP"
    export GDK_PIXBUF_MODULE_FILE="$CACHE_TMP"
fi

exec "$PY_BIN" -m anime_dlp_desktop.main "$@"
""",
        encoding="utf-8",
    )
    launcher.chmod(0o755)

    # Ad-hoc подпись всего .app-бандла
    run(["codesign", "--force", "--sign", "-", str(out_app)], check=False)
    print(f"==> Successfully assembled {out_app}")


def main() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    pyproject = (repo_root / "pyproject.toml").read_text(encoding="utf-8")
    import re

    m = re.search(r'^version\s*=\s*"([^"]+)"', pyproject, re.M)
    version = m.group(1) if m else "0.0.0"
    out_app = Path(sys.argv[1]) if len(sys.argv) > 1 else (repo_root / "dist" / f"{APP_NAME}.app")
    build_bundle(repo_root, out_app, version)


if __name__ == "__main__":
    main()
