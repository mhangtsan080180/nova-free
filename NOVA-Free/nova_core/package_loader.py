from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PACKAGES_DIR = ROOT / "packages"

PACKAGE_NAME_PATTERN = re.compile(r"^[a-z][a-z0-9_]{2,80}$")
VERSION_PATTERN = re.compile(r"^\d+\.\d+\.\d+(?:[-+][a-zA-Z0-9._-]+)?$")


def _error(code: str, message: str, **extra: Any) -> dict[str, Any]:
    payload = {
        "status": "error",
        "code": code,
        "message": message,
    }
    payload.update(extra)
    return payload


def normalize_package_dir(packages_dir: str | Path | None = None) -> Path:
    if packages_dir is None:
        return DEFAULT_PACKAGES_DIR

    return Path(packages_dir).expanduser().resolve()


def validate_package_manifest(manifest: dict[str, Any]) -> dict[str, Any]:
    """Valide un manifest de package NOVA.

    V1.9.3 reste volontairement lecture seule :
    - aucune exécution de code externe ;
    - aucune importation dynamique ;
    - validation structurelle uniquement.
    """
    if not isinstance(manifest, dict):
        return _error(
            "MANIFEST_NOT_DICT",
            "Le manifest doit être un objet JSON.",
        )

    package = str(manifest.get("package", "") or "").strip()
    version = str(manifest.get("version", "") or "").strip()
    tools = manifest.get("tools")

    if not package:
        return _error(
            "PACKAGE_NAME_MISSING",
            "Le champ package est obligatoire.",
        )

    if not PACKAGE_NAME_PATTERN.match(package):
        return _error(
            "PACKAGE_NAME_INVALID",
            "Le nom du package doit être en snake_case lisible.",
            package=package,
        )

    if not version:
        return _error(
            "PACKAGE_VERSION_MISSING",
            "Le champ version est obligatoire.",
            package=package,
        )

    if not VERSION_PATTERN.match(version):
        return _error(
            "PACKAGE_VERSION_INVALID",
            "La version doit respecter un format du type 1.0.0.",
            package=package,
            version=version,
        )

    if not isinstance(tools, list):
        return _error(
            "PACKAGE_TOOLS_NOT_LIST",
            "Le champ tools doit être une liste.",
            package=package,
        )

    normalized_tools: list[dict[str, Any]] = []

    for index, item in enumerate(tools):
        if isinstance(item, str):
            tool_name = item.strip()
            tool_manifest = {
                "name": tool_name,
                "risk": "unknown",
                "permissions": [],
            }

        elif isinstance(item, dict):
            tool_name = str(item.get("name", "") or "").strip()
            tool_manifest = dict(item)
            tool_manifest["name"] = tool_name
            tool_manifest.setdefault("risk", "unknown")
            tool_manifest.setdefault("permissions", [])

        else:
            return _error(
                "PACKAGE_TOOL_INVALID",
                "Chaque tool doit être une chaîne ou un objet.",
                package=package,
                index=index,
            )

        if not tool_name:
            return _error(
                "PACKAGE_TOOL_NAME_MISSING",
                "Chaque tool doit avoir un nom.",
                package=package,
                index=index,
            )

        if not isinstance(tool_manifest.get("permissions"), list):
            return _error(
                "PACKAGE_TOOL_PERMISSIONS_INVALID",
                "Les permissions d'un tool doivent être une liste.",
                package=package,
                tool=tool_name,
            )

        normalized_tools.append(tool_manifest)

    return {
        "status": "ok",
        "package": package,
        "version": version,
        "display_name": str(manifest.get("display_name", package) or package),
        "description": str(manifest.get("description", "") or ""),
        "requires_license": bool(manifest.get("requires_license", False)),
        "status_value": str(manifest.get("status", "free") or "free"),
        "risk_level": str(manifest.get("risk_level", "unknown") or "unknown"),
        "permissions": manifest.get("permissions", [])
        if isinstance(manifest.get("permissions", []), list)
        else [],
        "tools": normalized_tools,
        "tools_count": len(normalized_tools),
        "raw_manifest": manifest,
    }


def load_package_manifest(package_path: str | Path) -> dict[str, Any]:
    package_path = Path(package_path).expanduser().resolve()
    manifest_path = package_path / "manifest.json"

    if not package_path.exists():
        return _error(
            "PACKAGE_DIR_NOT_FOUND",
            "Le dossier du package est introuvable.",
            package_path=str(package_path),
        )

    if not package_path.is_dir():
        return _error(
            "PACKAGE_PATH_NOT_DIR",
            "Le chemin du package doit être un dossier.",
            package_path=str(package_path),
        )

    if not manifest_path.exists():
        return _error(
            "MANIFEST_NOT_FOUND",
            "manifest.json introuvable dans le package.",
            package_path=str(package_path),
            manifest_path=str(manifest_path),
        )

    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return _error(
            "MANIFEST_JSON_INVALID",
            "manifest.json n'est pas un JSON valide.",
            package_path=str(package_path),
            manifest_path=str(manifest_path),
            error=str(exc),
        )

    validation = validate_package_manifest(data)
    validation["package_path"] = str(package_path)
    validation["manifest_path"] = str(manifest_path)

    return validation


def discover_local_packages(
    packages_dir: str | Path | None = None,
    include_errors: bool = True,
) -> list[dict[str, Any]]:
    """Découvre les packages locaux dans packages/.

    Contrat V1.9.3 :
    - lit uniquement les manifest.json ;
    - n'importe aucun code ;
    - n'exécute aucun tool ;
    - retourne les packages valides et, par défaut, les erreurs structurelles.
    """
    base = normalize_package_dir(packages_dir)

    if not base.exists():
        return []

    if not base.is_dir():
        return [
            _error(
                "PACKAGES_PATH_NOT_DIR",
                "Le chemin packages doit être un dossier.",
                packages_dir=str(base),
            )
        ] if include_errors else []

    results: list[dict[str, Any]] = []

    for item in sorted(base.iterdir(), key=lambda p: p.name.lower()):
        if item.name.startswith("."):
            continue

        if not item.is_dir():
            continue

        manifest = load_package_manifest(item)

        if manifest.get("status") == "ok" or include_errors:
            results.append(manifest)

    return results


def get_local_package(
    package_name: str,
    packages_dir: str | Path | None = None,
) -> dict[str, Any] | None:
    wanted = str(package_name or "").strip()

    if not wanted:
        return None

    for package in discover_local_packages(packages_dir, include_errors=False):
        if package.get("package") == wanted:
            return package

    return None
