from pathlib import Path
import subprocess
from difflib import get_close_matches

APP_DIRS = [
    Path("/Applications"),
    Path("/System/Applications"),
    Path("/System/Applications/Utilities"),
    Path.home() / "Applications"
]

def list_installed_apps():
    apps = []

    for app_dir in APP_DIRS:
        if not app_dir.exists():
            continue

        for app in app_dir.rglob("*.app"):
            apps.append(app.stem)

    return sorted(set(apps))

def open_installed_app(app_name):
    apps = list_installed_apps()

    if not apps:
        return "Aucune application trouvée."

    lowered = app_name.lower()

    exact_matches = [
        app for app in apps
        if app.lower() == lowered
    ]

    if exact_matches:
        matched = exact_matches[0]
    else:
        contains_matches = [
            app for app in apps
            if lowered in app.lower()
        ]

        if contains_matches:
            matched = sorted(
                contains_matches,
                key=lambda x: len(x)
            )[0]
        else:
            suggestions = get_close_matches(
                app_name,
                apps,
                n=5,
                cutoff=0.35
            )

            return {
                "opened": False,
                "requested": app_name,
                "reason": "no_safe_exact_or_contains_match",
                "suggestions": suggestions,
                "available_examples": apps[:50]
            }

    process = subprocess.run(
        ["open", "-a", matched],
        capture_output=True,
        text=True
    )

    if process.returncode != 0:
        return f"Erreur ouverture application : {matched}\n{process.stderr.strip()}"

    return {
        "opened": True,
        "requested": app_name,
        "matched": matched
    }
