from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Any

from nova_core.package_loader import discover_local_packages
from nova_core.tool_registry import list_registered_tools


def _normalize_tool_manifest(tool: dict[str, Any]) -> dict[str, Any]:
    return {
        "name": str(tool.get("name", "") or "").strip(),
        "package": str(tool.get("package", "") or "").strip(),
        "description": str(tool.get("description", "") or ""),
        "risk": str(tool.get("risk", "unknown") or "unknown"),
        "status": str(tool.get("status", "free") or "free"),
        "permissions": tool.get("permissions", [])
        if isinstance(tool.get("permissions", []), list)
        else [],
        "confirmation_required": bool(tool.get("confirmation_required", False)),
        "source": "core_registry",
    }


def _empty_package_summary(package_name: str, source: str) -> dict[str, Any]:
    return {
        "package": package_name,
        "source": source,
        "status": "ok",
        "status_value": "free",
        "display_name": package_name,
        "description": "",
        "version": "internal",
        "requires_license": False,
        "risk_level": "unknown",
        "permissions": [],
        "tools": [],
        "tools_count": 0,
    }


def build_core_registry_inventory() -> list[dict[str, Any]]:
    """Construit l'inventaire des packages internes déclarés dans tool_registry.py."""
    grouped: dict[str, dict[str, Any]] = {}

    for tool in list_registered_tools():
        normalized = _normalize_tool_manifest(tool)

        tool_name = normalized["name"]
        package_name = normalized["package"]

        if not tool_name or not package_name:
            continue

        if package_name not in grouped:
            grouped[package_name] = _empty_package_summary(
                package_name,
                "core_registry",
            )

        package = grouped[package_name]
        package["tools"].append(normalized)
        package["tools_count"] = len(package["tools"])

        if normalized["status"] == "pro":
            package["status_value"] = "pro"
            package["requires_license"] = True

        if normalized["risk"] == "high":
            package["risk_level"] = "high"
        elif normalized["risk"] == "medium" and package["risk_level"] not in {"high"}:
            package["risk_level"] = "medium"
        elif package["risk_level"] == "unknown":
            package["risk_level"] = normalized["risk"]

        for permission in normalized["permissions"]:
            if permission not in package["permissions"]:
                package["permissions"].append(permission)

    return [
        grouped[name]
        for name in sorted(grouped)
    ]


def build_local_packages_inventory(
    packages_dir: str | Path | None = None,
    include_errors: bool = True,
) -> list[dict[str, Any]]:
    """Retourne les packages locaux lus depuis packages/.

    Cette fonction repose sur package_loader.py.
    Elle ne doit pas importer ni exécuter de code de package.
    """
    local_packages = discover_local_packages(
        packages_dir=packages_dir,
        include_errors=include_errors,
    )

    inventory: list[dict[str, Any]] = []

    for package in local_packages:
        item = dict(package)
        item["source"] = "local_package"
        item.setdefault("tools", [])
        item.setdefault("tools_count", len(item.get("tools", [])))
        item.setdefault("requires_license", False)
        item.setdefault("status_value", "free")
        item.setdefault("risk_level", "unknown")
        item.setdefault("permissions", [])
        inventory.append(item)

    return inventory


def build_package_inventory(
    packages_dir: str | Path | None = None,
    include_errors: bool = True,
) -> dict[str, Any]:
    """Construit l'inventaire complet des capacités NOVA.

    V1.9.4 :
    - inventaire uniquement ;
    - aucun chargement dynamique ;
    - aucune exécution de code externe ;
    - pont entre tool_registry.py et package_loader.py.
    """
    core_packages = build_core_registry_inventory()
    local_packages = build_local_packages_inventory(
        packages_dir=packages_dir,
        include_errors=include_errors,
    )

    all_packages = core_packages + local_packages

    valid_packages = [
        item
        for item in all_packages
        if item.get("status") == "ok"
    ]

    broken_packages = [
        item
        for item in all_packages
        if item.get("status") == "error"
    ]

    tools_by_package: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for package in valid_packages:
        package_name = str(package.get("package", "") or "").strip()

        if not package_name:
            continue

        for tool in package.get("tools", []):
            if isinstance(tool, dict):
                tools_by_package[package_name].append(dict(tool))
            elif isinstance(tool, str):
                tools_by_package[package_name].append({
                    "name": tool,
                    "risk": "unknown",
                    "permissions": [],
                    "source": package.get("source", "unknown"),
                })

    total_tools = sum(
        len(tools)
        for tools in tools_by_package.values()
    )

    pro_packages = [
        item
        for item in valid_packages
        if item.get("requires_license") is True
        or item.get("status_value") == "pro"
    ]

    free_packages = [
        item
        for item in valid_packages
        if item not in pro_packages
    ]

    return {
        "status": "ok",
        "core_packages": core_packages,
        "local_packages": local_packages,
        "valid_packages": valid_packages,
        "broken_packages": broken_packages,
        "tools_by_package": dict(sorted(tools_by_package.items())),
        "counts": {
            "core_packages": len(core_packages),
            "local_packages": len(local_packages),
            "valid_packages": len(valid_packages),
            "broken_packages": len(broken_packages),
            "free_packages": len(free_packages),
            "pro_packages": len(pro_packages),
            "tools": total_tools,
        },
    }


def list_inventory_packages(
    packages_dir: str | Path | None = None,
    include_errors: bool = True,
) -> list[dict[str, Any]]:
    inventory = build_package_inventory(
        packages_dir=packages_dir,
        include_errors=include_errors,
    )

    return inventory["valid_packages"] + inventory["broken_packages"]


def get_inventory_package(
    package_name: str,
    packages_dir: str | Path | None = None,
) -> dict[str, Any] | None:
    wanted = str(package_name or "").strip()

    if not wanted:
        return None

    for package in list_inventory_packages(
        packages_dir=packages_dir,
        include_errors=True,
    ):
        if package.get("package") == wanted:
            return package

    return None
