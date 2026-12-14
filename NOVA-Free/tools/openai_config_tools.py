from __future__ import annotations

import os
import re
import stat
import subprocess
from pathlib import Path
from typing import Any

from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[1]
ENV_PATH = ROOT / ".env"

OPENAI_KEY_RE = re.compile(r"(sk-[A-Za-z0-9_\-]{16,})")

DEFAULT_ENV_VALUES = {
    "OPENAI_MODEL": "gpt-5.4-mini",
    "VOICE_STT_MODEL": "gpt-4o-mini-transcribe",
    "VOICE_TTS_MODEL": "gpt-4o-mini-tts",
    "VOICE_TTS_VOICE": "nova",
}


def load_nova_env() -> None:
    load_dotenv(ENV_PATH, override=True)


def mask_secret(value: str) -> str:
    raw = str(value or "").strip()

    if not raw:
        return ""

    if len(raw) <= 12:
        return raw[:3] + "..." + raw[-2:]

    return raw[:7] + "..." + raw[-4:]


def extract_openai_key_from_text(text: str) -> str:
    raw = str(text or "").strip()
    match = OPENAI_KEY_RE.search(raw)

    if not match:
        return ""

    return match.group(1).strip()


def mask_openai_secret_in_text(text: str) -> str:
    raw = str(text or "")

    def repl(match: re.Match[str]) -> str:
        return mask_secret(match.group(1))

    return OPENAI_KEY_RE.sub(repl, raw)


def is_openai_key_setup_input(text: str) -> bool:
    return bool(extract_openai_key_from_text(text))


def parse_env_lines(path: Path = ENV_PATH) -> tuple[list[str], dict[str, str]]:
    lines: list[str] = []
    values: dict[str, str] = {}

    if path.exists():
        lines = path.read_text(encoding="utf-8").splitlines()

    for line in lines:
        stripped = line.strip()

        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue

        key, value = stripped.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")

        if key:
            values[key] = value

    return lines, values


def render_env(lines: list[str], updates: dict[str, str]) -> str:
    seen: set[str] = set()
    output: list[str] = []

    for line in lines:
        stripped = line.strip()

        if not stripped or stripped.startswith("#") or "=" not in stripped:
            output.append(line)
            continue

        key, _old_value = stripped.split("=", 1)
        key = key.strip()

        if key in updates:
            output.append(f"{key}={updates[key]}")
            seen.add(key)
        else:
            output.append(line)

    for key, value in updates.items():
        if key not in seen:
            output.append(f"{key}={value}")

    return "\n".join(output).rstrip() + "\n"


def chmod_private(path: Path = ENV_PATH) -> None:
    try:
        path.chmod(stat.S_IRUSR | stat.S_IWUSR)
    except Exception:
        pass


def is_git_ignored(path: Path = ENV_PATH) -> bool:
    try:
        rel = str(path.relative_to(ROOT))
        result = subprocess.run(
            ["git", "check-ignore", "-q", rel],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=10,
        )
        return result.returncode == 0
    except Exception:
        return False


def get_openai_key_status() -> dict[str, Any]:
    load_nova_env()

    key = os.getenv("OPENAI_API_KEY", "").strip()

    return {
        "env_path": str(ENV_PATH),
        "env_exists": ENV_PATH.exists(),
        "openai_api_key_present": bool(key),
        "openai_api_key_masked": mask_secret(key),
        "openai_api_key_length": len(key),
        "env_git_ignored": is_git_ignored(ENV_PATH),
        "env_mode": oct(ENV_PATH.stat().st_mode & 0o777) if ENV_PATH.exists() else "",
    }


def save_openai_key_from_ui(text: str) -> dict[str, Any]:
    key = extract_openai_key_from_text(text)

    if not key:
        raise ValueError("Aucune clé OpenAI valide détectée dans le texte saisi.")

    lines, current = parse_env_lines(ENV_PATH)

    updates: dict[str, str] = {
        "OPENAI_API_KEY": key,
    }

    for default_key, default_value in DEFAULT_ENV_VALUES.items():
        updates[default_key] = current.get(default_key) or default_value

    ENV_PATH.write_text(render_env(lines, updates), encoding="utf-8")
    chmod_private(ENV_PATH)

    os.environ["OPENAI_API_KEY"] = key
    load_nova_env()

    return get_openai_key_status()
