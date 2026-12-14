from __future__ import annotations

from typing import Any, Callable

from nova_core.permission_guard import guard_tool_execution


def _manifest(
    *,
    name: str,
    package: str,
    risk: str,
    permissions: list[str],
    status: str = "free",
    confirmation_required: bool = False,
    category: str = "general",
    description: str = "",
    legacy_fallback: bool = True,
) -> dict[str, Any]:
    return {
        "name": name,
        "package": package,
        "risk": risk,
        "permissions": permissions,
        "status": status,
        "confirmation_required": confirmation_required,
        "category": category,
        "description": description,
        "legacy_fallback": legacy_fallback,
        "compat": "nova>=1.9.1",
    }


REGISTERED_TOOLS: dict[str, dict[str, Any]] = {
    # =====================================================
    # Web basic
    # =====================================================
    "chrome_open_url": _manifest(
        name="chrome_open_url",
        package="nova_web_basic",
        risk="low",
        permissions=["chrome_control"],
        category="web",
        description="Ouvre une URL dans Google Chrome.",
    ),
    "observe_chrome": _manifest(
        name="observe_chrome",
        package="nova_web_basic",
        risk="low",
        permissions=["chrome_observe"],
        category="web",
        description="Observe Chrome via DOM visible.",
    ),
    "chrome_get_page_text": _manifest(
        name="chrome_get_page_text",
        package="nova_web_basic",
        risk="low",
        permissions=["chrome_observe"],
        category="web",
        description="Lit le texte visible de la page Chrome active.",
    ),
    "chrome_click_text": _manifest(
        name="chrome_click_text",
        package="nova_web_basic",
        risk="medium",
        permissions=["chrome_control"],
        category="web",
        description="Clique un texte visible dans Chrome.",
    ),

    # =====================================================
    # Weather exception
    # =====================================================
    "get_weather_forecast": _manifest(
        name="get_weather_forecast",
        package="nova_weather_basic",
        risk="low",
        permissions=["network_weather"],
        category="weather",
        description="Retourne une météo structurée via Open-Meteo.",
        legacy_fallback=False,
    ),

    # =====================================================
    # YouTube package
    # =====================================================
    "chrome_open_youtube_best_watch_url": _manifest(
        name="chrome_open_youtube_best_watch_url",
        package="nova_youtube_basic",
        risk="medium",
        permissions=["chrome_control", "media_control"],
        category="youtube",
        description="Ouvre le meilleur vrai résultat YouTube /watch.",
        legacy_fallback=False,
    ),
    "chrome_click_youtube_best_result": _manifest(
        name="chrome_click_youtube_best_result",
        package="nova_youtube_basic",
        risk="medium",
        permissions=["chrome_control", "media_control"],
        category="youtube",
        description="Sélectionne le meilleur vrai résultat vidéo YouTube.",
        legacy_fallback=False,
    ),
    "chrome_click_first_youtube_video": _manifest(
        name="chrome_click_first_youtube_video",
        package="nova_youtube_basic",
        risk="medium",
        permissions=["chrome_control", "media_control"],
        category="youtube",
        description="Clique la première vraie vidéo YouTube visible.",
        legacy_fallback=False,
    ),
    "chrome_list_youtube_watch_candidates": _manifest(
        name="chrome_list_youtube_watch_candidates",
        package="nova_youtube_basic",
        risk="low",
        permissions=["chrome_observe"],
        category="youtube",
        description="Liste les meilleurs candidats vidéo YouTube.",
        legacy_fallback=False,
    ),
    "chrome_open_youtube_choice": _manifest(
        name="chrome_open_youtube_choice",
        package="nova_youtube_basic",
        risk="medium",
        permissions=["chrome_control", "media_control"],
        category="youtube",
        description="Ouvre un choix YouTube mémorisé.",
        legacy_fallback=False,
    ),
    "chrome_verify_youtube_video_started": _manifest(
        name="chrome_verify_youtube_video_started",
        package="nova_youtube_basic",
        risk="low",
        permissions=["chrome_observe", "media_control"],
        category="youtube",
        description="Vérifie qu'une vidéo YouTube est lancée.",
        legacy_fallback=False,
    ),
    "chrome_pause_media": _manifest(
        name="chrome_pause_media",
        package="nova_youtube_basic",
        risk="medium",
        permissions=["media_control"],
        category="youtube",
        description="Met en pause le média actif.",
        legacy_fallback=False,
    ),
    "chrome_resume_media": _manifest(
        name="chrome_resume_media",
        package="nova_youtube_basic",
        risk="medium",
        permissions=["media_control"],
        category="youtube",
        description="Relance le média actif.",
        legacy_fallback=False,
    ),
    "chrome_resume_media_and_observe": _manifest(
        name="chrome_resume_media_and_observe",
        package="nova_youtube_basic",
        risk="medium",
        permissions=["media_control", "chrome_observe"],
        category="youtube",
        description="Relance le média actif puis observe le contexte.",
        legacy_fallback=False,
    ),

    # =====================================================
    # App basic
    # =====================================================
    "open_app": _manifest(
        name="open_app",
        package="nova_app_basic",
        risk="low",
        permissions=["app_control"],
        category="app",
        description="Ouvre une application macOS.",
    ),

    # =====================================================
    # Dev basic
    # =====================================================
    "write_file": _manifest(
        name="write_file",
        package="nova_dev_basic",
        risk="medium",
        permissions=["workspace_write"],
        category="dev",
        description="Écrit un fichier dans le workspace.",
    ),
    "read_file": _manifest(
        name="read_file",
        package="nova_dev_basic",
        risk="low",
        permissions=["workspace_read"],
        category="dev",
        description="Lit un fichier du workspace.",
    ),
    "list_workspace": _manifest(
        name="list_workspace",
        package="nova_dev_basic",
        risk="low",
        permissions=["workspace_read"],
        category="dev",
        description="Liste les fichiers du workspace.",
    ),

    # =====================================================
    # Terminal pro
    # =====================================================
    "run_shell": _manifest(
        name="run_shell",
        package="nova_terminal_pro",
        risk="high",
        permissions=["shell_exec"],
        status="pro",
        confirmation_required=True,
        category="terminal",
        description="Exécute une commande shell encadrée.",
    ),

# =====================================================
# Package inventory basic
# =====================================================
# NOVA_PACKAGE_INVENTORY_TOOLS_V1_9_5
"list_nova_packages": _manifest(
    name="list_nova_packages",
    package="nova_package_inventory_basic",
    risk="low",
    permissions=["package_inventory_read"],
    category="packages",
    description="Liste les packages NOVA connus par le registry et le loader local.",
    legacy_fallback=False,
),
"get_nova_package": _manifest(
    name="get_nova_package",
    package="nova_package_inventory_basic",
    risk="low",
    permissions=["package_inventory_read"],
    category="packages",
    description="Retourne le détail d'un package NOVA par nom.",
    legacy_fallback=False,
),
"list_nova_package_tools": _manifest(
    name="list_nova_package_tools",
    package="nova_package_inventory_basic",
    risk="low",
    permissions=["package_inventory_read"],
    category="packages",
    description="Liste les tools déclarés pour un package NOVA.",
    legacy_fallback=False,
),
}


