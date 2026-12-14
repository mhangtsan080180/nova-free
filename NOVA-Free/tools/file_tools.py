from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT / "workspace"
LOG_FILE = ROOT / "logs" / "actions.log"

def log_action(action: str, result: str):
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(f"[{datetime.now().isoformat()}] {action}\n{result}\n---\n")

def safe_path(relative_path: str) -> Path:
    base = WORKSPACE.resolve()
    incoming = Path(relative_path).expanduser()

    if incoming.is_absolute():
        target = incoming.resolve()
    else:
        target = (WORKSPACE / relative_path).resolve()

    if not str(target).startswith(str(base)):
        raise ValueError("Chemin refusé : sortie du workspace interdite.")

    return target

def write_file(relative_path: str, content: str):
    target = safe_path(relative_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    result = f"Fichier écrit : {target}"
    log_action(f"WRITE_FILE: {relative_path}", result)
    return result

def read_file(relative_path: str):
    target = safe_path(relative_path)

    if not target.exists():
        return "Fichier introuvable."

    content = target.read_text(encoding="utf-8")
    log_action(f"READ_FILE: {relative_path}", f"{len(content)} caractères lus.")
    return content

def list_workspace():
    files = sorted(
        str(p.relative_to(ROOT))
        for p in ROOT.rglob("*")
        if p.is_file()
        and ".git" not in p.parts
        and "__pycache__" not in p.parts
        and "venv" not in p.parts
        and "_archives" not in p.parts
        and "logs" not in p.parts
        and "voice" not in p.parts
        and "screenshots" not in p.parts
        and "browser_profile" not in p.parts
        and "_snapshots" not in p.parts
        and "_versions" not in p.parts
        and "workspace" not in p.parts
        and p.name != ".DS_Store"
        and p.name != ".env"
        and not p.name.endswith(".rtf")
        and not p.name.endswith(".pdf")
        and ".bak" not in p.name
    )

    if not files:
        return "Workspace vide."

    result = "\n".join(files)
    log_action("LIST_WORKSPACE", result)
    return result
