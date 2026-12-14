import subprocess
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT / "workspace"

def open_vscode(path="."):
    target = (WORKSPACE / path).resolve()

    if shutil.which("code"):
        subprocess.run(["code", str(target)], check=False)
        return f"VS Code ouvert avec code : {target}"

    subprocess.run(["open", "-a", "Visual Studio Code", str(target)], check=False)
    return f"VS Code ouvert via macOS : {target}"

def open_file_in_vscode(path: str):
    target = Path(path).expanduser()

    if not target.is_absolute():
        target = (ROOT / path).resolve()

    if shutil.which("code"):
        subprocess.run(["code", str(target)], check=False)
        return f"Fichier ouvert dans VSCode avec code : {target}"

    subprocess.run(["open", "-a", "Visual Studio Code", str(target)], check=False)
    return f"Fichier ouvert dans VSCode via macOS : {target}"

def save_current_file_in_vscode():
    from tools.mac_control_tools import focus_app, press_key

    focus_app("Visual Studio Code")
    press_key("cmd+s")

    return "Fichier courant sauvegardé dans VSCode."

