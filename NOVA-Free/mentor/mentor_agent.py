from pathlib import Path
from openai import OpenAI
from dotenv import load_dotenv
import os

load_dotenv()

ROOT = Path(__file__).resolve().parents[1]

CONTEXT_FILE = ROOT / "memory" / "project_context.md"

client = OpenAI(
    api_key=os.getenv("OPENAI_API_KEY")
)

MODEL = os.getenv(
    "OPENAI_MODEL",
    "gpt-5.4-mini"
)

SYSTEM_PROMPT = """
Tu es un mentor technique local spécialisé agents IA autonomes.

Tu dois :
- analyser le contexte projet,
- proposer la prochaine étape logique,
- éviter les réécritures massives,
- proposer des patchs ciblés,
- préserver l'architecture existante,
- travailler étape par étape.

Réponse concise et opérationnelle.
"""

def read_context():

    if not CONTEXT_FILE.exists():
        return "Aucun contexte projet."

    return CONTEXT_FILE.read_text(
        encoding="utf-8"
    )

def append_context(text):

    with CONTEXT_FILE.open(
        "a",
        encoding="utf-8"
    ) as f:
        f.write("\n\n")
        f.write(text)

def ask_mentor(question):

    context = read_context()

    response = client.responses.create(
        model=MODEL,
        instructions=SYSTEM_PROMPT,
        input=f"""
CONTEXTE PROJET :

{context}

QUESTION :

{question}
"""
    )

    answer = response.output[0].content[0].text

    append_context(
        f"## Question\n{question}\n\n## Réponse\n{answer}"
    )

    return answer