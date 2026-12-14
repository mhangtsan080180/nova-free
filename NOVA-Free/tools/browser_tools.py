import subprocess
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).resolve().parents[1]
LOG_FILE = ROOT / "logs" / "browser_tools.log"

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

    result = process.stdout.strip() or "AppleScript exécuté."
    if process.stderr.strip():
        result += "\nERREUR:\n" + process.stderr.strip()

    log_action("APPLESCRIPT", result)
    return result


def chrome_open_url(url: str):
    import subprocess

    safe_url = url.replace('"', '%22')

    script = f"""
tell application "Google Chrome"
    activate

    if not (exists front window) then
        make new window
    end if

    set URL of active tab of front window to "{safe_url}"
end tell
"""

    result = subprocess.run(
        ["osascript", "-e", script],
        capture_output=True,
        text=True,
        timeout=5
    )

    return result.stdout.strip() or result.stderr.strip() or "OK"
def chrome_get_active_url():
    script = """
    tell application "Google Chrome"
        if not (exists front window) then
            return "Aucune fenêtre Chrome active."
        end if
        return URL of active tab of front window
    end tell
    """

    return run_applescript(script)

def chrome_get_active_title():
    import re

    script = """
    tell application "Google Chrome"
        if not (exists front window) then
            return "Aucune fenêtre Chrome active."
        end if
        return title of active tab of front window
    end tell
    """

    title = run_applescript(script)
    return re.sub(r"^\\(\\d+\\)\\s+", "", title).strip()



def chrome_execute_js(js: str):
    try:
        from tools.chrome_cdp import ChromeCDP
        import requests

        # récupère la page CDP correspondant à l'onglet Chrome réellement actif
        pages = requests.get("http://127.0.0.1:9222/json").json()
        active_url = chrome_get_active_url()

        active_page = None
        for page in pages:
            if page.get("url") == active_url:
                active_page = page
                break

        if active_page is None:
            active_page = pages[0]

        ws_url = active_page["webSocketDebuggerUrl"]

        cdp = ChromeCDP()
        return cdp.execute_js(ws_url, js)

    except Exception as e:
        cdp_error = str(e)
    import subprocess

    # ENGINE V2 SAFE: Chrome JS via AppleScript minimal + safe escaping
    safe_js = js.replace('\\', '\\\\').replace('"', '\\"')

    script = f'''
tell application "Google Chrome"
    if not (exists front window) then
        return "NO_CHROME_WINDOW"
    end if

    set jsCode to "{safe_js}"
    execute active tab of front window javascript jsCode
end tell
'''

    try:
        result = subprocess.run(
            ["osascript", "-e", script],
            capture_output=True,
            text=True,
            timeout=5
        )
        fallback_result = result.stdout.strip() or result.stderr.strip() or "OK"
        if fallback_result:
            return fallback_result
        return f"CDP_ERROR:{cdp_error}"
    except Exception as e:
        return f"CHROME_ENGINE_ERROR:{str(e)} | CDP_ERROR:{cdp_error}"
def chrome_get_page_text():
    js = "document.body ? document.body.innerText : ''"
    return chrome_execute_js(js)

def chrome_click_selector(selector: str):
    js = f"""
    (function(){{
        const el = document.querySelector({selector!r});
        if (!el) return 'Sélecteur introuvable';
        el.click();
        return 'Clic effectué';
    }})()
    """

    return chrome_execute_js(js)

def chrome_fill_selector(selector: str, value: str):
    js = f"""
    (function(){{
        const el = document.querySelector({selector!r});
        if (!el) return 'Sélecteur introuvable';
        el.focus();
        el.value = {value!r};
        el.dispatchEvent(new Event('input', {{ bubbles: true }}));
        el.dispatchEvent(new Event('change', {{ bubbles: true }}));
        return 'Champ rempli';
    }})()
    """

    return chrome_execute_js(js)


def press_enter_key():
    script = """
    tell application "System Events"
        key code 36
    end tell
    """

    return run_applescript(script)


def chrome_list_tabs():
    script = """
    tell application "Google Chrome"
        if not (exists front window) then
            return "NO_CHROME_WINDOW"
        end if

        set output to ""
        set windowIndex to 1

        repeat with w in windows
            set tabIndex to 1
            repeat with t in tabs of w
                try
                    set tabTitle to title of t
                    set tabUrl to URL of t
                    set output to output & "WINDOW=" & windowIndex & " TAB=" & tabIndex & " TITLE=" & tabTitle & " URL=" & tabUrl & linefeed
                end try
                set tabIndex to tabIndex + 1
            end repeat
            set windowIndex to windowIndex + 1
        end repeat

        return output
    end tell
    """

    return run_applescript(script)



def focus_chrome_tab_containing(text: str):
    import re
    import unicodedata

    target = str(text or "").strip()

    if not target:
        return "CHROME_TAB_TARGET_EMPTY"

    tabs = chrome_list_tabs()

    def normalize(value: str) -> str:
        value = unicodedata.normalize("NFKD", value)
        value = "".join(c for c in value if not unicodedata.combining(c))
        value = value.lower()
        value = re.sub(r"[^a-z0-9]+", "", value)
        return value

    target_norm = normalize(target)

    for line in tabs.splitlines():
        match = re.search(r"WINDOW=(\d+)\s+TAB=(\d+)\s+TITLE=(.*?)\s+URL=(.*)", line)

        if not match:
            continue

        window_index = int(match.group(1))
        tab_index = int(match.group(2))
        title = match.group(3)
        url = match.group(4)

        haystack = f"{title} {url}"
        haystack_norm = normalize(haystack)

        if target.lower() in haystack.lower() or target_norm in haystack_norm:
            script = f"""
tell application "Google Chrome"
    activate
    set index of window {window_index} to 1
    set active tab index of window 1 to {tab_index}
end tell
"""
            result = run_applescript(script)
            if "ERREUR" in str(result):
                return result

            try:
                from tools.app_profile_tools import get_active_chrome_tab_profile
                profile = get_active_chrome_tab_profile()
            except Exception:
                profile = {}

            return {
                "status": "CHROME_TAB_FOCUSED",
                "target": target,
                "title": title,
                "url": url,
                "current_goal": profile.get("current_goal", "") if isinstance(profile, dict) else "",
                "last_action": profile.get("last_action", "") if isinstance(profile, dict) else "",
                "last_success": profile.get("last_success", "") if isinstance(profile, dict) else "",
                "resume_hint": profile.get("resume_hint", "") if isinstance(profile, dict) else ""
            }

    return "CHROME_TAB_NOT_FOUND"
