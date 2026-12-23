#!/usr/bin/env python3
"""Генерирует многоразмерную Windows-иконку (.ico) из исходного PNG."""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image

ICON_SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]


def make_ico(src_png: Path, dst_ico: Path) -> None:
    dst_ico.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src_png) as img:
        rgba = img.convert("RGBA")
        rgba.save(dst_ico, format="ICO", sizes=ICON_SIZES)


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit(f"Использование: {sys.argv[0]} <input.png> <output.ico>")
    make_ico(Path(sys.argv[1]), Path(sys.argv[2]))
    print(f"==> Created icon: {sys.argv[2]}")


if __name__ == "__main__":
    main()
