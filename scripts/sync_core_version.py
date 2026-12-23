#!/usr/bin/env python3
"""Синхронизирует зафиксированный тег anime-dlp/core в core-version.txt и Flatpak-манифесте.

Пример:
    python3 scripts/sync_core_version.py v1.0.36
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORE_VER_FILE = ROOT / "core-version.txt"
FLATPAK_MANIFEST = ROOT / "packaging" / "flatpak" / "io.github.alttux.AnimeDlp.yml"


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("Использование: python3 scripts/sync_core_version.py vX.Y.Z")

    tag = sys.argv[1].strip()
    if not tag.startswith("v"):
        tag = f"v{tag}"

    CORE_VER_FILE.write_text(f"{tag}\n", encoding="utf-8")

    manifest_text = FLATPAK_MANIFEST.read_text(encoding="utf-8")
    new_text, count = re.subn(
        r"(url:\s*https://github\.com/anime-dlp/core\.git\n\s*tag:\s*)[^\s]+",
        rf"\g<1>{tag}",
        manifest_text,
        count=1,
    )
    if count != 1:
        sys.exit(f"Не удалось обновить tag anime-dlp/core в {FLATPAK_MANIFEST}")
    FLATPAK_MANIFEST.write_text(new_text, encoding="utf-8")
    print(f"Обновлён core-version.txt и Flatpak-манифест → {tag}")


if __name__ == "__main__":
    main()
