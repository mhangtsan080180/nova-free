import os
import json
from pathlib import Path
from datetime import datetime

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

ROOT = Path(__file__).resolve().parents[1]
LOG_FILE = ROOT / "logs" / "voice_intent_router.log"

MODEL = os.getenv("VOICE_ROUTER_MODEL", os.getenv("OPENAI_MODEL", "gpt-5.4-mini"))

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

ALLOWED_TOOLS = [
    "open_app",
    "open_installed_app",
    "open_url",
    "chrome_open_url",
    "chrome_get_active_url",
    "chrome_get_active_title",
    "chrome_get_page_text",
    "chrome_list_tabs",
    "focus_chrome_tab_containing",
    "chrome_list_tabs",
    "focus_chrome_tab_containing",
    "chrome_search_google",
    "chrome_click_text",
    "chrome_google_search_and_click",
    "chrome_wait_for_url_contains",
    "chrome_wait_for_dom_ready",
    "chrome_click_selector",
    "chrome_fill_selector",
    "screenshot",
    "type_text",
    "get_mouse_position",
    "move_mouse",
    "left_click",
    "double_click",
    "drag_mouse",
    "take_desktop_screenshot",
    "ocr_image",
    "screenshot_and_ocr",
    "open_image",
    "find_text_on_screen",
    "click_text_on_screen",
    "open_vscode",
    "list_workspace",
    "read_file",
    "write_file",
    "run_shell"
]

SYSTEM = """
Tu es le routeur d'intention vocale d'un agent local macOS.

Tu reçois une commande vocale utilisateur en français.
Tu dois choisir l'outil le plus adapté.

Réponds UNIQUEMENT en JSON valide.

Format strict :
{
  "tool": "nom_tool",
  "arguments": {},
  "spoken_reply": "phrase courte que l'agent dira à voix haute",
  "confidence": 0.0,
  "agent": "conversation|browser|desktop|shell|file|vscode|nova_engine",
  "requires_verification": true,
  "risk": "low|medium|high"
}

Outils autorisés :
- open_app {"app_name": "..."}
- open_installed_app {"app_name": "..."}
- open_url {"url": "https://..."}
- chrome_open_url {"url": "https://..."}
- chrome_get_active_url {}
- chrome_get_active_title {}
- chrome_get_page_text {}
- chrome_click_selector {"selector": "..."}
- chrome_fill_selector {"selector": "...", "value": "..."}
- screenshot {"path": "..."}
- get_mouse_position {}
- move_mouse {"x": 500, "y": 500}
- left_click {"x": 500, "y": 500}
- double_click {"x": 500, "y": 500}
- drag_mouse {"x1": 500, "y1": 500, "x2": 700, "y2": 700}
- take_desktop_screenshot {"path": "..."}
- ocr_image {"path": "..."}
- screenshot_and_ocr {}
- open_image {"path": "..."}
- find_text_on_screen {"target_text": "..."}
- click_text_on_screen {"target_text": "..."}
- open_vscode {"path": "."}
- list_workspace {}
- read_file {"path": "..."}
- write_file {"path": "...", "content": "..."}
- run_shell {"command": "..."}

Règles :
- PRIORITÉ ABSOLUE : si l'utilisateur commence par "écris ", "tape ", "saisis ", "saisi ", "entre ", "mets le texte ", "rédige ", alors utilise type_text avec tout le texte qui suit comme valeur {"text":"..."}.
- Pour "crée un message X", si X contient un texte après "message", utilise type_text avec {"text":"X"}. Ne demande pas de destinataire.
- Si l'utilisateur demande d'ouvrir un site web, utilise chrome_open_url.
- Si l'utilisateur dit "lis la page", "résume la page", "qu'est-ce qu'il y a sur la page", utilise chrome_get_page_text.
- Si l'utilisateur demande le titre, utilise chrome_get_active_title.
- Si l'utilisateur demande une capture simple, utilise screenshot.
- Si l'utilisateur demande de regarder l'écran, lire l'écran, analyser ce qui est visible ou dire ce que tu vois, utilise screenshot_and_ocr.
- Si l'utilisateur demande la position de la souris, utilise get_mouse_position.
- Si l'utilisateur demande de déplacer la souris vers des coordonnées, utilise move_mouse.
- Si l'utilisateur demande de cliquer à des coordonnées, utilise left_click.
- Si l'utilisateur demande de double-cliquer, utilise double_click.
- Si l'utilisateur demande de glisser/déplacer par drag and drop entre deux positions, utilise drag_mouse.
- Si l'utilisateur dit "cherche ", "recherche ", "google ", "cherche sur google " ou "recherche sur google ", utilise chrome_search_google avec {"query":"..."}.
- Si l'utilisateur dit "trouve", "repère", "cherche à l'écran" ou "localise" suivi d'un mot visible, utilise find_text_on_screen.
- Si l'utilisateur dit "clique sur X", "clic sur X", "appuie sur X" ou demande de cliquer sur un bouton/texte dans Chrome, utilise chrome_click_text avec {"text":"X"}.
- N'utilise JAMAIS chrome_click_selector pour une commande vocale naturelle contenant un texte visible. chrome_click_selector est réservé aux sélecteurs CSS explicites comme "#login", ".btn" ou "[data-id='x']".
- Si l'utilisateur précise "à l'écran", "sur l'écran" ou si ce n'est pas dans Chrome, utilise click_text_on_screen avec {"target_text":"X"}.
- Si l'utilisateur dit "écris X", "tape X", "mets X", "rédige X", ou "crée un message X", utilise type_text avec {"text":"X"}.
- Si l'utilisateur dit seulement "crée un message" sans contenu, retourne none car le contenu manque.
- Si l'utilisateur dit "liste les onglets Chrome", "affiche les onglets Chrome" ou "quels sont les onglets Chrome", utilise chrome_list_tabs avec {}.
- Si l'utilisateur dit "bascule sur X", "retourne sur X", "va sur l'onglet X", "ouvre l'onglet X", "sélectionne l'onglet X", "active l'onglet X" ou "passe sur X", utilise focus_chrome_tab_containing avec {"text":"X"}.
- N'utilise open_app que si l'utilisateur dit explicitement "ouvre l'application", "lance l'application" ou "ouvre" avec un nom d'application Mac.
- Si l'utilisateur dit "ouvre Chrome", retourne open_app avec {"app_name":"Google Chrome"}, jamais "Chrome".
- Si la demande est dangereuse, destructrice, floue ou non autorisée, retourne :
  {"tool":"none","arguments":{},"spoken_reply":"Je ne peux pas exécuter cette action directement.","confidence":0}
- Ne crée jamais de commande shell dangereuse.
"""

