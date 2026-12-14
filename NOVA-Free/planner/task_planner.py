from openai import OpenAI
from dotenv import load_dotenv
import os
import json

load_dotenv()

client = OpenAI(
    api_key=os.getenv("OPENAI_API_KEY")
)

MODEL = os.getenv(
    "OPENAI_MODEL",
    "gpt-5.4-mini"
)

SYSTEM = """
Tu es un planner d'agent IA développeur.

Tu transformes un objectif utilisateur
en étapes techniques simples et exécutables.

Réponds UNIQUEMENT en JSON valide.

Format :

{
  "goal": "...",
  "steps": [
    {
      "id": 1,
      "action": "...",
      "description": "..."
    }
  ]
}
"""

def build_plan(goal):

    response = client.responses.create(
        model=MODEL,
        instructions=SYSTEM,
        input=f"Objectif : {goal}"
    )

    text = response.output[0].content[0].text

    try:
        return json.loads(text)
    except Exception:
        return {
            "goal": goal,
            "steps": [
                {
                    "id": 1,
                    "action": "manual",
                    "description": text
                }
            ]
        }