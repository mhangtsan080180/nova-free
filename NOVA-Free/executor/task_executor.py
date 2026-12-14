from pathlib import Path
from tools.project_tools import create_python_project
from tools.file_tools import write_file
from state.task_state import load_tasks, save_tasks
from executor.environment_manager import (
    ensure_project_venv,
    install_requirements,
    ensure_dependency,
    patch_flask_dev_server
)

def execute_last_task():

    tasks = load_tasks()

    if not tasks:
        return "Aucune tâche enregistrée."

    task = tasks[-1]
    goal = task["goal"].lower()

    results = []

    # =====================================================
    # Flask app executor simple
    # =====================================================

    if "flask" in goal:

        project_name = "flask_app"

        results.append(
            create_python_project(project_name)
        )

        app_content = """from flask import Flask, jsonify

app = Flask(__name__)

@app.route("/")
def home():
    return "<h1>Accueil Flask OK</h1>"

@app.route("/health")
def health():
    return jsonify({
        "status": "ok"
    }), 200

if __name__ == "__main__":
    app.run(debug=True)
"""

        requirements = "flask\n"

        results.append(
            write_file(
                f"{project_name}/app.py",
                app_content
            )
        )

        results.append(
            write_file(
                f"{project_name}/requirements.txt",
                requirements
            )
        )

        task["status"] = "executed"

        save_tasks(tasks)

        results.append(
            "Projet Flask généré."
        )

        results.append(
            "Commande conseillée :"
        )

        results.append(
            "cd workspace/flask_app && pip install -r requirements.txt && python3 app.py"
        )

        return "\n".join(results)

    return "Aucun executor disponible pour cette tâche."

import subprocess

def test_last_app():

    tasks = load_tasks()

    if not tasks:
        return "Aucune tâche enregistrée."

    task = tasks[-1]
    goal = task["goal"].lower()

    if "flask" not in goal:
        return "Aucun test disponible pour cette application."

    results = []

    try:

        home = subprocess.run(
            ["curl", "-s", "http://127.0.0.1:5000/"],
            capture_output=True,
            text=True,
            timeout=10
        )

        health = subprocess.run(
            ["curl", "-s", "http://127.0.0.1:5000/health"],
            capture_output=True,
            text=True,
            timeout=10
        )

        results.append("===== TEST / =====")
        results.append(home.stdout.strip())

        results.append("===== TEST /health =====")
        results.append(health.stdout.strip())

        task["status"] = "tested"

        save_tasks(tasks)

        results.append("Application testée avec succès.")

        return "\n".join(results)

    except Exception as e:
        return f"Erreur test app : {e}"


def launch_last_app():

    tasks = load_tasks()

    if not tasks:
        return "Aucune tâche enregistrée."

    task = tasks[-1]
    goal = task["goal"].lower()

    if "flask" not in goal:
        return "Aucun launcher disponible."

    root = Path(__file__).resolve().parents[1]
    project_path = root / "workspace" / "flask_app"
    log_file = root / "logs" / "flask_app.log"
    pid_file = root / "state" / "flask_app.pid"

    log_file.parent.mkdir(parents=True, exist_ok=True)
    pid_file.parent.mkdir(parents=True, exist_ok=True)

    try:
        env = ensure_project_venv(project_path)
        python_bin = env["python_bin"]

        install_requirements(project_path, python_bin)
        ensure_dependency(python_bin, "flask", "Flask")
        patch_flask_dev_server(project_path / "app.py")

    except Exception as e:
        return f"Erreur préparation environnement:\n{e}"

    log_handle = log_file.open("a", encoding="utf-8")

    process = subprocess.Popen(
        [str(python_bin), "app.py"],
        cwd=str(project_path),
        stdout=log_handle,
        stderr=log_handle,
        start_new_session=True
    )

    pid_file.write_text(str(process.pid), encoding="utf-8")

    task["status"] = "running"
    save_tasks(tasks)

    return (
        f"Application Flask lancée.\n"
        f"PID : {process.pid}\n"
        f"Python : {python_bin}\n"
        f"Logs : {log_file}"
    )

def stop_last_app():

    tasks = load_tasks()

    if not tasks:
        return "Aucune tâche enregistrée."

    results = []

    pid_file = (
        Path(__file__).resolve().parents[1]
        / "state"
        / "flask_app.pid"
    )

    # ============================================
    # tentative kill PID sauvegardé
    # ============================================

    if pid_file.exists():

        pid = pid_file.read_text(
            encoding="utf-8"
        ).strip()

        if pid:

            process = subprocess.run(
                ["kill", pid],
                capture_output=True,
                text=True
            )

            results.append(
                f"Tentative arrêt PID : {pid}"
            )

            if process.stderr.strip():
                results.append(process.stderr.strip())

        pid_file.unlink(missing_ok=True)

    # ============================================
    # fallback kill port 5000
    # ============================================

    port_process = subprocess.run(
        "lsof -ti :5000",
        shell=True,
        capture_output=True,
        text=True
    )

    pids = [
        p.strip()
        for p in port_process.stdout.splitlines()
        if p.strip()
    ]

    if pids:

        subprocess.run(
            ["kill"] + pids,
            capture_output=True,
            text=True
        )

        results.append(
            "Process stoppés port 5000 : "
            + ", ".join(pids)
        )

    else:
        results.append(
            "Aucun process actif sur port 5000."
        )

    task = tasks[-1]
    task["status"] = "stopped"

    save_tasks(tasks)

    results.append("Application arrêtée.")

    return "\n".join(results)
