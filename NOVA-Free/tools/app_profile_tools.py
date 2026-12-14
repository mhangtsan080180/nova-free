from pathlib import Path
import json
from datetime import datetime

ROOT = Path(__file__).resolve().parents[1]
PROFILE_DIR = ROOT / "memory" / "app_profiles"
CHROME_TAB_PROFILE_DIR = ROOT / "memory" / "chrome_tab_profiles"
APP_SESSION_PROFILE_DIR = ROOT / "memory" / "app_session_profiles"


def app_session_profile_key(app_name: str = "", page_type: str = "") -> str:
    import re

    raw = " ".join(part for part in [app_name, page_type] if part).strip()

    if not raw:
        raw = "unknown"

    safe = raw.lower()
    safe = re.sub(r"[^a-z0-9]+", "_", safe)
    safe = safe.strip("_")

    return safe[:120] or "unknown"


def app_session_profile_path(app_name: str = "", page_type: str = "") -> Path:
    key = app_session_profile_key(app_name=app_name, page_type=page_type)
    return APP_SESSION_PROFILE_DIR / f"{key}.json"


def load_app_session_profile(app_name: str = "", page_type: str = ""):
    APP_SESSION_PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    path = app_session_profile_path(app_name=app_name, page_type=page_type)

    if not path.exists():
        return {
            "profile_key": app_session_profile_key(app_name=app_name, page_type=page_type),
            "app_name": app_name or "",
            "page_type": page_type or "",
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "current_goal": "",
            "last_action": "",
            "last_success": "",
            "resume_hint": "",
            "actions": {},
            "notes": []
        }

    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {
            "profile_key": app_session_profile_key(app_name=app_name, page_type=page_type),
            "app_name": app_name or "",
            "page_type": page_type or "",
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "current_goal": "",
            "last_action": "",
            "last_success": "",
            "resume_hint": "",
            "actions": {},
            "notes": [],
            "load_error": True
        }


def save_app_session_profile(profile: dict):
    APP_SESSION_PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    profile["updated_at"] = datetime.now().isoformat()

    path = APP_SESSION_PROFILE_DIR / f'{profile.get("profile_key", "unknown")}.json'
    path.write_text(json.dumps(profile, indent=2, ensure_ascii=False), encoding="utf-8")

    return str(path)


def get_active_app_session_profile():
    try:
        from tools.desktop_context_tools import get_frontmost_app

        desktop_context = get_frontmost_app()
        app_name = desktop_context.get("app_name", "")
        page_type = desktop_context.get("page_type", "unknown")

        profile = load_app_session_profile(app_name=app_name, page_type=page_type)

        profile["app_name"] = app_name or profile.get("app_name", "")
        profile["page_type"] = page_type or profile.get("page_type", "")
        profile["last_seen"] = datetime.now().isoformat()

        try:
            from engine.nova_engine import working_memory
            current_goal = working_memory.get("current_goal")
            if current_goal:
                profile["current_goal"] = current_goal
        except Exception:
            pass

        save_app_session_profile(profile)

        profile["status"] = "ok"
        return profile

    except Exception as e:
        return {
            "status": "active_app_session_profile_failed",
            "error": str(e)
        }





def get_universal_resume_state():
    app_session = get_active_app_session_profile()

    try:
        chrome_tab = get_active_chrome_tab_profile()
    except Exception:
        chrome_tab = {}

    return {
        "status": "ok",
        "app_session": app_session if isinstance(app_session, dict) else {},
        "chrome_tab": chrome_tab if isinstance(chrome_tab, dict) else {},
        "current_goal": (
            app_session.get("current_goal", "")
            if isinstance(app_session, dict)
            else ""
        ),
        "last_action": (
            app_session.get("last_action", "")
            if isinstance(app_session, dict)
            else ""
        ),
        "last_success": (
            app_session.get("last_success", "")
            if isinstance(app_session, dict)
            else ""
        ),
        "resume_hint": (
            app_session.get("resume_hint", "")
            if isinstance(app_session, dict)
            else ""
        )
    }


def profile_path(page_type: str) -> Path:
    safe = (page_type or "unknown").strip().lower().replace("/", "_")
    return PROFILE_DIR / f"{safe}.json"



def chrome_tab_profile_key(title: str = "", url: str = "") -> str:
    import re
    from urllib.parse import urlparse

    url = str(url or "").strip()
    title = str(title or "").strip()

    domain = ""
    path = ""

    try:
        parsed = urlparse(url)
        domain = parsed.netloc.replace("www.", "")
        path = parsed.path.strip("/")
    except Exception:
        domain = ""

    raw = " ".join(part for part in [domain, path, title] if part).strip()

    if not raw:
        raw = "unknown"

    safe = raw.lower()
    safe = re.sub(r"[^a-z0-9]+", "_", safe)
    safe = safe.strip("_")

    return safe[:120] or "unknown"


def chrome_tab_profile_path(title: str = "", url: str = "") -> Path:
    key = chrome_tab_profile_key(title=title, url=url)
    return CHROME_TAB_PROFILE_DIR / f"{key}.json"


