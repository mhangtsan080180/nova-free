from pathlib import Path
from datetime import datetime
import json

from tools.mac_control_tools import run_applescript

ROOT = Path(__file__).resolve().parents[1]
MEMORY_DIR = ROOT / "memory"
DESKTOP_CONTEXT_FILE = MEMORY_DIR / "desktop_context.json"


def classify_app(app_name: str) -> str:
    lowered = (app_name or "").lower()

    if "visual studio code" in lowered or lowered == "code":
        return "vscode"

    if "finder" in lowered:
        return "finder"

    if "terminal" in lowered or "iterm" in lowered:
        return "terminal"

    if "google chrome" in lowered or "chrome" in lowered:
        return "chrome"

    if app_name:
        return lowered.replace(" ", "_")

    return "unknown"


def get_frontmost_app():
    script = '''
    tell application "System Events"
        set frontApp to name of first application process whose frontmost is true
    end tell
    return frontApp
    '''

    result = run_applescript(script)

    if "ERREUR:" in result:
        return {
            "status": "error",
            "app_name": "",
            "page_type": "unknown",
            "error": result,
            "updated_at": datetime.now().isoformat()
        }

    app_name = result.strip()
    page_type = classify_app(app_name)

    context = {
        "status": "ok",
        "app_name": app_name,
        "page_type": page_type,
        "updated_at": datetime.now().isoformat()
    }

    MEMORY_DIR.mkdir(parents=True, exist_ok=True)
    DESKTOP_CONTEXT_FILE.write_text(
        json.dumps(context, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    return context


def get_desktop_context():
    if DESKTOP_CONTEXT_FILE.exists():
        try:
            data = json.loads(DESKTOP_CONTEXT_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception:
            pass

    return get_frontmost_app()
