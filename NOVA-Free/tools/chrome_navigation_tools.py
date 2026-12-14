from __future__ import annotations

import re


def can_handle_chrome_navigation_command(command: str) -> bool:
    raw = str(command or "").strip()
    n = raw.lower().strip(" .,!?:;")

    if not raw:
        return False

    terms = (
        "observe",
        "regarde",
        "analyse",
        "analyser",
        "retour",
        "retour arrière",
        "retour arriere",
        "accueil",
        "descends",
        "descend",
        "remonte",
        "scroll",
        "page active",
        "onglet actif",
    )

    return any(term in n for term in terms)


def build_chrome_navigation_tool_plan(command: str) -> dict | None:
    raw = str(command or "").strip()
    n = raw.lower().strip(" .,!?:;")

    if not can_handle_chrome_navigation_command(raw):
        return None

    if re.search(r"^(retour|retour arrière|retour arriere|reviens en arrière|reviens en arriere|page précédente|page precedente)$", n):
        return {
            "goal": raw,
            "tool_module": "chrome_navigation_tools",
            "tool_handler": "build_chrome_navigation_tool_plan",
            "steps": [
                {
                    "action": "chrome_navigation_back",
                    "text": "",
                    "url": "",
                    "command": "",
                    "limit": 80,
                }
            ],
            "auto_normalized": "chrome_navigation_tools_back_v1",
        }

    if re.search(r"^(accueil|retour accueil|retour à l['’]?accueil|retour a l['’]?accueil)$", n):
        return {
            "goal": raw,
            "tool_module": "chrome_navigation_tools",
            "tool_handler": "build_chrome_navigation_tool_plan",
            "steps": [
                {
                    "action": "chrome_navigation_home",
                    "text": "",
                    "url": "",
                    "command": "",
                    "limit": 80,
                }
            ],
            "auto_normalized": "chrome_navigation_tools_home_v1",
        }

    if any(term in n for term in ("descends", "descend", "scroll down", "plus bas")):
        direction = "down"
    elif any(term in n for term in ("remonte", "scroll up", "plus haut")):
        direction = "up"
    else:
        direction = ""

    if direction:
        return {
            "goal": raw,
            "tool_module": "chrome_navigation_tools",
            "tool_handler": "build_chrome_navigation_tool_plan",
            "steps": [
                {
                    "action": "chrome_scroll_and_observe",
                    "direction": direction,
                    "pixels": 1000,
                    "limit": 80,
                    "text": "",
                    "url": "",
                    "command": "",
                }
            ],
            "auto_normalized": "chrome_navigation_tools_scroll_v1",
        }

    web_observe_terms = (
        "page",
        "onglet",
        "chrome",
        "navigateur",
        "site",
        "choix",
        "liens",
    )

    if any(term in n for term in web_observe_terms):
        action = "chrome_list_visible_ui_choices"
        auto = "chrome_navigation_tools_observe_web_v1"
    else:
        action = "observe_active_context"
        auto = "chrome_navigation_tools_observe_active_context_v1"

    return {
        "goal": raw,
        "tool_module": "chrome_navigation_tools",
        "tool_handler": "build_chrome_navigation_tool_plan",
        "steps": [
            {
                "action": action,
                "context": raw,
                "text": "",
                "url": "",
                "command": "",
                "limit": 80,
                "session_guard": False,
            }
        ],
        "auto_normalized": auto,
    }