def load_chrome_tab_profile(title: str = "", url: str = ""):
    CHROME_TAB_PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    path = chrome_tab_profile_path(title=title, url=url)

    if not path.exists():
        return {
            "profile_key": chrome_tab_profile_key(title=title, url=url),
            "title": title or "",
            "url": url or "",
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "current_goal": "",
            "last_action": "",
            "last_success": "",
            "actions": {},
            "notes": []
        }

    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {
            "profile_key": chrome_tab_profile_key(title=title, url=url),
            "title": title or "",
            "url": url or "",
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "current_goal": "",
            "last_action": "",
            "last_success": "",
            "actions": {},
            "notes": [],
            "load_error": True
        }


def save_chrome_tab_profile(profile: dict):
    CHROME_TAB_PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    profile["updated_at"] = datetime.now().isoformat()

    path = CHROME_TAB_PROFILE_DIR / f'{profile.get("profile_key", "unknown")}.json'
    path.write_text(json.dumps(profile, indent=2, ensure_ascii=False), encoding="utf-8")

    return str(path)



def get_active_chrome_tab_profile():
    try:
        from tools.browser_tools import chrome_get_active_title, chrome_get_active_url

        title = chrome_get_active_title()
        url = chrome_get_active_url()

        if "Aucune fenêtre Chrome active" in str(title) or "Aucune fenêtre Chrome active" in str(url):
            return {
                "status": "no_chrome_window",
                "title": title,
                "url": url
            }

        profile = load_chrome_tab_profile(title=title, url=url)

        profile["title"] = title or profile.get("title", "")
        profile["url"] = url or profile.get("url", "")
        profile["last_seen"] = datetime.now().isoformat()

        try:
            from engine.nova_engine import working_memory
            current_goal = working_memory.get("current_goal")
            if current_goal:
                profile["current_goal"] = current_goal
        except Exception:
            pass

        save_chrome_tab_profile(profile)

        profile["status"] = "ok"
        return profile

    except Exception as e:
        return {
            "status": "active_chrome_tab_profile_failed",
            "error": str(e)
        }


def load_app_profile(page_type: str):
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    path = profile_path(page_type)

    if not path.exists():
        return {
            "page_type": page_type or "unknown",
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "actions": {},
            "recoveries": []
        }

    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {
            "page_type": page_type or "unknown",
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "actions": {},
            "recoveries": [],
            "load_error": True
        }


def save_app_profile(profile: dict):
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    profile["updated_at"] = datetime.now().isoformat()
    path = profile_path(profile.get("page_type", "unknown"))
    path.write_text(json.dumps(profile, indent=2, ensure_ascii=False), encoding="utf-8")
    return str(path)


def record_app_action(page_type: str, action: str, status: str):
    profile = load_app_profile(page_type)

    actions = profile.setdefault("actions", {})
    if action not in actions:
        actions[action] = {
            "success": 0,
            "fail": 0
        }

    if status in ["failed", "error", "timeout", "blocked_by_simulation", "unknown_action"]:
        actions[action]["fail"] += 1
    else:
        actions[action]["success"] += 1

    return save_app_profile(profile)


def record_app_recovery(page_type: str, original_step: dict, recovered_step: dict, result):
    import re

    original_text = str(original_step.get("text", "") or "").strip()

    if re.search(r"_[0-9]{4,}", original_text):
        return {
            "status": "recovery_not_recorded",
            "reason": "artificial_test_token",
            "original_text": original_text
        }

    profile = load_app_profile(page_type)

    recoveries = profile.setdefault("recoveries", [])
    recoveries.append({
        "created_at": datetime.now().isoformat(),
        "original_action": original_step.get("action"),
        "original_text": original_step.get("text", ""),
        "recovered_action": recovered_step.get("action"),
        "recovered_text": recovered_step.get("text", ""),
        "result_preview": str(result)[:300]
    })

    profile["recoveries"] = recoveries[-50:]

    return save_app_profile(profile)


def find_known_recovery(page_type: str, action: str, text: str):
    profile = load_app_profile(page_type)
    recoveries = profile.get("recoveries", [])

    target = (text or "").strip().lower()

    for recovery in reversed(recoveries):
        if recovery.get("original_action") != action:
            continue

        original = str(recovery.get("original_text", "")).strip().lower()
        recovered = str(recovery.get("recovered_text", "")).strip()

        if not recovered:
            continue

        if target == original:
            return recovered

    return None

def score_app_action(page_type: str, action: str):
    profile = load_app_profile(page_type)
    actions = profile.get("actions", {})
    data = actions.get(action)

    if not data:
        return None

    success = int(data.get("success", 0))
    fail = int(data.get("fail", 0))
    total = success + fail

    if total == 0:
        return None

    return success / total

def summarize_app_profile(page_type: str):
    profile = load_app_profile(page_type)
    actions = profile.get("actions", {})
    recoveries = profile.get("recoveries", [])

    scored = []

    for action, data in actions.items():
        success = int(data.get("success", 0))
        fail = int(data.get("fail", 0))
        total = success + fail

        if total == 0:
            continue

        scored.append({
            "action": action,
            "success": success,
            "fail": fail,
            "total": total,
            "success_rate": round(success / total, 3)
        })

    scored.sort(key=lambda item: item["success_rate"], reverse=True)

    recommended = [
        item for item in scored
        if item["success_rate"] >= 0.8 and item["total"] >= 1
    ]

    discouraged = [
        item for item in scored
        if item["success_rate"] <= 0.3 and item["total"] >= 1
    ]

    return {
        "page_type": profile.get("page_type", page_type or "unknown"),
        "recommended_actions": recommended[:5],
        "discouraged_actions": discouraged[:5],
        "known_recoveries": recoveries[-5:]
    }

