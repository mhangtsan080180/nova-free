from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
LOG_FILE = ROOT / "logs" / "flask_app.log"

def read_flask_logs():

    if not LOG_FILE.exists():
        return "Aucun log Flask trouvé."

    content = LOG_FILE.read_text(
        encoding="utf-8",
        errors="ignore"
    )

    if not content.strip():
        return "Logs Flask vides."

    return content[-5000:]

def test_flask_endpoints():

    results = {}

    for name, url in {
        "home": "http://127.0.0.1:5000/",
        "health": "http://127.0.0.1:5000/health",
    }.items():

        process = subprocess.run(
            ["curl", "-s", "-i", url],
            capture_output=True,
            text=True,
            timeout=10
        )

        results[name] = {
            "returncode": process.returncode,
            "stdout": process.stdout,
            "stderr": process.stderr,
        }

    return results

def validate_flask_app():

    logs = read_flask_logs()
    endpoints = test_flask_endpoints()

    ok = True

    for result in endpoints.values():
        if result["returncode"] != 0:
            ok = False

        if "HTTP/1.1 200" not in result["stdout"] and "HTTP/1.0 200" not in result["stdout"]:
            ok = False

    return {
        "ok": ok,
        "logs": logs,
        "endpoints": endpoints,
    }