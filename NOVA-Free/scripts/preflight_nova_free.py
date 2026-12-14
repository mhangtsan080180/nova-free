#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path


LOG_DIR = Path.home() / "Library" / "Logs" / "NOVA"
LOG_FILE = LOG_DIR / "preflight.log"

MIN_PYTHON = (3, 10)


def run_capture(command: list[str]) -> tuple[int, str, str]:
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        return result.returncode, result.stdout.strip(), result.stderr.strip()
    except Exception as exc:
        return 99, "", str(exc)


def check_python() -> dict:
    python = shutil.which("python3")

    if not python:
        return {
            "ok": False,
            "fatal": True,
            "path": "",
            "version": "",
            "message": "Python 3 est introuvable.",
            "fix": "Installe Python 3 depuis python.org ou via Homebrew.",
        }

    code, out, err = run_capture([
        python,
        "-c",
        "import sys; print('.'.join(map(str, sys.version_info[:3])))",
    ])

    if code != 0:
        return {
            "ok": False,
            "fatal": True,
            "path": python,
            "version": "",
            "message": "Python 3 est présent mais ne répond pas correctement.",
            "fix": err or "Réinstalle Python 3.",
        }

    version_parts = tuple(int(x) for x in out.split(".")[:3])
    ok = version_parts >= MIN_PYTHON

    return {
        "ok": ok,
        "fatal": not ok,
        "path": python,
        "version": out,
        "message": "Python 3 détecté." if ok else "Version Python trop ancienne.",
        "fix": "" if ok else "Installe Python 3.10 ou plus récent.",
    }


def check_tkinter(python_path: str) -> dict:
    if not python_path:
        return {
            "ok": False,
            "fatal": False,
            "message": "Tkinter non vérifié car Python 3 est absent.",
            "fix": "Installe Python 3 avec Tkinter.",
        }

    code, _out, err = run_capture([
        python_path,
        "-c",
        "import tkinter; print('TK_OK')",
    ])

    ok = code == 0

    return {
        "ok": ok,
        "fatal": False,
        "message": "Tkinter disponible." if ok else "Tkinter indisponible.",
        "fix": "" if ok else (err or "Installe une version Python incluant Tkinter."),
    }


def check_homebrew() -> dict:
    brew = shutil.which("brew")

    if not brew:
        return {
            "ok": False,
            "fatal": False,
            "path": "",
            "message": "Homebrew est absent.",
            "fix": "Le vocal peut nécessiter Homebrew pour installer portaudio et libsndfile.",
        }

    code, out, err = run_capture([brew, "--version"])

    return {
        "ok": code == 0,
        "fatal": False,
        "path": brew,
        "version": out.splitlines()[0] if out else "",
        "message": "Homebrew détecté." if code == 0 else "Homebrew est présent mais ne répond pas.",
        "fix": "" if code == 0 else err,
    }


def check_brew_formula(formula: str) -> dict:
    brew = shutil.which("brew")

    if not brew:
        return {
            "ok": False,
            "fatal": False,
            "formula": formula,
            "message": f"{formula} non vérifié car Homebrew est absent.",
            "fix": f"Installer Homebrew ou installer {formula} autrement.",
        }

    code, out, _err = run_capture([brew, "--prefix", formula])

    return {
        "ok": code == 0,
        "fatal": False,
        "formula": formula,
        "path": out if code == 0 else "",
        "message": f"{formula} installé." if code == 0 else f"{formula} absent.",
        "fix": "" if code == 0 else f"brew install {formula}",
    }


def check_directories() -> dict:
    user_apps = Path.home() / "Applications"
    system_apps = Path("/Applications")

    user_apps.mkdir(parents=True, exist_ok=True)

    user_writable = os.access(user_apps, os.W_OK)
    system_writable = os.access(system_apps, os.W_OK)

    return {
        "ok": user_writable,
        "fatal": not user_writable,
        "user_applications": str(user_apps),
        "user_applications_writable": user_writable,
        "system_applications": str(system_apps),
        "system_applications_writable": system_writable,
        "message": "~/Applications disponible." if user_writable else "~/Applications non inscriptible.",
        "fix": "" if user_writable else "Corrige les permissions de ~/Applications.",
    }


def build_report() -> dict:
    python_status = check_python()

    report = {
        "timestamp": datetime.now().isoformat(),
        "system": {
            "platform": platform.system(),
            "macos": platform.mac_ver()[0],
            "machine": platform.machine(),
        },
        "checks": {
            "macos": {
                "ok": platform.system() == "Darwin",
                "fatal": platform.system() != "Darwin",
                "message": "macOS détecté." if platform.system() == "Darwin" else "Ce pack est prévu pour macOS.",
                "fix": "" if platform.system() == "Darwin" else "Utilise un Mac.",
            },
            "python": python_status,
            "tkinter": check_tkinter(python_status.get("path", "")),
            "homebrew": check_homebrew(),
            "portaudio": check_brew_formula("portaudio"),
            "libsndfile": check_brew_formula("libsndfile"),
            "directories": check_directories(),
            "microphone_permission": {
                "ok": None,
                "fatal": False,
                "message": "Permission micro à valider au premier lancement de NOVA.",
                "fix": "macOS demandera l'autorisation micro si nécessaire.",
            },
            "accessibility_permission": {
                "ok": None,
                "fatal": False,
                "message": "Permission Accessibilité possiblement nécessaire pour contrôler les apps.",
                "fix": "Réglages Système > Confidentialité et sécurité > Accessibilité.",
            },
        },
    }

    fatal_errors = []
    warnings = []

    for name, check in report["checks"].items():
        if check.get("fatal") and not check.get("ok"):
            fatal_errors.append(name)
        elif check.get("ok") is False:
            warnings.append(name)

    report["summary"] = {
        "fatal_errors": fatal_errors,
        "warnings": warnings,
        "install_can_continue": not fatal_errors,
    }

    return report


def write_log(report: dict) -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    LOG_FILE.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")


def print_human(report: dict) -> None:
    print("=== NOVA FREE PREFLIGHT V2 ===")
    print("macOS =", report["system"]["macos"])
    print("machine =", report["system"]["machine"])
    print("")

    for name, check in report["checks"].items():
        status = "OK" if check.get("ok") is True else "WARN" if check.get("ok") is False else "INFO"
        if check.get("fatal") and check.get("ok") is False:
            status = "FATAL"

        print(f"[{status}] {name}: {check.get('message', '')}")

        if check.get("fix"):
            print(f"      action: {check.get('fix')}")

    print("")
    print("install_can_continue =", report["summary"]["install_can_continue"])
    print("fatal_errors =", ", ".join(report["summary"]["fatal_errors"]) or "none")
    print("warnings =", ", ".join(report["summary"]["warnings"]) or "none")
    print("log =", LOG_FILE)

    if report["summary"]["install_can_continue"]:
        print("NOVA_FREE_PREFLIGHT_OK")
    else:
        print("NOVA_FREE_PREFLIGHT_FATAL")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--smoke-test", action="store_true")
    args = parser.parse_args()

    if args.smoke_test:
        print("NOVA_FREE_PREFLIGHT_SMOKE_TEST_OK")
        return 0

    report = build_report()
    write_log(report)

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print_human(report)

    return 0 if report["summary"]["install_can_continue"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
