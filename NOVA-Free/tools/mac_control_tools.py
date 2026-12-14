import subprocess
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).resolve().parents[1]
LOG_FILE = ROOT / "logs" / "mac_control.log"

def log_action(action: str, result: str):
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)

    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(f"[{datetime.now().isoformat()}] {action}\n{result}\n---\n")

def run_applescript(script: str):

    process = subprocess.run(
        ["osascript", "-e", script],
        capture_output=True,
        text=True,
        timeout=30
    )

    output = process.stdout.strip()
    error = process.stderr.strip()

    result = output if output else "AppleScript exécuté."

    if error:
        result += "\nERREUR:\n" + error

    log_action("APPLESCRIPT", result)

    return result

def normalize_app_name(app_name: str) -> str:
    aliases = {
        "chrome": "Google Chrome",
        "google chrome": "Google Chrome",
    }

    raw = str(app_name or "").strip()
    key = raw.lower()

    return aliases.get(key, raw)


def open_app(app_name: str):

    requested_app_name = str(app_name or "").strip()
    resolved_app_name = normalize_app_name(requested_app_name)

    process = subprocess.run(
        ["open", "-a", resolved_app_name],
        capture_output=True,
        text=True,
        timeout=30
    )

    if process.returncode == 0:
        if resolved_app_name != requested_app_name:
            result = f"Application ouverte : {resolved_app_name} (alias de {requested_app_name})"
        else:
            result = f"Application ouverte : {resolved_app_name}"
    else:
        result = f"Erreur ouverture application : {resolved_app_name}\n{process.stderr.strip()}"

    log_action(f"OPEN_APP: {requested_app_name} -> {resolved_app_name}", result)

    return result

def focus_app(app_name: str):
    safe_app_name = (
        app_name
        .replace("\\", "\\\\")
        .replace('"', '\\"')
    )

    script = f"""
    tell application "{safe_app_name}"
        activate
    end tell
    """

    result = run_applescript(script)
    log_action(f"FOCUS_APP: {app_name}", result)

    return result

def open_url(url: str):

    if not url.startswith(("http://", "https://")):
        return "URL refusée : protocole non autorisé."

    process = subprocess.run(
        ["open", url],
        capture_output=True,
        text=True,
        timeout=30
    )

    if process.returncode == 0:
        result = f"URL ouverte : {url}"
    else:
        result = f"Erreur ouverture URL : {url}\n{process.stderr.strip()}"

    log_action(f"OPEN_URL: {url}", result)

    return result

def type_text(text: str):

    safe_text = (
        text
        .replace("\\", "\\\\")
        .replace('"', '\\"')
    )

    script = f"""
    tell application "System Events"
        keystroke "{safe_text}"
    end tell
    """

    return run_applescript(script)

def press_key(key: str):

    allowed = {
        "return": 36,
        "enter": 36,
        "escape": 53,
        "tab": 48,
        "space": 49,
        "delete": 51,
        "backspace": 51,
        "up": 126,
        "down": 125,
        "left": 123,
        "right": 124
    }

    key_lower = key.lower()

    shortcuts = {
        "cmd+s": 'keystroke "s" using command down',
        "cmd+p": 'keystroke "p" using command down',
        "cmd+a": 'keystroke "a" using command down',
        "cmd+v": 'keystroke "v" using command down',
        "cmd+f": 'keystroke "f" using command down',
        "cmd+w": 'keystroke "w" using command down',
        "cmd+shift+p": 'keystroke "p" using {command down, shift down}',
    }

    if key_lower in shortcuts:
        script = f"""
        tell application "System Events"
            {shortcuts[key_lower]}
        end tell
        """
        return run_applescript(script)

    if key_lower not in allowed:
        return f"Touche refusée : {key}"

    script = f"""
    tell application "System Events"
        key code {allowed[key_lower]}
    end tell
    """

    return run_applescript(script)

def screenshot(path: str = "screenshot.png"):

    screenshots_dir = ROOT / "workspace" / "screenshots"
    screenshots_dir.mkdir(parents=True, exist_ok=True)

    target = screenshots_dir / path

    process = subprocess.run(
        ["screencapture", str(target)],
        capture_output=True,
        text=True,
        timeout=30
    )

    if process.returncode == 0:
        result = f"Capture écran créée : {target}"
    else:
        result = f"Erreur capture écran : {process.stderr.strip()}"

    log_action("SCREENSHOT", result)

    return result
