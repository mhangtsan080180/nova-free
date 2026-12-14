#!/usr/bin/env python3
from __future__ import annotations

import argparse
import math
import os
import plistlib
import shutil
import stat
import struct
import subprocess
import zlib
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_APP_TARGET = ROOT / "dist" / "NOVA.app"


def write_png_rgba(path: Path, width: int = 1024, height: int = 1024) -> None:
    rows = []

    for y in range(height):
        row = bytearray()
        for x in range(width):
            nx = (x - width / 2) / (width / 2)
            ny = (y - height / 2) / (height / 2)
            r = math.sqrt(nx * nx + ny * ny)

            base_r = int(2 + 8 * (1 - min(r, 1)))
            base_g = int(10 + 28 * (1 - min(r, 1)))
            base_b = int(24 + 58 * (1 - min(r, 1)))

            alpha = 255

            ring = abs(r - 0.66) < 0.018 or abs(r - 0.48) < 0.014
            core = r < 0.22

            in_left_bar = 300 < x < 370 and 280 < y < 760
            in_right_bar = 655 < x < 725 and 280 < y < 760
            diag_center = 370 + (y - 280) * (285 / 480)
            in_diag = abs(x - diag_center) < 42 and 280 < y < 760
            in_n = in_left_bar or in_right_bar or in_diag

            if ring:
                base_r, base_g, base_b = 49, 217, 255

            if core:
                base_r, base_g, base_b = 10, 55, 82

            if in_n:
                base_r, base_g, base_b = 232, 250, 255

            glow = max(0.0, 1.0 - r)
            base_g = min(255, base_g + int(glow * 24))
            base_b = min(255, base_b + int(glow * 36))

            row.extend([base_r, base_g, base_b, alpha])

        rows.append(b"\x00" + bytes(row))

    raw = b"".join(rows)

    def chunk(kind: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + kind
            + data
            + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
        )

    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)


def make_icns(resources_dir: Path) -> Path:
    resources_dir.mkdir(parents=True, exist_ok=True)

    base_png = resources_dir / "NOVA-1024.png"
    iconset = resources_dir / "NOVA.iconset"
    icns_path = resources_dir / "Nova.icns"

    write_png_rgba(base_png)

    if iconset.exists():
        shutil.rmtree(iconset)

    iconset.mkdir(parents=True)

    sizes = [
        ("icon_16x16.png", 16),
        ("icon_16x16@2x.png", 32),
        ("icon_32x32.png", 32),
        ("icon_32x32@2x.png", 64),
        ("icon_128x128.png", 128),
        ("icon_128x128@2x.png", 256),
        ("icon_256x256.png", 256),
        ("icon_256x256@2x.png", 512),
        ("icon_512x512.png", 512),
        ("icon_512x512@2x.png", 1024),
    ]

    sips = shutil.which("sips")
    iconutil = shutil.which("iconutil")

    if not sips or not iconutil:
        raise RuntimeError("sips/iconutil introuvables. Ce script doit être lancé sur macOS.")

    for filename, size in sizes:
        subprocess.run(
            [sips, "-z", str(size), str(size), str(base_png), "--out", str(iconset / filename)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    subprocess.run(
        [iconutil, "-c", "icns", str(iconset), "-o", str(icns_path)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    return icns_path


def write_launcher(executable_path: Path, source_dir: Path) -> None:
    launcher = f'''#!/bin/bash
set -e

NOVA_SOURCE_DIR="{source_dir}"

cd "$NOVA_SOURCE_DIR" || {{
  /usr/bin/osascript -e 'display dialog "Dossier NOVA introuvable. Réinstalle NOVA Free." buttons {{"OK"}} with icon stop' >/dev/null 2>&1 || true
  exit 1
}}

PYTHON_BIN="$NOVA_SOURCE_DIR/.venv/bin/python3"

if [ ! -x "$PYTHON_BIN" ]; then
  PYTHON_BIN="$(command -v python3 || true)"
fi

if [ -z "$PYTHON_BIN" ]; then
  /usr/bin/osascript -e 'display dialog "Python 3 est introuvable. Lance l’installateur NOVA Free." buttons {{"OK"}} with icon stop' >/dev/null 2>&1 || true
  exit 1
fi

mkdir -p "$NOVA_SOURCE_DIR/logs"
exec "$PYTHON_BIN" "$NOVA_SOURCE_DIR/interface/nova_ui.py" >> "$NOVA_SOURCE_DIR/logs/nova_app.log" 2>&1
'''
    executable_path.write_text(launcher, encoding="utf-8")
    executable_path.chmod(executable_path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def create_app_bundle(target: Path, source_dir: Path) -> Path:
    target = target.expanduser().resolve()
    source_dir = source_dir.expanduser().resolve()

    contents = target / "Contents"
    macos = contents / "MacOS"
    resources = contents / "Resources"

    if target.exists():
        shutil.rmtree(target)

    macos.mkdir(parents=True)
    resources.mkdir(parents=True)

    make_icns(resources)

    plist = {
        "CFBundleName": "NOVA",
        "CFBundleDisplayName": "NOVA",
        "CFBundleIdentifier": "com.shopformfrance.nova.free",
        "CFBundleVersion": "0.1.1",
        "CFBundleShortVersionString": "0.1.1",
        "CFBundleExecutable": "nova",
        "CFBundleIconFile": "Nova",
        "CFBundlePackageType": "APPL",
        "LSMinimumSystemVersion": "12.0",
        "NSMicrophoneUsageDescription": "NOVA utilise le micro pour écouter les commandes vocales.",
    }

    with (contents / "Info.plist").open("wb") as f:
        plistlib.dump(plist, f)

    write_launcher(macos / "nova", source_dir)

    return target


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", default=str(DEFAULT_APP_TARGET))
    parser.add_argument("--source", default=str(ROOT))
    parser.add_argument("--smoke-test", action="store_true")
    args = parser.parse_args()

    if args.smoke_test:
        print("BUILD_MACOS_APP_SMOKE_TEST_OK")
        return 0

    app = create_app_bundle(Path(args.target), Path(args.source))
    print("NOVA_APP_CREATED =", app)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
