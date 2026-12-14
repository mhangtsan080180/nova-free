from __future__ import annotations


def can_handle_project_factory_command(command: str) -> bool:
    try:
        from tools.app_profile_router import should_default_to_vscode_project_factory

        return bool(should_default_to_vscode_project_factory(command))
    except Exception:
        return False


def build_project_factory_tool_plan(command: str) -> dict | None:
    raw = str(command or "").strip()

    if not can_handle_project_factory_command(raw):
        return None

    try:
        from tools.app_profile_router import resolve_app_profile_goal_plan

        plan = resolve_app_profile_goal_plan(raw)
    except Exception:
        return None

    if not isinstance(plan, dict):
        return None

    plan = dict(plan)
    plan.setdefault("tool_module", "project_factory_tools")
    plan.setdefault("tool_handler", "build_project_factory_tool_plan")
    plan.setdefault("auto_normalized", "project_factory_tools_plan_v1")

    return plan

