from __future__ import annotations

import json
import re
import subprocess
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MEMORY_DIR = ROOT / "memory"
APP_UI_CHOICES_FILE = MEMORY_DIR / "app_ui_choices.json"
LOG_FILE = ROOT / "logs" / "app_ui_tools.log"


def _log(action: str, result: str):
    try:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        with LOG_FILE.open("a", encoding="utf-8") as handle:
            handle.write(f"[{datetime.now().isoformat()}] {action}\n{result}\n---\n")
    except Exception:
        pass


def _osascript(script: str, timeout: int = 15) -> str:
    try:
        process = subprocess.run(
            ["osascript", "-e", script],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        result = f"APP_UI_OSASCRIPT_TIMEOUT_AFTER_{timeout}s"
        _log("APPLESCRIPT_TIMEOUT", result)
        return result

    out = process.stdout.strip()
    err = process.stderr.strip()

    result = out or ""

    if err:
        result += ("\nERREUR:\n" + err)

    if not result:
        result = "AppleScript exécuté."

    _log("APPLESCRIPT", result)

    return result

def _as_text(value) -> str:
    value = str(value or "").strip()

    if value in {"missing value", "None", "none", "null"}:
        return ""

    value = re.sub(r"\s+", " ", value).strip()

    return value


def _escape_applescript(value: str) -> str:
    return str(value or "").replace("\\", "\\\\").replace('"', '\\"')


def _choice_label(item: dict) -> str:
    label = _as_text(
        item.get("display_label")
        or item.get("label")
        or item.get("description")
        or item.get("name")
        or item.get("value")
    )

    return label


def _score_choice(item: dict) -> int:
    label = _choice_label(item).lower()
    category = str(item.get("category", "") or "").lower()
    menu_bar = str(item.get("menu_bar", "") or "").lower()
    role = str(item.get("role", "") or "").lower()

    score = 500

    if category == "Actions visibles":
        score -= 250

    if role in {"axbutton", "axmenubutton", "button", "menu_button"}:
        score -= 180

    priority_words = [
        "lecture",
        "lire",
        "pause",
        "arrêter",
        "arreter",
        "stop",
        "plein écran",
        "plein ecran",
        "augmenter",
        "réduire",
        "reduire",
        "volume",
        "nouvelle",
        "nouveau",
        "ouvrir",
        "enregistrer",
        "rechercher",
        "partager",
        "copier",
        "coller",
        "supprimer",
        "format",
        "tableau",
        "lien",
        "envoyer",
    ]

    if any(word in label for word in priority_words):
        score -= 120

    priority_menus = {
        "lecture",
        "audio",
        "vidéo",
        "video",
        "fichier",
        "édition",
        "edition",
        "format",
        "présentation",
        "presentation",
    }

    if menu_bar in priority_menus:
        score -= 80

    noise_words = [
        "à propos",
        "a propos",
        "envoyer une évaluation",
        "envoyer des commentaires",
        "licence",
        "documentation",
        "forum",
        "faire un don",
        "site web",
        "missing value",
    ]

    if any(word in label for word in noise_words):
        score += 400

    if not label:
        score += 1000

    return score


def _parse_lines(raw: str, limit: int = 80) -> dict:
    app_name = ""
    window_count = 0
    raw_items = []

    for line in str(raw or "").splitlines():
        line = line.strip()

        if not line:
            continue

        parts = line.split("\t")

        kind = parts[0] if parts else ""

        if kind == "APP" and len(parts) >= 2:
            app_name = _as_text(parts[1])
            continue

        if kind == "WINDOWS" and len(parts) >= 2:
            try:
                window_count = int(str(parts[1]).strip())
            except Exception:
                window_count = 0
            continue

        if kind == "MENU" and len(parts) >= 3:
            menu_bar = _as_text(parts[1])
            menu_item = _as_text(parts[2])

            if not menu_bar or not menu_item:
                continue

            if menu_bar.lower() == "apple":
                continue

            raw_items.append({
                "source": "menu",
                "action_type": "menu_item",
                "category": "Menus",
                "menu_bar": menu_bar,
                "menu_item": menu_item,
                "label": f"{menu_bar} > {menu_item}",
                "display_label": f"{menu_bar} > {menu_item}",
                "type": "menu_item",
            })
            continue

        if kind == "UI" and len(parts) >= 5:
            role = _as_text(parts[1])
            name = _as_text(parts[2])
            description = _as_text(parts[3])
            value = _as_text(parts[4])

            label = name or description or value

            if not label:
                continue

            role_lower = role.lower()

            if role_lower in {"axstatictext", "static_text"}:
                category = "Texte visible"
                action_type = "readable_text"
            elif "button" in role_lower:
                category = "Actions visibles"
                action_type = "ui_click"
            elif "textfield" in role_lower or "textarea" in role_lower or "textbox" in role_lower:
                category = "Champs de saisie"
                action_type = "ui_focus"
            else:
                category = "Éléments visibles"
                action_type = "ui_click"

            raw_items.append({
                "source": "window",
                "action_type": action_type,
                "category": category,
                "role": role,
                "name": name,
                "description": description,
                "value": value,
                "label": label,
                "display_label": label,
                "type": role or "ui_element",
            })

    filtered = []

    seen = set()

    for item in raw_items:
        label = _choice_label(item)

        if not label:
            continue

        key = "|".join([
            item.get("source", ""),
            item.get("action_type", ""),
            item.get("menu_bar", ""),
            item.get("menu_item", ""),
            item.get("role", ""),
            label,
        ]).lower()

        if key in seen:
            continue

        seen.add(key)
        filtered.append(item)

    filtered = sorted(filtered, key=_score_choice)

    choices = []

    for index, item in enumerate(filtered[: int(limit or 80)], start=1):
        item = dict(item)
        item["index"] = index
        choices.append(item)

    return {
        "status": "UI_CHOICES_READY",
        "source": "app_ui_tools",
        "context_router": "mac_app_accessibility",
        "app_name": app_name,
        "page_type": (app_name or "unknown").lower().replace(" ", "_"),
        "window_count": window_count,
        "page_title": app_name or "Application macOS",
        "count": len(choices),
        "choices": choices,
        "created_at": datetime.now().isoformat(),
    }



def _app_list_visible_ui_choices_mail_light(context: str = "", limit: int = 80, target_app: str = "") -> str:
    """Observation légère pour Mail.app : menus + boutons principaux, sans parcours profond."""
    target_app = str(target_app or "Mail").strip() or "Mail"
    safe_target_app = _escape_applescript(target_app)

    focus_script = (
        'try\n'
        f'    tell application "{safe_target_app}" to activate\n'
        '    delay 0.5\n'
        'end try\n'
    )

    script = """
    tell application "System Events"
        FOCUS_SCRIPT_PLACEHOLDER

        set frontProc to first application process whose frontmost is true
        set appName to name of frontProc
        set out to "APP" & tab & appName & linefeed

        tell frontProc
            try
                set out to out & "WINDOWS" & tab & ((count of windows) as text) & linefeed
            on error
                set out to out & "WINDOWS" & tab & "0" & linefeed
            end try

            set menuCounter to 0
            set menuLimit to 120

            try
                repeat with mbi in menu bar items of menu bar 1
                    try
                        set mbiName to (name of mbi as text)

                        if mbiName is not "Apple" then
                            try
                                repeat with mi in menu items of menu 1 of mbi
                                    if menuCounter is greater than or equal to menuLimit then exit repeat

                                    try
                                        set miName to (name of mi as text)

                                        if miName is not "" and miName is not "missing value" then
                                            set out to out & "MENU" & tab & mbiName & tab & miName & linefeed
                                            set menuCounter to menuCounter + 1
                                        end if
                                    end try
                                end repeat
                            end try
                        end if
                    end try

                    if menuCounter is greater than or equal to menuLimit then exit repeat
                end repeat
            end try

            try
                if (count of windows) > 0 then
                    set buttonCounter to 0
                    set buttonLimit to 80

                    repeat with b in buttons of window 1
                        if buttonCounter is greater than or equal to buttonLimit then exit repeat

                        set n to ""
                        set r to ""
                        set d to ""
                        set v to ""

                        try
                            set n to (name of b as text)
                        end try

                        try
                            set r to (role of b as text)
                        end try

                        try
                            set d to (description of b as text)
                        end try

                        try
                            set v to (value of b as text)
                        end try

                        set out to out & "UI" & tab & r & tab & n & tab & d & tab & v & linefeed
                        set buttonCounter to buttonCounter + 1
                    end repeat
                end if
            end try

            return out
        end tell
    end tell
    """

    script = script.replace("FOCUS_SCRIPT_PLACEHOLDER", focus_script)
    raw = _osascript(script, timeout=8)
    data = _parse_lines(raw, limit=limit)

    data["context"] = str(context or "")
    data["requested_app"] = target_app
    data["target_app"] = target_app
    data["observation_mode"] = "light"
    data["raw_status"] = str(raw)[:200] if str(raw).startswith("APP_UI_OSASCRIPT_TIMEOUT") else ""

    MEMORY_DIR.mkdir(parents=True, exist_ok=True)
    APP_UI_CHOICES_FILE.write_text(
        json.dumps(data, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    return json.dumps(data, ensure_ascii=False)

def app_list_visible_ui_choices(context: str = "", limit: int = 80, target_app: str = "") -> str:
    '''Liste les menus / boutons / champs de l'application macOS ciblée ou active.'''
    target_app = str(target_app or "").strip()
    safe_target_app = _escape_applescript(target_app) if "_escape_applescript" in globals() else target_app.replace("\\", "\\\\").replace('"', '\\"')

    focus_script = ""

    if safe_target_app:
        focus_script = (
            'try\n'
            f'    tell application "{safe_target_app}" to activate\n'
            '    delay 0.8\n'
            'end try\n'
        )

    if "mail" in (target_app or context or "").lower():
        return _app_list_visible_ui_choices_mail_light(
            context=context,
            limit=limit,
            target_app=target_app or "Mail",
        )

    script = '''
    tell application "System Events"
        FOCUS_SCRIPT_PLACEHOLDER

        set frontProc to first application process whose frontmost is true
        set appName to name of frontProc
        set out to "APP" & tab & appName & linefeed

        tell frontProc
            try
                set out to out & "WINDOWS" & tab & ((count of windows) as text) & linefeed
            on error
                set out to out & "WINDOWS" & tab & "0" & linefeed
            end try

            try
                repeat with mbi in menu bar items of menu bar 1
                    try
                        set mbiName to (name of mbi as text)

                        if mbiName is not "Apple" then
                            try
                                repeat with mi in menu items of menu 1 of mbi
                                    try
                                        set miName to (name of mi as text)

                                        if miName is not "" and miName is not "missing value" then
                                            set out to out & "MENU" & tab & mbiName & tab & miName & linefeed
                                        end if
                                    end try
                                end repeat
                            end try
                        end if
                    end try
                end repeat
            end try

            try
                if (count of windows) > 0 then
                    repeat with b in buttons of window 1
                        set n to ""
                        set r to ""
                        set d to ""
                        set v to ""

                        try
                            set n to (name of b as text)
                        end try

                        try
                            set r to (role of b as text)
                        end try

                        try
                            set d to (description of b as text)
                        end try

                        try
                            set v to (value of b as text)
                        end try

                        set out to out & "UI" & tab & r & tab & n & tab & d & tab & v & linefeed
                    end repeat

                    repeat with f in text fields of window 1
                        set n to ""
                        set r to ""
                        set d to ""
                        set v to ""

                        try
                            set n to (name of f as text)
                        end try

                        try
                            set r to (role of f as text)
                        end try

                        try
                            set d to (description of f as text)
                        end try

                        try
                            set v to (value of f as text)
                        end try

                        set out to out & "UI" & tab & r & tab & n & tab & d & tab & v & linefeed
                    end repeat

                    repeat with s in static texts of window 1
                        set n to ""
                        set r to ""
                        set d to ""
                        set v to ""

                        try
                            set n to (name of s as text)
                        end try

                        try
                            set r to (role of s as text)
                        end try

                        try
                            set d to (description of s as text)
                        end try

                        try
                            set v to (value of s as text)
                        end try

                        if n is not "" or v is not "" then
                            set out to out & "UI" & tab & r & tab & n & tab & d & tab & v & linefeed
                        end if
                    end repeat

                    repeat with e in UI elements of window 1
                        set n to ""
                        set r to ""
                        set d to ""
                        set v to ""

                        try
                            set n to (name of e as text)
                        end try

                        try
                            set r to (role of e as text)
                        end try

                        try
                            set d to (description of e as text)
                        end try

                        try
                            set v to (value of e as text)
                        end try

                        if n is not "" or r is not "" or d is not "" or v is not "" then
                            set out to out & "UI" & tab & r & tab & n & tab & d & tab & v & linefeed
                        end if

                        try
                            repeat with c in UI elements of e
                                set cn to ""
                                set cr to ""
                                set cd to ""
                                set cv to ""

                                try
                                    set cn to (name of c as text)
                                end try

                                try
                                    set cr to (role of c as text)
                                end try

                                try
                                    set cd to (description of c as text)
                                end try

                                try
                                    set cv to (value of c as text)
                                end try

                                if cn is not "" or cr is not "" or cd is not "" or cv is not "" then
                                    set out to out & "UI" & tab & cr & tab & cn & tab & cd & tab & cv & linefeed
                                end if
                            end repeat
                        end try
                    end repeat
                end if
            end try

            return out
        end tell
    end tell
    '''

    script = script.replace("FOCUS_SCRIPT_PLACEHOLDER", focus_script)

    raw = _osascript(script, timeout=20)
    data = _parse_lines(raw, limit=limit)

    data["context"] = str(context or "")
    data["requested_app"] = target_app
    data["target_app"] = target_app

    MEMORY_DIR.mkdir(parents=True, exist_ok=True)
    APP_UI_CHOICES_FILE.write_text(
        json.dumps(data, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    return json.dumps(data, ensure_ascii=False)


def _load_saved_app_choices() -> dict:
    if not APP_UI_CHOICES_FILE.exists():
        return {}

    try:
        data = json.loads(APP_UI_CHOICES_FILE.read_text(encoding="utf-8"))

        if isinstance(data, dict):
            return data

    except Exception:
        return {}

    return {}


def _click_menu_item(menu_bar: str, menu_item: str) -> str:
    safe_menu_bar = _escape_applescript(menu_bar)
    safe_menu_item = _escape_applescript(menu_item)

    script = f'''
    tell application "System Events"
        set frontProc to first application process whose frontmost is true

        tell frontProc
            try
                click menu item "{safe_menu_item}" of menu "{safe_menu_bar}" of menu bar item "{safe_menu_bar}" of menu bar 1
                return "APP_MENU_CLICKED:{safe_menu_bar}>{safe_menu_item}"
            on error errMsg
                return "APP_MENU_CLICK_ERROR:{safe_menu_bar}>{safe_menu_item}:" & errMsg
            end try
        end tell
    end tell
    '''

    return _osascript(script, timeout=10)


def _click_ui_element(label: str) -> str:
    safe_label = _escape_applescript(label)

    script = f'''
    tell application "System Events"
        set frontProc to first application process whose frontmost is true

        tell frontProc
            if not ((count of windows) > 0) then
                return "APP_UI_CLICK_NO_WINDOW"
            end if

            tell window 1
                try
                    repeat with b in buttons
                        set n to ""
                        set d to ""
                        set v to ""

                        try
                            set n to (name of b as text)
                        end try

                        try
                            set d to (description of b as text)
                        end try

                        try
                            set v to (value of b as text)
                        end try

                        if n is "{safe_label}" or d is "{safe_label}" or v is "{safe_label}" then
                            click b
                            return "APP_UI_BUTTON_CLICKED:{safe_label}"
                        end if
                    end repeat
                end try

                try
                    repeat with e in UI elements
                        set n to ""
                        set d to ""
                        set v to ""

                        try
                            set n to (name of e as text)
                        end try

                        try
                            set d to (description of e as text)
                        end try

                        try
                            set v to (value of e as text)
                        end try

                        if n is "{safe_label}" or d is "{safe_label}" or v is "{safe_label}" then
                            click e
                            return "APP_UI_ELEMENT_CLICKED:{safe_label}"
                        end if

                        try
                            repeat with c in UI elements of e
                                set cn to ""
                                set cd to ""
                                set cv to ""

                                try
                                    set cn to (name of c as text)
                                end try

                                try
                                    set cd to (description of c as text)
                                end try

                                try
                                    set cv to (value of c as text)
                                end try

                                if cn is "{safe_label}" or cd is "{safe_label}" or cv is "{safe_label}" then
                                    click c
                                    return "APP_UI_CHILD_CLICKED:{safe_label}"
                                end if
                            end repeat
                        end try
                    end repeat
                end try
            end tell

            return "APP_UI_ELEMENT_NOT_FOUND:{safe_label}"
        end tell
    end tell
    '''

    return _osascript(script, timeout=10)


def _activate_app_for_ui(target_app: str) -> str:
    target_app = str(target_app or "").strip()

    if not target_app:
        return ""

    safe = _escape_applescript(target_app)

    script = (
        'tell application "' + safe + '" to activate\n'
        'delay 0.5'
    )

    return _osascript(script, timeout=8)


def _infer_app_choice_action_type(choice: dict) -> str:
    choice = choice if isinstance(choice, dict) else {}

    action_type = str(choice.get("action_type", "") or "").strip()

    if action_type:
        return action_type

    item_type = str(choice.get("type", "") or "").lower()
    role = str(choice.get("role", "") or "").lower()
    category = str(choice.get("category", "") or "").lower()
    label = _choice_label(choice)

    if (
        item_type == "menu_item"
        or "menu" in item_type
        or "menus" in category
        or (" > " in label and not "button" in item_type)
    ):
        return "menu_item"

    if (
        "button" in item_type
        or "button" in role
        or "actions visibles" in category
        or "action" in category
    ):
        return "ui_click"

    if (
        "field" in item_type
        or "textfield" in role
        or "champ" in category
    ):
        return "ui_focus"

    return ""


def _extract_menu_from_choice(choice: dict) -> tuple[str, str]:
    choice = choice if isinstance(choice, dict) else {}

    menu_bar = str(choice.get("menu_bar", "") or "").strip()
    menu_item = str(choice.get("menu_item", "") or "").strip()

    if menu_bar and menu_item:
        return menu_bar, menu_item

    label = _choice_label(choice)

    if " > " in label:
        left, right = label.split(" > ", 1)
        return left.strip(), right.strip()

    return menu_bar, menu_item

def app_open_ui_choice_and_observe(index=1, limit: int = 80) -> str:
    """Exécute le choix macOS mémorisé puis réobserve la même application."""
    try:
        selected_index = int(str(index).strip())
    except Exception:
        selected_index = 1

    saved = _load_saved_app_choices()
    choices = saved.get("choices", [])

    if not isinstance(choices, list) or not choices:
        return json.dumps({
            "status": "APP_UI_CHOICE_NO_SAVED_CHOICES",
            "index": selected_index,
            "list_data": {},
        }, ensure_ascii=False)

    target_app = str(
        saved.get("target_app", "")
        or saved.get("requested_app", "")
        or saved.get("app_name", "")
        or ""
    ).strip()

    if target_app:
        _activate_app_for_ui(target_app)

    selected = None

    for choice in choices:
        if isinstance(choice, dict) and int(choice.get("index", -1)) == selected_index:
            selected = choice
            break

    if not selected:
        return json.dumps({
            "status": "APP_UI_CHOICE_OUT_OF_RANGE",
            "index": selected_index,
            "count": len(choices),
            "list_data": saved,
        }, ensure_ascii=False)

    action_type = _infer_app_choice_action_type(selected)
    open_result = ""

    if action_type == "menu_item":
        menu_bar, menu_item = _extract_menu_from_choice(selected)

        if menu_bar and menu_item:
            open_result = _click_menu_item(menu_bar, menu_item)
        else:
            open_result = "APP_UI_MENU_CHOICE_INCOMPLETE:" + _choice_label(selected)

    elif action_type in {"ui_click", "ui_focus"}:
        label = _choice_label(selected)

        if label:
            open_result = _click_ui_element(label)
        else:
            open_result = "APP_UI_CLICK_CHOICE_EMPTY_LABEL"

    else:
        open_result = "APP_UI_CHOICE_NOT_EXECUTABLE:" + _choice_label(selected)

    list_raw = app_list_visible_ui_choices(
        context="after_app_ui_choice:" + str(selected_index),
        limit=limit,
        target_app=target_app,
    )

    try:
        list_data = json.loads(str(list_raw))
    except Exception:
        list_data = {
            "status": "APP_UI_LIST_PARSE_ERROR",
            "raw": str(list_raw)[:1000],
        }

    return json.dumps({
        "status": "APP_UI_CHOICE_OPEN_AND_OBSERVED",
        "selected_choice": selected,
        "open_result": open_result,
        "list_data": list_data,
        "created_at": datetime.now().isoformat(),
    }, ensure_ascii=False)
