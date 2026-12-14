import subprocess
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).resolve().parents[1]
LOG_FILE = ROOT / "logs" / "actions.log"

BLOCKED_PATTERNS = [
    "rm -rf",
    "sudo",
    "mkfs",
    "diskutil erase",
    ":(){",
    "chmod -R 777",
    "chown -R",
    "shutdown",
    "reboot",
]

def log_action(action: str, result: str):
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(f"[{datetime.now().isoformat()}] {action}\n{result}\n---\n")

def is_blocked(command: str) -> bool:
    lowered = command.lower()
    return any(pattern in lowered for pattern in BLOCKED_PATTERNS)

def run_shell(command: str):
    if is_blocked(command):
        result = "Commande bloquée par sécurité."
        log_action(f"BLOCKED: {command}", result)
        return result

    process = subprocess.run(
        command,
        shell=True,
        cwd=str(ROOT / "workspace"),
        capture_output=True,
        text=True,
        timeout=60
    )

    output = process.stdout.strip()
    error = process.stderr.strip()

    result = ""
    if output:
        result += output
    if error:
        result += "\nERREUR:\n" + error

    if not result:
        result = "Commande exécutée sans sortie."

    log_action(f"SHELL: {command}", result)
    return result