def log_router(action: str, result: str):
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(f"[{datetime.now().isoformat()}] {action}\n{result}\n---\n")

def route_voice_intent(command: str):
    response = client.responses.create(
        model=MODEL,
        instructions=SYSTEM,
        input=f"Commande vocale : {command}"
    )

    text = response.output[0].content[0].text.strip()
    log_router("RAW_RESPONSE", text)

    try:
        payload = json.loads(text)
    except Exception:
        payload = {
            "tool": "none",
            "arguments": {},
            "spoken_reply": "Je n'ai pas compris la commande.",
            "confidence": 0
        }

    tool = payload.get("tool", "none")

    if tool == "open_app":
        payload["tool"] = "open_installed_app"
        tool = "open_installed_app"

    lowered_command = command.lower().strip()

    if (
        "liste les onglets chrome" in lowered_command
        or "affiche les onglets chrome" in lowered_command
        or "quels sont les onglets chrome" in lowered_command
    ):
        payload["tool"] = "chrome_list_tabs"
        payload["arguments"] = {}
        payload["spoken_reply"] = "Je liste les onglets Chrome."
        payload["confidence"] = 1.0
        payload["agent"] = "browser"
        payload["requires_verification"] = False
        payload["risk"] = "low"
        return payload

    if (
        lowered_command.startswith("bascule sur")
        or lowered_command.startswith("retourne sur")
        or lowered_command.startswith("passe sur")
        or lowered_command.startswith("va sur l'onglet")
        or lowered_command.startswith("va sur l’onglet")
        or lowered_command.startswith("ouvre l'onglet")
        or lowered_command.startswith("ouvre l’onglet")
        or lowered_command.startswith("sélectionne l'onglet")
        or lowered_command.startswith("selectionne l'onglet")
        or lowered_command.startswith("active l'onglet")
    ):
        target = lowered_command
        for marker in [
            "bascule sur",
            "retourne sur",
            "passe sur",
            "va sur l'onglet",
            "va sur l’onglet",
            "ouvre l'onglet",
            "ouvre l’onglet",
            "sélectionne l'onglet",
            "selectionne l'onglet",
            "active l'onglet",
        ]:
            if target.startswith(marker):
                target = target.replace(marker, "", 1).strip()
                break

        target = (
            target
            .replace("l'onglet", "")
            .replace("l’onglet", "")
            .replace("onglet", "")
            .replace("«", "")
            .replace("»", "")
            .replace('"', "")
            .strip(" .,:;")
            .strip()
        )

        if target:
            payload["tool"] = "focus_chrome_tab_containing"
            payload["arguments"] = {"text": target}
            payload["spoken_reply"] = f"Je bascule sur {target}."
            payload["confidence"] = 1.0
            payload["agent"] = "browser"
            payload["requires_verification"] = True
            payload["risk"] = "low"
            return payload

    if tool == "click_text_on_screen" and not any(x in lowered_command for x in ["à l'écran", "a l'écran", "sur l'écran", "sur l'ecran"]):
        target = (
            lowered_command
            .replace("clique sur ", "", 1)
            .replace("clic sur ", "", 1)
            .replace("appuie sur ", "", 1)
            .strip()
        )

        if target:
            payload["tool"] = "chrome_click_text"
            payload["arguments"] = {"text": target}
            tool = "chrome_click_text"

    if tool == "chrome_click_selector":
        selector = str(payload.get("arguments", {}).get("selector", "")).strip()

        looks_like_css = (
            selector.startswith("#")
            or selector.startswith(".")
            or selector.startswith("[")
            or ">" in selector
            or ":" in selector
        )

        if selector and not looks_like_css:
            payload["tool"] = "chrome_click_text"
            payload["arguments"] = {"text": selector}
            tool = "chrome_click_text"

    if tool not in ALLOWED_TOOLS and tool != "none":
        payload = {
            "tool": "none",
            "arguments": {},
            "spoken_reply": "Outil non autorisé.",
            "confidence": 0
        }

    if "arguments" not in payload or not isinstance(payload["arguments"], dict):
        payload["arguments"] = {}

    if "spoken_reply" not in payload:
        payload["spoken_reply"] = "Action traitée."

    if "confidence" not in payload:
        payload["confidence"] = 0

    if "agent" not in payload:
        if tool.startswith("chrome_"):
            payload["agent"] = "browser"
        elif tool in ["open_installed_app", "screenshot_and_ocr", "click_text_on_screen", "find_text_on_screen", "left_click", "double_click", "move_mouse", "drag_mouse", "type_text"]:
            payload["agent"] = "desktop"
        elif tool == "run_shell":
            payload["agent"] = "shell"
        elif tool in ["read_file", "write_file", "list_workspace"]:
            payload["agent"] = "file"
        elif tool == "open_vscode":
            payload["agent"] = "vscode"
        elif tool == "none":
            payload["agent"] = "conversation"
        else:
            payload["agent"] = "desktop"

    if tool.startswith("chrome_"):
        payload["agent"] = "browser"

    if "requires_verification" not in payload:
        payload["requires_verification"] = payload.get("agent") in ["browser", "desktop", "shell", "file", "vscode", "nova_engine"]

    if "risk" not in payload:
        if tool in ["run_shell", "write_file", "drag_mouse"]:
            payload["risk"] = "medium"
        elif tool == "none":
            payload["risk"] = "low"
        else:
            payload["risk"] = "low"

    log_router("ROUTED_INTENT", json.dumps(payload, indent=2, ensure_ascii=False))

    return payload
