"""Inventaire local : aucun lancement, téléchargement, ni accès aux clés."""
import os
from pathlib import Path
import shutil

def tool(name):
    return any(os.access(str(Path(base) / name), os.X_OK)
               and (Path(base) / name).is_file()
               for base in ("/opt/homebrew/bin", "/usr/local/bin"))

def application(name):
    return any((base / name / "Contents" / "MacOS").is_dir()
               for base in (Path("/Applications"), Path.home() / "Applications"))

def ollama_installed():
    return bool(shutil.which("ollama") or tool("ollama") or application("Ollama.app"))

def status():
    return {"montage": tool("ffmpeg") and tool("ffprobe"),
            "mp4": bool(shutil.which("ffprobe") or tool("ffprobe")),
            "chrome": application("Google Chrome.app"),
            "ollama": ollama_installed()}
