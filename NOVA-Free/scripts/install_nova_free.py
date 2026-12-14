#!/usr/bin/env python3
from __future__ import annotations

import argparse
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

# When this file is launched directly from Finder / .command,
# Python puts scripts/ in sys.path, not the project root.
# We must add ROOT so imports like scripts.build_macos_app work.
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

DEFAULT_INSTALL_DIR = Path.home() / "Applications" / "NOVA-Free"
DEFAULT_APP_TARGET = Path("/Applications/NOVA.app")


EXCLUDE_DIRS = {
    ".git",
    ".venv",
    "__pycache__",
    ".pytest_cache",
    "_archives",
    "_audits",
    "dist",
    "release",
    "logs",
    "workspace",
}

EXCLUDE_FILES = {
    ".env",
    "api_tasks.json",
    ".DS_Store",
}



def run_preflight() -> None:
    from scripts.preflight_nova_free import build_report, print_human, write_log

    report = build_report()
    write_log(report)
    print_human(report)

    if not report.get("summary", {}).get("install_can_continue", False):
        show_dialog("NOVA Free ne peut pas être installé : dépendance obligatoire manquante.")
        raise SystemExit("NOVA_FREE_PREFLIGHT_FATAL")


def run(cmd: list[str], cwd: Path | None = None, allow_fail: bool = False) -> subprocess.CompletedProcess[str]:
    print("+", " ".join(cmd))
    result = subprocess.run(cmd, cwd=str(cwd) if cwd else None, text=True)

    if result.returncode != 0 and not allow_fail:
        raise SystemExit(result.returncode)

    return result


def show_dialog(message: str) -> None:
    osascript = shutil.which("osascript")
    if not osascript:
        return

    subprocess.run(
        [osascript, "-e", f'display dialog "{message}" buttons {{"OK"}} with icon note'],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )


def check_macos() -> None:
    if platform.system() != "Darwin":
        raise SystemExit("ERROR: NOVA Free Installer est prévu pour macOS.")


def copy_source(source: Path, target: Path) -> Path:
    source = source.resolve()
    target = target.expanduser().resolve()

    if source == target:
        return target

    target.mkdir(parents=True, exist_ok=True)

    for item in source.iterdir():
        if item.name in EXCLUDE_DIRS or item.name in EXCLUDE_FILES:
            continue

        dst = target / item.name

        if item.is_dir():
            if dst.exists():
                shutil.rmtree(dst)
            shutil.copytree(item, dst, ignore=ignore_runtime)
        else:
            shutil.copy2(item, dst)

    return target


def ignore_runtime(_dir: str, names: list[str]) -> set[str]:
    ignored: set[str] = set()

    for name in names:
        if name in EXCLUDE_DIRS or name in EXCLUDE_FILES:
            ignored.add(name)
        if name.endswith(".pyc"):
            ignored.add(name)
        if name.endswith(".zip"):
            ignored.add(name)
        if name.endswith(".dmg"):
            ignored.add(name)

    return ignored


def ensure_system_dependencies() -> None:
    brew = shutil.which("brew")

    if not brew:
        print("INFO: Homebrew introuvable. Les dépendances Python seront installées.")
        print("INFO: Si le micro échoue, installe Homebrew puis relance l’installateur.")
        return

    run([brew, "install", "portaudio", "libsndfile"], allow_fail=True)


def ensure_venv(install_dir: Path) -> Path:
    python = shutil.which("python3")

    if not python:
        show_dialog("Python 3 est introuvable. Installe Python 3 puis relance NOVA Free Installer.")
        raise SystemExit("ERROR: python3 introuvable.")

    venv = install_dir / ".venv"

    if not venv.exists():
        run([python, "-m", "venv", str(venv)])

    py = venv / "bin" / "python3"

    if not py.exists():
        raise SystemExit("ERROR: environnement Python NOVA invalide.")

    return py


def install_python_dependencies(install_dir: Path, python_bin: Path) -> None:
    requirements = install_dir / "requirements-free.txt"

    if not requirements.exists():
        raise SystemExit("ERROR: requirements-free.txt introuvable.")

    run([str(python_bin), "-m", "pip", "install", "--upgrade", "pip", "setuptools", "wheel"])
    run([str(python_bin), "-m", "pip", "install", "-r", str(requirements)])






def build_app(install_dir: Path, app_target: Path) -> Path:
    from scripts.build_macos_app import create_app_bundle

    target = app_target

    try:
        return create_app_bundle(target, install_dir)
    except PermissionError:
        user_target = Path.home() / "Applications" / "NOVA.app"
        return create_app_bundle(user_target, install_dir)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--install", action="store_true")
    parser.add_argument("--source", default=str(ROOT))
    parser.add_argument("--install-dir", default=str(DEFAULT_INSTALL_DIR))
    parser.add_argument("--app-target", default=str(DEFAULT_APP_TARGET))
    parser.add_argument("--skip-system-deps", action="store_true")
    parser.add_argument("--no-dialog", action="store_true")
    parser.add_argument("--skip-preflight", action="store_true")
    parser.add_argument("--smoke-test", action="store_true")
    parser.add_argument("--check-imports", action="store_true")
    args = parser.parse_args()

    if args.smoke_test:
        print("INSTALL_NOVA_FREE_SMOKE_TEST_OK")
        return 0

    if args.check_imports:
        from scripts.build_macos_app import create_app_bundle

        if not callable(create_app_bundle):
            raise SystemExit("ERROR_CREATE_APP_BUNDLE_NOT_CALLABLE")

        print("INSTALL_NOVA_FREE_IMPORTS_OK")
        return 0

    check_macos()

    if not args.skip_preflight:
        run_preflight()

    source = Path(args.source)
    install_dir = copy_source(source, Path(args.install_dir))

    if not args.skip_system_deps:
        ensure_system_dependencies()

    py = ensure_venv(install_dir)
    install_python_dependencies(install_dir, py)
    app = build_app(install_dir, Path(args.app_target))

    print("")
    print("NOVA_FREE_INSTALL_OK")
    print("INSTALL_DIR =", install_dir)
    print("APP =", app)
    print("")
    print("Tu peux maintenant lancer NOVA depuis le Finder / Applications.")

    if not args.no_dialog:
        show_dialog("NOVA Free est installé. Tu peux lancer NOVA depuis Applications.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
