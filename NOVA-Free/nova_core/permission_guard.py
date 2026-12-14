from __future__ import annotations

import os
from typing import Any


def permissions_enforced() -> bool:
    """Return True only when strict permission enforcement is explicitly enabled.

    V1.9.1 is intentionally passive by default so the legacy NOVA behavior
    is preserved during migration.
    """
    return str(os.getenv("NOVA_TOOL_ENFORCE_PERMISSIONS", "0")).strip() == "1"


def guard_tool_execution(
    tool_name: str,
    manifest: dict[str, Any],
    arguments: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate whether a registered tool can run.

    Passive mode:
    - always allows execution;
    - returns metadata for logs/future enforcement.

    Enforced mode:
    - blocks tools requiring confirmation unless `_confirmed=True`
      is provided in arguments.
    """
    arguments = dict(arguments or {})
    confirmation_required = bool(manifest.get("confirmation_required", False))

    if not permissions_enforced():
        return {
            "allowed": True,
            "mode": "passive",
            "tool": tool_name,
            "risk": manifest.get("risk", "unknown"),
            "permissions": manifest.get("permissions", []),
            "confirmation_required": confirmation_required,
            "reason": "permission_enforcement_disabled",
        }

    if confirmation_required and arguments.get("_confirmed") is not True:
        return {
            "allowed": False,
            "mode": "enforced",
            "tool": tool_name,
            "risk": manifest.get("risk", "unknown"),
            "permissions": manifest.get("permissions", []),
            "confirmation_required": True,
            "reason": "confirmation_required",
        }

    return {
        "allowed": True,
        "mode": "enforced",
        "tool": tool_name,
        "risk": manifest.get("risk", "unknown"),
        "permissions": manifest.get("permissions", []),
        "confirmation_required": confirmation_required,
        "reason": "allowed",
    }
