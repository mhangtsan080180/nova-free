from __future__ import annotations

from importlib import import_module
from typing import Any


HANDLER_SPECS = [
    {
        "module": "tools.wordpress_tools",
        "can_handle": "can_handle_wordpress_command",
        "build_plan": "build_wordpress_tool_plan",
        "domain": "wordpress",
    },
    {
        "module": "tools.weather_tools",
        "can_handle": "can_handle_weather_command",
        "build_plan": "build_weather_tool_plan",
        "domain": "weather",
    },
    {
        "module": "tools.youtube_tools",
        "can_handle": "can_handle_youtube_command",
        "build_plan": "build_youtube_tool_plan",
        "domain": "youtube",
    },
    {
        "module": "tools.chrome_navigation_tools",
        "can_handle": "can_handle_chrome_navigation_command",
        "build_plan": "build_chrome_navigation_tool_plan",
        "domain": "chrome_navigation",
    },
    {
        "module": "tools.project_factory_tools",
        "can_handle": "can_handle_project_factory_command",
        "build_plan": "build_project_factory_tool_plan",
        "domain": "project_factory",
    },
]


def available_tool_handlers() -> list[dict[str, Any]]:
    handlers: list[dict[str, Any]] = []

    for spec in HANDLER_SPECS:
        item = dict(spec)

        try:
            module = import_module(spec["module"])
            can_handle = getattr(module, spec["can_handle"])
            build_plan = getattr(module, spec["build_plan"])

            item["status"] = "ok"
            item["can_handle_callable"] = callable(can_handle)
            item["build_plan_callable"] = callable(build_plan)
        except Exception as exc:
            item["status"] = "error"
            item["error"] = str(exc)
            item["can_handle_callable"] = False
            item["build_plan_callable"] = False

        handlers.append(item)

    return handlers


def dispatch_command_to_tool_plan(command: str) -> dict | None:
    raw = str(command or "").strip()

    if not raw:
        return None

    for spec in HANDLER_SPECS:
        try:
            module = import_module(spec["module"])
            can_handle = getattr(module, spec["can_handle"])
            build_plan = getattr(module, spec["build_plan"])

            if not can_handle(raw):
                continue

            plan = build_plan(raw)

            if isinstance(plan, dict):
                plan.setdefault("tool_dispatcher", "tools.tool_dispatcher")
                plan.setdefault("tool_domain", spec["domain"])
                return plan

        except Exception:
            continue

    return None

