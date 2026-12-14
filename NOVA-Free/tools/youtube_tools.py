from __future__ import annotations

import re
import urllib.parse


def can_handle_youtube_command(command: str) -> bool:
    raw = str(command or "").strip()
    n = raw.lower()

    if not raw:
        return False

    return "youtube" in n or "you tube" in n or "youtu.be" in n


def _clean_youtube_query(value: str) -> str:
    query = str(value or "").strip(" \t\n\r\"'«».,;:!?")
    query = re.sub(r"\s+", " ", query)
    return query.strip()


def _extract_youtube_search_query(command: str) -> str:
    raw = str(command or "").strip()

    patterns = [
        r"^(?:nova,?\s*)?(?:ouvre|ouvrir|va\s+sur|vas\s+sur)\s+youtube\s*,?\s*(?:et\s+)?(?:fais\s+une\s+)?(?:recherche|cherche|search)\s+(.+)$",
        r"^(?:nova,?\s*)?(?:recherche|cherche|search)\s+(?:sur|dans)\s+youtube\s+(.+)$",
        r"^(?:nova,?\s*)?(?:recherche|cherche|search)\s+youtube\s+(.+)$",
    ]

    for pattern in patterns:
        match = re.search(pattern, raw, flags=re.IGNORECASE)
        if match:
            return _clean_youtube_query(match.group(1))

    return ""


def build_youtube_tool_plan(command: str) -> dict | None:
    raw = str(command or "").strip()

    if not can_handle_youtube_command(raw):
        return None

    n = raw.lower()
    query = _extract_youtube_search_query(raw)

    if query:
        search_url = (
            "https://www.youtube.com/results?search_query="
            + urllib.parse.quote_plus(query)
        )

        return {
            "goal": raw,
            "tool_module": "youtube_tools",
            "tool_handler": "build_youtube_tool_plan",
            "steps": [
                {
                    "action": "open_app",
                    "app_name": "Google Chrome",
                    "text": "Google Chrome",
                    "url": "",
                    "command": "",
                },
                {
                    "action": "chrome_open_url",
                    "url": search_url,
                    "text": query,
                    "command": "",
                },
                {
                    "action": "chrome_list_visible_ui_choices",
                    "context": "youtube_search:" + query,
                    "url": "",
                    "command": "",
                    "limit": 80,
                    "session_guard": False,
                },
            ],
            "auto_normalized": "youtube_tools_search_plan_v1",
            "requires_user_choice": True,
        }

    if any(term in n for term in ("observe", "regarde", "analyse", "analyser")):
        return {
            "goal": raw,
            "tool_module": "youtube_tools",
            "tool_handler": "build_youtube_tool_plan",
            "steps": [
                {
                    "action": "chrome_focus_or_open_target_and_observe",
                    "target": "YouTube",
                    "text": "YouTube",
                    "url": "",
                    "command": "",
                    "limit": 80,
                }
            ],
            "auto_normalized": "youtube_tools_observe_plan_v1",
        }

    return {
        "goal": raw,
        "tool_module": "youtube_tools",
        "tool_handler": "build_youtube_tool_plan",
        "steps": [
            {
                "action": "open_app",
                "app_name": "Google Chrome",
                "text": "Google Chrome",
                "url": "",
                "command": "",
            },
            {
                "action": "chrome_open_url",
                "url": "https://www.youtube.com/",
                "text": "YouTube",
                "command": "",
            },
            {
                "action": "chrome_list_visible_ui_choices",
                "context": "youtube_home",
                "url": "",
                "command": "",
                "limit": 80,
                "session_guard": False,
            },
        ],
        "auto_normalized": "youtube_tools_open_plan_v1",
    }

