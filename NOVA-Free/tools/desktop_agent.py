import os
import json
from openai import OpenAI
from dotenv import load_dotenv

from tools.agent_tools import execute_tool

load_dotenv()

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

MODEL = os.getenv("DESKTOP_AGENT_MODEL", os.getenv("OPENAI_MODEL", "gpt-5.4-mini"))

SYSTEM = """
Tu es un agent desktop macOS autonome.

Tu reçois une commande utilisateur libre et le texte OCR visible à l'écran.
Tu dois produire un plan JSON multi-actions.

Format strict :
{
  "steps": [
    {"tool": "nom_outil", "arguments": {}}
  ]
}

Outils principaux :
- open_installed_app {"app_name":"..."}
- chrome_open_url {"url":"https://..."}
- click_text_on_screen {"target_text":"..."}
- find_text_on_screen {"target_text":"..."}
- left_click {"x":0,"y":0}
- type_text {"text":"..."}
- screenshot_and_ocr {}

Règles :
- Si l'utilisateur demande plusieurs actions, crée plusieurs steps.
- Pour ouvrir une app Mac, utilise open_installed_app.
- Pour cliquer un texte visible, utilise click_text_on_screen.
- Pour écrire, utilise type_text.
- Pour écrire dans n'importe quel champ visible, analyse l'OCR et utilise left_click avec les coordonnées estimées du champ, puis type_text.
- Réponds uniquement en JSON.
"""

def build_desktop_plan(user_command, screen_text):
    response = client.responses.create(
        model=MODEL,
        instructions=SYSTEM,
        input=f"Commande : {user_command}\n\nOCR écran :\n{screen_text[:12000]}"
    )

    raw = response.output[0].content[0].text.strip()

    try:
        return json.loads(raw)
    except Exception:
        return {"steps": [], "raw": raw}

def execute_desktop_plan(plan):
    results = []

    for step in plan.get("steps", []):
        tool = step.get("tool")
        arguments = step.get("arguments", {})
        result = execute_tool(tool, arguments)

        results.append({
            "tool": tool,
            "arguments": arguments,
            "result": result
        })

    return results