def list_registered_tools() -> list[dict[str, Any]]:
    return [dict(item) for item in REGISTERED_TOOLS.values()]


def get_registered_tool_manifest(name: str) -> dict[str, Any] | None:
    manifest = REGISTERED_TOOLS.get(str(name or "").strip())
    return dict(manifest) if manifest else None


def _clean_arguments(arguments: dict[str, Any] | None) -> dict[str, Any]:
    clean = dict(arguments or {})
    clean.pop("_confirmed", None)
    return clean


def _call_registered_tool(name: str, arguments: dict[str, Any]) -> Any:
    args = _clean_arguments(arguments)

    if name == "chrome_open_url":
        from tools.browser_tools import chrome_open_url
        return chrome_open_url(args["url"])

    if name == "observe_chrome":
        from tools.chrome_dom_tools import observe_chrome
        return observe_chrome()

    if name == "chrome_get_page_text":
        from tools.browser_tools import chrome_get_page_text
        return chrome_get_page_text()

    if name == "chrome_click_text":
        from tools.chrome_dom_tools import chrome_click_text
        return chrome_click_text(args["text"])

    if name == "get_weather_forecast":
        from tools.weather_tools import get_weather_forecast
        return get_weather_forecast(
            location=args.get("location", args.get("text", "")),
            date_label=args.get("date_label", "aujourd'hui"),
        )

    if name == "chrome_open_youtube_best_watch_url":
        from tools.chrome_dom_tools import chrome_open_youtube_best_watch_url
        return chrome_open_youtube_best_watch_url(
            text=args.get("text", ""),
            allow_shorts=args.get("allow_shorts", False),
            prefer_long=args.get("prefer_long", True),
            timeout=args.get("timeout", 10),
            exclude_previous=args.get("exclude_previous", False),
        )

    if name == "chrome_click_youtube_best_result":
        from tools.chrome_dom_tools import chrome_click_youtube_best_result
        return chrome_click_youtube_best_result(
            text=args.get("text", ""),
            allow_shorts=args.get("allow_shorts", False),
            prefer_long=args.get("prefer_long", True),
            timeout=args.get("timeout", 10),
            exclude_previous=args.get("exclude_previous", False),
        )

    if name == "chrome_click_first_youtube_video":
        from tools.chrome_dom_tools import chrome_click_first_youtube_video
        return chrome_click_first_youtube_video(
            timeout=args.get("timeout", 10),
        )

    if name == "chrome_list_youtube_watch_candidates":
        from tools.chrome_dom_tools import chrome_list_youtube_watch_candidates
        return chrome_list_youtube_watch_candidates(
            text=args.get("text", ""),
            allow_shorts=args.get("allow_shorts", False),
            prefer_long=args.get("prefer_long", True),
            timeout=args.get("timeout", 10),
            limit=args.get("limit", 6),
        )

    if name == "chrome_open_youtube_choice":
        from tools.chrome_dom_tools import chrome_open_youtube_choice
        return chrome_open_youtube_choice(
            args.get("index", args.get("text", 1))
        )

    if name == "chrome_verify_youtube_video_started":
        from tools.chrome_dom_tools import chrome_verify_youtube_video_started
        return chrome_verify_youtube_video_started()

    if name == "chrome_pause_media":
        from tools.chrome_dom_tools import chrome_pause_media
        return chrome_pause_media()

    if name == "chrome_resume_media":
        from tools.chrome_dom_tools import chrome_resume_media
        return chrome_resume_media()

    if name == "chrome_resume_media_and_observe":
        from tools.chrome_dom_tools import chrome_resume_media_and_observe
        return chrome_resume_media_and_observe(
            limit=args.get("limit", 40)
        )

    if name == "open_app":
        from tools.mac_control_tools import open_app
        return open_app(args["app_name"])

    if name == "write_file":
        from tools.file_tools import write_file
        return write_file(args["path"], args["content"])

    if name == "read_file":
        from tools.file_tools import read_file
        return read_file(args["path"])

    if name == "list_workspace":
        from tools.file_tools import list_workspace
        return list_workspace()

    if name == "run_shell":
        from tools.shell_tools import run_shell
        return run_shell(args["command"])


    # NOVA_PACKAGE_INVENTORY_CALLS_V1_9_5
    if name == "list_nova_packages":
        from nova_core.package_inventory import list_inventory_packages

        include_errors = args.get("include_errors", True)
        source_filter = str(args.get("source", "") or "").strip()
        status_filter = str(args.get("status", "") or "").strip()

        packages = list_inventory_packages(include_errors=include_errors)

        if source_filter:
            packages = [
                item
                for item in packages
                if str(item.get("source", "") or "") == source_filter
            ]

        if status_filter:
            packages = [
                item
                for item in packages
                if str(item.get("status_value", item.get("status", "")) or "") == status_filter
            ]

        return {
            "status": "NOVA_PACKAGES_LIST_OK",
            "packages_count": len(packages),
            "packages": packages,
        }

    if name == "get_nova_package":
        from nova_core.package_inventory import get_inventory_package

        package_name = str(
            args.get("package", args.get("package_name", args.get("name", args.get("text", ""))))
            or ""
        ).strip()

        if not package_name:
            return {
                "status": "NOVA_PACKAGE_NEEDS_NAME",
                "message": "Indique le nom du package NOVA à afficher.",
            }

        package = get_inventory_package(package_name)

        if not package:
            return {
                "status": "NOVA_PACKAGE_NOT_FOUND",
                "package": package_name,
            }

        return {
            "status": "NOVA_PACKAGE_OK",
            "package": package,
        }

    if name == "list_nova_package_tools":
        from nova_core.package_inventory import build_package_inventory, get_inventory_package

        package_name = str(
            args.get("package", args.get("package_name", args.get("name", args.get("text", ""))))
            or ""
        ).strip()

        if not package_name:
            return {
                "status": "NOVA_PACKAGE_NEEDS_NAME",
                "message": "Indique le nom du package NOVA dont tu veux lister les tools.",
            }

        inventory = build_package_inventory()
        tools = inventory.get("tools_by_package", {}).get(package_name)

        if tools is None:
            package = get_inventory_package(package_name)

            if not package:
                return {
                    "status": "NOVA_PACKAGE_NOT_FOUND",
                    "package": package_name,
                }

            tools = package.get("tools", [])

        return {
            "status": "NOVA_PACKAGE_TOOLS_OK",
            "package": package_name,
            "tools_count": len(tools),
            "tools": tools,
        }

    raise KeyError(f"Registered tool has no callable: {name}")


