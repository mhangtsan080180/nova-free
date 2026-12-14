import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT / "workspace"

def create_python_project(name):
    project = WORKSPACE / name
    project.mkdir(parents=True, exist_ok=True)

    (project / "main.py").write_text(
        'print("hello project")\n',
        encoding="utf-8"
    )

    (project / "requirements.txt").write_text(
        "",
        encoding="utf-8"
    )

    return f"Projet Python créé : {project}"

def create_project_folder(name):
    raw_name = str(name or "").strip()

    if not raw_name:
        raise ValueError("Nom de projet obligatoire.")

    incoming = Path(raw_name).expanduser()

    if incoming.is_absolute() or ".." in incoming.parts:
        raise ValueError("Nom de projet refusé : chemin invalide.")

    base = WORKSPACE.resolve()
    project = (WORKSPACE / incoming).resolve()

    try:
        project.relative_to(base)
    except ValueError:
        raise ValueError("Nom de projet refusé : sortie du workspace interdite.")

    project.mkdir(parents=True, exist_ok=True)

    return f"Dossier projet créé : {project}"

def create_react_project(name):
    command = f"npm create vite@latest {name} -- --template react"

    process = subprocess.run(
        command,
        shell=True,
        cwd=str(WORKSPACE),
        capture_output=True,
        text=True
    )

    result = process.stdout + "\n" + process.stderr
    return result.strip()