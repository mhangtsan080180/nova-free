from __future__ import annotations


def can_handle_wordpress_command(command: str) -> bool:
    try:
        from tools.complex_project_builder import detect_non_python_project_family

        return detect_non_python_project_family(command) == "wordpress_plugin"
    except Exception:
        return False


def build_wordpress_tool_plan(command: str) -> dict | None:
    raw = str(command or "").strip()

    if not can_handle_wordpress_command(raw):
        return None

    try:
        from tools.app_profile_router import resolve_app_profile_goal_plan

        plan = resolve_app_profile_goal_plan(raw)
    except Exception:
        return None

    if not isinstance(plan, dict):
        return None

    plan = dict(plan)
    plan.setdefault("tool_module", "wordpress_tools")
    plan.setdefault("tool_handler", "build_wordpress_tool_plan")
    plan.setdefault("auto_normalized", "wordpress_tools_plan_v1")

    return plan

