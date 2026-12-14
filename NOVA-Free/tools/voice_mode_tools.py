"""Gestion du mode vocal NOVA.

Modes disponibles :
- chat : discussion libre sans action système.
- applications : contrôle/observation des applications macOS.
- web : navigation Chrome et profils web.
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MEMORY_DIR = ROOT / "memory"
VOICE_MODE_FILE = MEMORY_DIR / "voice_mode.json"

ALLOWED_VOICE_MODES = {"chat", "applications", "web"}
DEFAULT_VOICE_MODE = "web"


def normalize_voice_mode(value: str = "") -> str:
    raw = str(value or "").strip().lower()

    aliases = {
        "application": "applications",
        "applications": "applications",
        "app": "applications",
        "apps": "applications",
        "desktop": "applications",
        "bureau": "applications",
        "chat": "chat",
        "conversation": "chat",
        "discussion": "chat",
        "web": "web",
        "chrome": "web",
        "navigateur": "web",
        "internet": "web",
    }

    return aliases.get(raw, "")


def get_voice_mode_data() -> dict:
    if VOICE_MODE_FILE.exists():
        try:
            data = json.loads(VOICE_MODE_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                mode = normalize_voice_mode(data.get("mode", ""))
                if mode in ALLOWED_VOICE_MODES:
                    data["mode"] = mode
                    return data
        except Exception:
            pass

    return {
        "mode": DEFAULT_VOICE_MODE,
        "updated_at": "",
        "source": "default",
    }


def get_voice_mode() -> str:
    data = get_voice_mode_data()
    mode = normalize_voice_mode(data.get("mode", ""))
    return mode if mode in ALLOWED_VOICE_MODES else DEFAULT_VOICE_MODE


def set_voice_mode(mode: str, source: str = "voice") -> dict:
    normalized = normalize_voice_mode(mode)

    if normalized not in ALLOWED_VOICE_MODES:
        raise ValueError("Mode vocal invalide : " + str(mode))

    MEMORY_DIR.mkdir(parents=True, exist_ok=True)

    data = {
        "mode": normalized,
        "updated_at": datetime.now().isoformat(),
        "source": str(source or "voice"),
    }

    VOICE_MODE_FILE.write_text(
        json.dumps(data, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    return data


def detect_voice_mode_command(command: str = "") -> dict | None:
    raw = str(command or "").strip()
    lowered = raw.lower().strip(" .,!?:;")

    if not lowered:
        return None

    # Tolérance STT :
    # "mode web" peut être transcrit "modWeb", "modeweb", "mod web".
    compact = lowered.replace(" ", "").replace("-", "").replace("_", "")

    compact_mode_aliases = {
        "modechat": "chat",
        "modchat": "chat",
        "modeconversation": "chat",
        "modconversation": "chat",

        "modeweb": "web",
        "modweb": "web",
        "modeoueb": "web",
        "modoueb": "web",

        "modeapplication": "applications",
        "modeapplications": "applications",
        "modapplication": "applications",
        "modapplications": "applications",
        "modeapp": "applications",
        "modapp": "applications",
    }

    if compact in compact_mode_aliases:
        return {
            "action": "set",
            "mode": compact_mode_aliases[compact],
        }

    query_patterns = [
        r"^(?:quel|quelle)\s+mode$",
        r"^mode\s+actif$",
        r"^tu\s+es\s+en\s+quel\s+mode$",
        r"^dans\s+quel\s+mode\s+es\s+tu$",
    ]

    if any(re.search(pattern, lowered, flags=re.IGNORECASE) for pattern in query_patterns):
        return {"action": "get", "mode": ""}

    set_patterns = [
        r"^mode\s+(chat|conversation|discussion|applications?|apps?|app|desktop|bureau|web|chrome|navigateur|internet)$",
        r"^(?:passe|passer|mets|met|bascule|active|va)\s+(?:en|au|sur)?\s*mode\s+(chat|conversation|discussion|applications?|apps?|app|desktop|bureau|web|chrome|navigateur|internet)$",
        r"^(?:mode)\s+(?:des\s+)?(applications?|apps?)$",
    ]

    for pattern in set_patterns:
        match = re.search(pattern, lowered, flags=re.IGNORECASE)
        if not match:
            continue

        mode = normalize_voice_mode(match.group(1))
        if mode in ALLOWED_VOICE_MODES:
            return {"action": "set", "mode": mode}

    return None


def voice_mode_label(mode: str = "") -> str:
    normalized = normalize_voice_mode(mode) or get_voice_mode()

    labels = {
        "chat": "chat",
        "applications": "applications",
        "web": "web",
    }

    return labels.get(normalized, DEFAULT_VOICE_MODE)