def try_execute_registered_tool(
    name: str,
    arguments: dict[str, Any] | None = None,
) -> dict[str, Any]:
    tool_name = str(name or "").strip()
    arguments = dict(arguments or {})

    manifest = REGISTERED_TOOLS.get(tool_name)

    if not manifest:
        return {
            "handled": False,
            "reason": "tool_not_registered",
            "tool": tool_name,
        }

    guard = guard_tool_execution(tool_name, manifest, arguments)

    if not guard.get("allowed"):
        return {
            "handled": True,
            "tool": tool_name,
            "manifest": dict(manifest),
            "guard": guard,
            "result": (
                "TOOL_BLOCKED:"
                + tool_name
                + ":"
                + str(guard.get("reason", "blocked"))
            ),
        }

    try:
        result = _call_registered_tool(tool_name, arguments)
    except Exception as exc:
        if manifest.get("legacy_fallback", False):
            return {
                "handled": False,
                "reason": "registered_tool_failed_allow_legacy_fallback",
                "tool": tool_name,
                "error": str(exc),
            }

        return {
            "handled": True,
            "tool": tool_name,
            "manifest": dict(manifest),
            "guard": guard,
            "result": "TOOL_REGISTRY_ERROR:" + tool_name + ":" + str(exc),
        }

    return {
        "handled": True,
        "tool": tool_name,
        "manifest": dict(manifest),
        "guard": guard,
        "result": result,
    }
