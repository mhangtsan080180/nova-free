from __future__ import annotations

import re
import textwrap
from typing import Any


def _clean(value: str) -> str:
    return textwrap.dedent(value).strip() + "\n"


def _normalize(value: str) -> str:
    raw = str(value or "").lower()
    replacements = {
        "é": "e", "è": "e", "ê": "e", "ë": "e",
        "à": "a", "â": "a",
        "ù": "u", "û": "u",
        "î": "i", "ï": "i",
        "ô": "o",
        "ç": "c",
        "’": "'",
    }
    for src, dst in replacements.items():
        raw = raw.replace(src, dst)
    raw = re.sub(r"[^a-z0-9]+", " ", raw)
    return re.sub(r"\s+", " ", raw).strip()


def _slugify_project_name(command: str, fallback: str = "nova_project_python") -> str:
    text = _normalize(command)

    for token in [
        "nova", "ouvre", "ouvrir", "utilise", "vs code", "vscode",
        "visual studio code", "cree", "creer", "fais", "developpe",
        "un", "une", "le", "la", "les", "des", "du", "de", "en",
        "python", "projet", "application", "app", "complexe", "complete",
        "complet", "avec", "readme", "tests", "test", "fichier", "fichiers",
        "multi", "module", "modules",
    ]:
        text = re.sub(r"\b" + re.escape(token) + r"\b", " ", text)

    text = re.sub(r"[^a-z0-9]+", "_", text)
    text = re.sub(r"_+", "_", text).strip("_")

    if not text:
        text = fallback

    if not text.endswith("_python"):
        text += "_python"

    return text[:80]


def _has_any(normalized: str, markers: list[str]) -> bool:
    return any(marker in normalized for marker in markers)


def is_complex_project_request(command: str, kind: str = "") -> bool:
    n = _normalize(command)

    complexity_markers = [
        "complexe",
        "complet",
        "complete",
        "avance",
        "avancee",
        "multi fichier",
        "multi fichiers",
        "plusieurs fichiers",
        "architecture",
        "structure",
        "modules",
        "module",
        "readme",
        "requirements",
        "env",
        "configuration",
        "tests",
        "test runtime",
        "pytest",
        "interface",
        "export csv",
        "export json",
        "dashboard",
        "api",
        "base de donnees",
        "sqlite",
        "crud",
        "saas",
    ]

    if _has_any(n, complexity_markers):
        return True

    if kind == "gmail_scraper" and _has_any(
        n,
        ["interface", "export", "csv", "env", "avance", "complete", "complet"],
    ):
        return True

    if kind == "wordpress_plugin":
        return True

    if kind == "dashboard_html_js":
        return True

    return False


def _is_dashboard_html_js_family_request(normalized_command: str) -> bool:
    n = normalized_command

    explicit_dashboard = _has_any(
        n,
        [
            "dashboard",
            "tableau de bord",
            "interface dashboard",
            "dashboard html",
            "dashboard js",
            "dashboard javascript",
        ],
    )

    if explicit_dashboard:
        return True

    html_target = "html" in n
    js_target = (
        "javascript" in n
        or "html js" in n
        or "html javascript" in n
        or " js " in f" {n} "
        or " js/" in f" {n} "
        or "/js" in f" {n} "
    )

    if html_target and js_target:
        return True

    kpi_target = "kpi" in n
    chart_target = _has_any(
        n,
        [
            "graphique",
            "graphiques",
            "chart",
            "charts",
            "courbe",
            "courbes",
        ],
    )

    if kpi_target and chart_target:
        return True

    return False


def detect_complex_project_family(command: str, kind: str = "") -> str:
    n = _normalize(command)

    if kind == "dashboard_html_js" or _is_dashboard_html_js_family_request(n):
        return "dashboard_html_js"

    if kind == "wordpress_plugin" or _has_any(
        n,
        ["wordpress", "word press", "plugin wordpress", "plugin wp", "shortcode"],
    ):
        return "wordpress_plugin"

    if kind == "gmail_scraper" or _has_any(
        n,
        ["gmail", "imap", "mail scraper", "email scraper"],
    ):
        return "gmail_scraper_advanced"

    if _has_any(
        n,
        [
            "gestion de taches",
            "gestion des taches",
            "taches",
            "todo",
            "to do",
            "task manager",
            "task",
            "liste de taches",
        ],
    ):
        return "task_manager"

    if _has_any(n, ["api", "backend", "serveur", "server"]):
        return "python_api_skeleton"

    return "python_complex_app"


def _write_step(path: str, content: str) -> dict[str, Any]:
    return {
        "action": "write_file",
        "path": path,
        "content": content,
        "text": "",
        "command": "",
        "url": "",
    }


def _run_step(command: str) -> dict[str, Any]:
    return {
        "action": "run_shell",
        "command": command,
        "text": "",
        "url": "",
    }


def _gmail_files(project: str, goal: str) -> list[tuple[str, str]]:
    return [
        (
            f"{project}/README.md",
            _clean(f"""
            # Gmail Scraper Python

            Projet généré par NOVA Project Factory V1.

            Objectif utilisateur :
            {goal}

            ## Fonctionnalités

            - lecture Gmail via IMAP sécurisé ;
            - parsing propre des messages ;
            - export JSON ;
            - export CSV ;
            - configuration par variables d'environnement ;
            - mode self-test sans identifiants ;
            - structure multi-fichiers maintenable.

            ## Configuration

            Copie `.env.example`, puis définis :

            - `IMAP_USER`
            - `IMAP_APP_PASSWORD`
            - `IMAP_HOST`
            - `IMAP_MAILBOX`
            - `IMAP_SEARCH`
            - `IMAP_LIMIT`

            Gmail exige généralement un mot de passe d'application.
            """),
        ),
        (
            f"{project}/requirements.txt",
            _clean("""
            # Aucune dépendance externe requise pour la V1.
            # Le projet utilise uniquement la bibliothèque standard Python.
            """),
        ),
        (
            f"{project}/.env.example",
            _clean("""
            IMAP_HOST=imap.gmail.com
            IMAP_USER=ton.email@gmail.com
            IMAP_APP_PASSWORD=mot_de_passe_application
            IMAP_MAILBOX=INBOX
            IMAP_SEARCH=ALL
            IMAP_LIMIT=10
            EXPORT_JSON=gmail_export.json
            EXPORT_CSV=gmail_export.csv
            """),
        ),
        (
            f"{project}/main.py",
            _clean("""
            #!/usr/bin/env python3
            from app.ui import run

            if __name__ == "__main__":
                run()
            """),
        ),
        (
            f"{project}/app/__init__.py",
            _clean("""
            __all__ = [
                "config",
                "gmail_client",
                "parser",
                "exporter",
                "ui",
            ]
            """),
        ),
        (
            f"{project}/app/config.py",
            _clean("""
            import os
            from dataclasses import dataclass


            @dataclass
            class AppConfig:
                host: str = os.getenv("IMAP_HOST", "imap.gmail.com")
                user: str = os.getenv("IMAP_USER", "")
                password: str = os.getenv("IMAP_APP_PASSWORD", "")
                mailbox: str = os.getenv("IMAP_MAILBOX", "INBOX")
                search: str = os.getenv("IMAP_SEARCH", "ALL")
                limit: int = int(os.getenv("IMAP_LIMIT", "10"))
                export_json: str = os.getenv("EXPORT_JSON", "gmail_export.json")
                export_csv: str = os.getenv("EXPORT_CSV", "gmail_export.csv")

                def validate_for_real_run(self) -> None:
                    if not self.user or not self.password:
                        raise RuntimeError(
                            "Configuration manquante : définis IMAP_USER et IMAP_APP_PASSWORD."
                        )
            """),
        ),
        (
            f"{project}/app/gmail_client.py",
            _clean("""
            import imaplib


            def fetch_raw_messages(config):
                config.validate_for_real_run()
                raw_messages = []

                with imaplib.IMAP4_SSL(config.host) as imap:
                    imap.login(config.user, config.password)
                    imap.select(config.mailbox)

                    status, data = imap.search(None, config.search)
                    if status != "OK":
                        raise RuntimeError("Recherche IMAP échouée.")

                    ids = data[0].split()[-config.limit:]

                    for msg_id in reversed(ids):
                        status, msg_data = imap.fetch(msg_id, "(RFC822)")
                        if status != "OK" or not msg_data or not msg_data[0]:
                            continue
                        raw_messages.append(msg_data[0][1])

                return raw_messages
            """),
        ),
        (
            f"{project}/app/parser.py",
            _clean("""
            from email import policy
            from email.header import decode_header
            from email.parser import BytesParser


            def decode_value(value):
                if not value:
                    return ""

                decoded = []

                for part, encoding in decode_header(value):
                    if isinstance(part, bytes):
                        decoded.append(part.decode(encoding or "utf-8", errors="replace"))
                    else:
                        decoded.append(str(part))

                return "".join(decoded)


            def extract_text(message):
                if message.is_multipart():
                    for part in message.walk():
                        content_type = part.get_content_type()
                        disposition = str(part.get("Content-Disposition") or "").lower()

                        if content_type == "text/plain" and "attachment" not in disposition:
                            try:
                                return part.get_content()
                            except Exception:
                                payload = part.get_payload(decode=True) or b""
                                return payload.decode("utf-8", errors="replace")

                    return ""

                try:
                    return message.get_content()
                except Exception:
                    payload = message.get_payload(decode=True) or b""
                    return payload.decode("utf-8", errors="replace")


            def parse_message(raw_bytes):
                message = BytesParser(policy=policy.default).parsebytes(raw_bytes)

                return {
                    "from": decode_value(message.get("From", "")),
                    "to": decode_value(message.get("To", "")),
                    "subject": decode_value(message.get("Subject", "")),
                    "date": decode_value(message.get("Date", "")),
                    "body": extract_text(message)[:5000],
                }
            """),
        ),
        (
            f"{project}/app/exporter.py",
            _clean("""
            import csv
            import json


            EXPORT_FIELDS = ["from", "to", "subject", "date", "body"]


            def export_json(messages, path):
                with open(path, "w", encoding="utf-8") as handle:
                    json.dump(messages, handle, indent=2, ensure_ascii=False)


            def export_csv(messages, path):
                with open(path, "w", encoding="utf-8", newline="") as handle:
                    writer = csv.DictWriter(handle, fieldnames=EXPORT_FIELDS)
                    writer.writeheader()

                    for message in messages:
                        writer.writerow({field: message.get(field, "") for field in EXPORT_FIELDS})
            """),
        ),
        (
            f"{project}/app/ui.py",
            _clean("""
            import argparse

            from .config import AppConfig
            from .exporter import export_csv, export_json
            from .gmail_client import fetch_raw_messages
            from .parser import parse_message


            SAMPLE_MESSAGE = (
                b"From: Test <test@example.com>\\n"
                b"To: Alexandre <alexandre@example.com>\\n"
                b"Subject: NOVA self test\\n"
                b"Date: Thu, 18 Jun 2026 00:00:00 +0200\\n"
                b"\\n"
                b"Message de test NOVA."
            )


            def build_parser():
                parser = argparse.ArgumentParser(description="Gmail Scraper Python multi-fichiers.")
                parser.add_argument("--self-test", action="store_true")
                parser.add_argument("--json", dest="export_json", default=None)
                parser.add_argument("--csv", dest="export_csv", default=None)
                return parser


            def run(argv=None):
                parser = build_parser()
                args = parser.parse_args(argv)

                if args.self_test:
                    parsed = parse_message(SAMPLE_MESSAGE)
                    assert parsed["subject"] == "NOVA self test"
                    print("GMAIL_COMPLEX_SCRAPER_SELF_TEST_OK")
                    return

                config = AppConfig()

                if args.export_json:
                    config.export_json = args.export_json

                if args.export_csv:
                    config.export_csv = args.export_csv

                raw_messages = fetch_raw_messages(config)
                messages = [parse_message(raw) for raw in raw_messages]

                export_json(messages, config.export_json)
                export_csv(messages, config.export_csv)

                print(f"Export terminé : {len(messages)} messages.")
                print(f"JSON : {config.export_json}")
                print(f"CSV : {config.export_csv}")
            """),
        ),
        (
            f"{project}/tests/test_parser.py",
            _clean("""
            from pathlib import Path
            import sys

            ROOT = Path(__file__).resolve().parents[1]
            sys.path.insert(0, str(ROOT))

            from app.parser import parse_message


            def test_parse_message():
                raw = (
                    b"From: Test <test@example.com>\\n"
                    b"To: Alexandre <alexandre@example.com>\\n"
                    b"Subject: Parser OK\\n"
                    b"\\n"
                    b"Corps du message."
                )

                parsed = parse_message(raw)

                assert parsed["subject"] == "Parser OK"
                assert "Corps du message" in parsed["body"]


            if __name__ == "__main__":
                test_parse_message()
                print("GMAIL_COMPLEX_TEST_PARSER_OK")
            """),
        ),
    ]


def _task_manager_files(project: str, goal: str) -> list[tuple[str, str]]:
    return [
        (
            f"{project}/README.md",
            _clean(f"""
            # Task Manager Python

            Projet métier généré par NOVA Project Factory V1.1.

            Objectif utilisateur :
            {goal}

            ## Fonctionnalités

            - ajouter une tâche ;
            - lister les tâches ;
            - marquer une tâche comme terminée ;
            - supprimer une tâche ;
            - stocker les données en JSON ;
            - configurer le fichier de données par variable d'environnement ;
            - lancer un self-test sans dépendance externe ;
            - exécuter un test métier isolé.

            ## Commandes

            ```bash
            python3 main.py --self-test
            python3 main.py add "Préparer le projet"
            python3 main.py list
            python3 main.py done 1
            python3 main.py delete 1
            ```

            ## Configuration

            ```bash
            export TASK_MANAGER_DATA_FILE=tasks.json
            ```
            """),
        ),
        (
            f"{project}/requirements.txt",
            _clean("""
            # Aucune dépendance externe requise pour la V1.1.
            # Le projet utilise uniquement la bibliothèque standard Python.
            """),
        ),
        (
            f"{project}/.env.example",
            _clean("""
            TASK_MANAGER_DATA_FILE=tasks.json
            """),
        ),
        (
            f"{project}/main.py",
            _clean("""
            #!/usr/bin/env python3
            from app.ui import run

            if __name__ == "__main__":
                run()
            """),
        ),
        (
            f"{project}/app/__init__.py",
            _clean("""
            __all__ = [
                "config",
                "storage",
                "tasks",
                "ui",
            ]
            """),
        ),
        (
            f"{project}/app/config.py",
            _clean("""
            import os
            from dataclasses import dataclass


            @dataclass
            class AppConfig:
                data_file: str = os.getenv("TASK_MANAGER_DATA_FILE", "tasks.json")
            """),
        ),
        (
            f"{project}/app/storage.py",
            _clean("""
            import json
            from pathlib import Path


            def load_tasks(path):
                target = Path(path)

                if not target.exists():
                    return []

                raw = target.read_text(encoding="utf-8").strip()

                if not raw:
                    return []

                data = json.loads(raw)

                if not isinstance(data, list):
                    raise ValueError("Le fichier de tâches doit contenir une liste JSON.")

                return data


            def save_tasks(path, tasks):
                target = Path(path)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(
                    json.dumps(tasks, indent=2, ensure_ascii=False),
                    encoding="utf-8",
                )
            """),
        ),
        (
            f"{project}/app/tasks.py",
            _clean("""
            from datetime import datetime


            def _now():
                return datetime.now().isoformat(timespec="seconds")


            def next_task_id(tasks):
                ids = []

                for task in tasks:
                    try:
                        ids.append(int(task.get("id", 0)))
                    except Exception:
                        continue

                return (max(ids) if ids else 0) + 1


            def create_task(tasks, title):
                clean_title = str(title or "").strip()

                if not clean_title:
                    raise ValueError("Le titre de la tâche est obligatoire.")

                task = {
                    "id": next_task_id(tasks),
                    "title": clean_title,
                    "done": False,
                    "created_at": _now(),
                    "completed_at": "",
                }

                tasks.append(task)
                return task


            def list_tasks(tasks, include_done=True):
                if include_done:
                    return list(tasks)

                return [task for task in tasks if not task.get("done")]


            def find_task(tasks, task_id):
                wanted = int(task_id)

                for task in tasks:
                    if int(task.get("id", 0)) == wanted:
                        return task

                return None


            def complete_task(tasks, task_id):
                task = find_task(tasks, task_id)

                if not task:
                    raise ValueError(f"Tâche introuvable : {task_id}")

                task["done"] = True
                task["completed_at"] = _now()

                return task


            def delete_task(tasks, task_id):
                task = find_task(tasks, task_id)

                if not task:
                    raise ValueError(f"Tâche introuvable : {task_id}")

                tasks.remove(task)
                return task
            """),
        ),
        (
            f"{project}/app/ui.py",
            _clean("""
            import argparse
            from pathlib import Path
            import tempfile

            from .config import AppConfig
            from .storage import load_tasks, save_tasks
            from .tasks import create_task, list_tasks, complete_task, delete_task


            def build_parser():
                parser = argparse.ArgumentParser(description="Gestionnaire de tâches Python.")
                parser.add_argument("--self-test", action="store_true")

                subparsers = parser.add_subparsers(dest="command")

                add_parser = subparsers.add_parser("add", help="Ajouter une tâche")
                add_parser.add_argument("title")

                list_parser = subparsers.add_parser("list", help="Lister les tâches")
                list_parser.add_argument("--active", action="store_true")

                done_parser = subparsers.add_parser("done", help="Terminer une tâche")
                done_parser.add_argument("id", type=int)

                delete_parser = subparsers.add_parser("delete", help="Supprimer une tâche")
                delete_parser.add_argument("id", type=int)

                return parser


            def format_task(task):
                status = "OK" if task.get("done") else "TODO"
                return f"[{status}] #{task.get('id')} {task.get('title')}"


            def run_self_test():
                with tempfile.TemporaryDirectory() as tmp:
                    data_file = str(Path(tmp) / "tasks.json")
                    tasks = []

                    first = create_task(tasks, "Tester NOVA")
                    second = create_task(tasks, "Valider le CRUD")

                    assert first["id"] == 1
                    assert second["id"] == 2
                    assert len(list_tasks(tasks)) == 2

                    complete_task(tasks, 1)
                    assert tasks[0]["done"] is True

                    deleted = delete_task(tasks, 2)
                    assert deleted["title"] == "Valider le CRUD"

                    save_tasks(data_file, tasks)
                    loaded = load_tasks(data_file)

                    assert len(loaded) == 1
                    assert loaded[0]["title"] == "Tester NOVA"

                print("TASK_MANAGER_SELF_TEST_OK")


            def run(argv=None):
                parser = build_parser()
                args = parser.parse_args(argv)

                if args.self_test:
                    run_self_test()
                    return

                config = AppConfig()
                tasks = load_tasks(config.data_file)

                if args.command == "add":
                    task = create_task(tasks, args.title)
                    save_tasks(config.data_file, tasks)
                    print("Tâche ajoutée :", format_task(task))
                    return

                if args.command == "list":
                    selected = list_tasks(tasks, include_done=not args.active)

                    if not selected:
                        print("Aucune tâche.")
                        return

                    for task in selected:
                        print(format_task(task))

                    return

                if args.command == "done":
                    task = complete_task(tasks, args.id)
                    save_tasks(config.data_file, tasks)
                    print("Tâche terminée :", format_task(task))
                    return

                if args.command == "delete":
                    task = delete_task(tasks, args.id)
                    save_tasks(config.data_file, tasks)
                    print("Tâche supprimée :", format_task(task))
                    return

                parser.print_help()
            """),
        ),
        (
            f"{project}/tests/test_tasks.py",
            _clean("""
            from pathlib import Path
            import sys

            ROOT = Path(__file__).resolve().parents[1]
            sys.path.insert(0, str(ROOT))

            from app.tasks import create_task, list_tasks, complete_task, delete_task


            def test_task_crud():
                tasks = []

                first = create_task(tasks, "Créer le projet")
                second = create_task(tasks, "Tester le projet")

                assert first["id"] == 1
                assert second["id"] == 2
                assert len(list_tasks(tasks)) == 2

                complete_task(tasks, 1)
                assert tasks[0]["done"] is True

                active = list_tasks(tasks, include_done=False)
                assert len(active) == 1
                assert active[0]["id"] == 2

                deleted = delete_task(tasks, 2)
                assert deleted["title"] == "Tester le projet"
                assert len(tasks) == 1


            if __name__ == "__main__":
                test_task_crud()
                print("TASK_MANAGER_TEST_CRUD_OK")
            """),
        ),
    ]

def _fastapi_backend_files(project: str, goal: str) -> list[tuple[str, str]]:
    return [
        (
            f"{project}/README.md",
            _clean(f"""
            # FastAPI Backend Python

            Projet API généré par NOVA Project Factory V1.2.

            Objectif utilisateur :
            {goal}

            ## Fonctionnalités

            - API FastAPI complète ;
            - endpoint santé `/health` ;
            - CRUD tâches via API REST ;
            - stockage JSON local ;
            - configuration par variable d'environnement ;
            - self-test via `TestClient` ;
            - test API isolé ;
            - lancement serveur avec Uvicorn.

            ## Installation

            ```bash
            python3 -m venv .venv
            .venv/bin/python -m pip install -r requirements.txt
            ```

            ## Tests

            ```bash
            .venv/bin/python main.py --self-test
            .venv/bin/python tests/test_api.py
            ```

            ## Lancement

            ```bash
            .venv/bin/python main.py
            ```

            API par défaut :

            ```text
            http://127.0.0.1:8000
            ```
            """),
        ),
        (
            f"{project}/requirements.txt",
            _clean("""
            fastapi>=0.111.0
            uvicorn>=0.30.0
            httpx>=0.27.0
            """),
        ),
        (
            f"{project}/.env.example",
            _clean("""
            NOVA_API_DATA_FILE=api_tasks.json
            NOVA_API_HOST=127.0.0.1
            NOVA_API_PORT=8000
            """),
        ),
        (
            f"{project}/main.py",
            _clean("""
            #!/usr/bin/env python3
            import argparse
            import os
            from pathlib import Path
            import tempfile
            import warnings

            import uvicorn

            from app.main import app


            def run_self_test():
                data_file = str(Path(tempfile.gettempdir()) / "nova_fastapi_backend_self_test.json")
                Path(data_file).unlink(missing_ok=True)
                os.environ["NOVA_API_DATA_FILE"] = data_file

                warnings.filterwarnings(
                    "ignore",
                    message=r"Using `httpx` with `starlette\\.testclient` is deprecated.*",
                )
                from fastapi.testclient import TestClient

                client = TestClient(app)

                health = client.get("/health")
                assert health.status_code == 200
                assert health.json()["status"] == "ok"

                created = client.post("/tasks", json={"title": "Tester NOVA API"})
                assert created.status_code == 201
                payload = created.json()
                assert payload["id"] == 1
                assert payload["title"] == "Tester NOVA API"
                assert payload["done"] is False

                listed = client.get("/tasks")
                assert listed.status_code == 200
                assert len(listed.json()) >= 1

                done = client.patch("/tasks/1/done")
                assert done.status_code == 200
                assert done.json()["done"] is True

                deleted = client.delete("/tasks/1")
                assert deleted.status_code == 200
                assert deleted.json()["id"] == 1

                Path(data_file).unlink(missing_ok=True)
                print("FASTAPI_BACKEND_SELF_TEST_OK")


            def main():
                parser = argparse.ArgumentParser(description="FastAPI backend NOVA.")
                parser.add_argument("--self-test", action="store_true")
                args = parser.parse_args()

                if args.self_test:
                    run_self_test()
                    return

                host = os.getenv("NOVA_API_HOST", "127.0.0.1")
                port = int(os.getenv("NOVA_API_PORT", "8000"))

                uvicorn.run("app.main:app", host=host, port=port, reload=False)


            if __name__ == "__main__":
                main()
            """),
        ),
        (
            f"{project}/app/__init__.py",
            _clean("""
            __all__ = [
                "config",
                "main",
                "models",
                "routes",
                "storage",
            ]
            """),
        ),
        (
            f"{project}/app/config.py",
            _clean("""
            import os
            from dataclasses import dataclass


            @dataclass
            class AppConfig:
                data_file: str


            def load_config() -> AppConfig:
                return AppConfig(
                    data_file=os.getenv("NOVA_API_DATA_FILE", "api_tasks.json")
                )
            """),
        ),
        (
            f"{project}/app/models.py",
            _clean("""
            from pydantic import BaseModel, Field


            class TaskCreate(BaseModel):
                title: str = Field(min_length=1)


            class Task(BaseModel):
                id: int
                title: str
                done: bool = False
            """),
        ),
        (
            f"{project}/app/storage.py",
            _clean("""
            import json
            from pathlib import Path


            def load_items(path):
                target = Path(path)

                if not target.exists():
                    return []

                raw = target.read_text(encoding="utf-8").strip()

                if not raw:
                    return []

                data = json.loads(raw)

                if not isinstance(data, list):
                    raise ValueError("Le fichier de stockage doit contenir une liste JSON.")

                return data


            def save_items(path, items):
                target = Path(path)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(
                    json.dumps(items, indent=2, ensure_ascii=False),
                    encoding="utf-8",
                )


            def next_id(items):
                ids = []

                for item in items:
                    try:
                        ids.append(int(item.get("id", 0)))
                    except Exception:
                        continue

                return (max(ids) if ids else 0) + 1
            """),
        ),
        (
            f"{project}/app/routes.py",
            _clean("""
            from fastapi import APIRouter, HTTPException, status

            from .config import load_config
            from .models import Task, TaskCreate
            from .storage import load_items, next_id, save_items


            router = APIRouter()


            def _load_tasks():
                return load_items(load_config().data_file)


            def _save_tasks(tasks):
                save_items(load_config().data_file, tasks)


            def _find_task(tasks, task_id: int):
                for task in tasks:
                    if int(task.get("id", 0)) == int(task_id):
                        return task

                return None


            @router.get("/health")
            def health():
                return {"status": "ok"}


            @router.get("/tasks", response_model=list[Task])
            def list_tasks():
                return _load_tasks()


            @router.post("/tasks", response_model=Task, status_code=status.HTTP_201_CREATED)
            def create_task(payload: TaskCreate):
                tasks = _load_tasks()

                task = {
                    "id": next_id(tasks),
                    "title": payload.title.strip(),
                    "done": False,
                }

                tasks.append(task)
                _save_tasks(tasks)

                return task


            @router.patch("/tasks/{task_id}/done", response_model=Task)
            def complete_task(task_id: int):
                tasks = _load_tasks()
                task = _find_task(tasks, task_id)

                if not task:
                    raise HTTPException(status_code=404, detail="Tâche introuvable.")

                task["done"] = True
                _save_tasks(tasks)

                return task


            @router.delete("/tasks/{task_id}", response_model=Task)
            def delete_task(task_id: int):
                tasks = _load_tasks()
                task = _find_task(tasks, task_id)

                if not task:
                    raise HTTPException(status_code=404, detail="Tâche introuvable.")

                tasks.remove(task)
                _save_tasks(tasks)

                return task
            """),
        ),
        (
            f"{project}/app/main.py",
            _clean("""
            from fastapi import FastAPI

            from .routes import router


            app = FastAPI(
                title="NOVA FastAPI Backend",
                version="1.0.0",
                description="Backend généré par NOVA Project Factory V1.2.",
            )

            app.include_router(router)
            """),
        ),
        (
            f"{project}/tests/test_api.py",
            _clean("""
            from pathlib import Path
            import os
            import sys
            import tempfile
            import warnings

            ROOT = Path(__file__).resolve().parents[1]
            sys.path.insert(0, str(ROOT))

            with tempfile.TemporaryDirectory() as tmp:
                os.environ["NOVA_API_DATA_FILE"] = str(Path(tmp) / "api_tasks.json")

                warnings.filterwarnings(
                    "ignore",
                    message=r"Using `httpx` with `starlette\\.testclient` is deprecated.*",
                )
                from fastapi.testclient import TestClient
                from app.main import app

                client = TestClient(app)

                def test_api_crud():
                    health = client.get("/health")
                    assert health.status_code == 200
                    assert health.json()["status"] == "ok"

                    created = client.post("/tasks", json={"title": "Créer API"})
                    assert created.status_code == 201
                    assert created.json()["id"] == 1

                    listed = client.get("/tasks")
                    assert listed.status_code == 200
                    assert len(listed.json()) == 1

                    done = client.patch("/tasks/1/done")
                    assert done.status_code == 200
                    assert done.json()["done"] is True

                    deleted = client.delete("/tasks/1")
                    assert deleted.status_code == 200
                    assert deleted.json()["title"] == "Créer API"

                    empty = client.get("/tasks")
                    assert empty.status_code == 200
                    assert empty.json() == []


                if __name__ == "__main__":
                    test_api_crud()
                    print("FASTAPI_BACKEND_TEST_API_OK")
            """),
        ),
    ]

def _wordpress_plugin_files(project: str, goal: str) -> list[tuple[str, str]]:
    return [
        (
            f"{project}/README.md",
            _clean(f"""
            # NOVA WordPress Plugin

            Plugin WordPress généré par NOVA Project Factory V1.4.

            Objectif utilisateur :
            {goal}

            ## Structure

            - `nova-wordpress-plugin.php` : fichier principal du plugin
            - `includes/class-nova-wp-shortcode.php` : shortcode frontend
            - `includes/class-nova-wp-admin.php` : page d'administration
            - `assets/css/frontend.css` : styles frontend
            - `assets/js/frontend.js` : script frontend
            - `uninstall.php` : désinstallation propre

            ## Shortcode

            ```text
            [nova_wp_plugin]
            ```

            ## Sécurité intégrée

            - protection `ABSPATH` ;
            - `sanitize_text_field()` ;
            - `esc_html()` / `esc_attr()` ;
            - nonce WordPress ;
            - séparation includes / assets ;
            - aucun accès direct aux fichiers PHP.

            ## Installation

            Copie le dossier dans :

            ```text
            wp-content/plugins/nova-wordpress-plugin
            ```

            Puis active le plugin depuis l'administration WordPress.
            """),
        ),
        (
            f"{project}/nova-wordpress-plugin.php",
            _clean("""
            <?php
            /**
             * Plugin Name: NOVA WordPress Plugin
             * Plugin URI: https://shopformfrance.com
             * Description: Plugin WordPress structuré généré par NOVA Project Factory.
             * Version: 1.0.0
             * Author: ShopFormFrance
             * Text Domain: nova-wordpress-plugin
             */

            if (!defined('ABSPATH')) {
                exit;
            }

            define('NOVA_WP_PLUGIN_VERSION', '1.0.0');
            define('NOVA_WP_PLUGIN_FILE', __FILE__);
            define('NOVA_WP_PLUGIN_DIR', plugin_dir_path(__FILE__));
            define('NOVA_WP_PLUGIN_URL', plugin_dir_url(__FILE__));

            require_once NOVA_WP_PLUGIN_DIR . 'includes/class-nova-wp-shortcode.php';
            require_once NOVA_WP_PLUGIN_DIR . 'includes/class-nova-wp-admin.php';

            function nova_wp_plugin_init() {
                $shortcode = new Nova_WP_Plugin_Shortcode();
                $shortcode->register();

                if (is_admin()) {
                    $admin = new Nova_WP_Plugin_Admin();
                    $admin->register();
                }
            }
            add_action('plugins_loaded', 'nova_wp_plugin_init');

            function nova_wp_plugin_enqueue_assets() {
                wp_enqueue_style(
                    'nova-wp-plugin-frontend',
                    NOVA_WP_PLUGIN_URL . 'assets/css/frontend.css',
                    array(),
                    NOVA_WP_PLUGIN_VERSION
                );

                wp_enqueue_script(
                    'nova-wp-plugin-frontend',
                    NOVA_WP_PLUGIN_URL . 'assets/js/frontend.js',
                    array(),
                    NOVA_WP_PLUGIN_VERSION,
                    true
                );
            }
            add_action('wp_enqueue_scripts', 'nova_wp_plugin_enqueue_assets');
            """),
        ),
        (
            f"{project}/includes/class-nova-wp-shortcode.php",
            _clean("""
            <?php

            if (!defined('ABSPATH')) {
                exit;
            }

            class Nova_WP_Plugin_Shortcode {
                public function register() {
                    add_shortcode('nova_wp_plugin', array($this, 'render'));
                }

                public function render($atts = array(), $content = null) {
                    $atts = shortcode_atts(
                        array(
                            'title' => 'NOVA WordPress Plugin',
                            'message' => 'Plugin généré par NOVA Project Factory.',
                        ),
                        $atts,
                        'nova_wp_plugin'
                    );

                    $title = sanitize_text_field($atts['title']);
                    $message = sanitize_text_field($atts['message']);
                    $nonce = wp_create_nonce('nova_wp_plugin_nonce');

                    ob_start();
                    ?>
                    <div class="nova-wp-plugin-box" data-nonce="<?php echo esc_attr($nonce); ?>">
                        <h3><?php echo esc_html($title); ?></h3>
                        <p><?php echo esc_html($message); ?></p>
                    </div>
                    <?php
                    return ob_get_clean();
                }
            }
            """),
        ),
        (
            f"{project}/includes/class-nova-wp-admin.php",
            _clean("""
            <?php

            if (!defined('ABSPATH')) {
                exit;
            }

            class Nova_WP_Plugin_Admin {
                public function register() {
                    add_action('admin_menu', array($this, 'add_menu_page'));
                }

                public function add_menu_page() {
                    add_options_page(
                        'NOVA Plugin',
                        'NOVA Plugin',
                        'manage_options',
                        'nova-wp-plugin',
                        array($this, 'render_settings_page')
                    );
                }

                public function render_settings_page() {
                    if (!current_user_can('manage_options')) {
                        wp_die(esc_html__('Accès refusé.', 'nova-wordpress-plugin'));
                    }

                    ?>
                    <div class="wrap">
                        <h1><?php echo esc_html__('NOVA WordPress Plugin', 'nova-wordpress-plugin'); ?></h1>
                        <p><?php echo esc_html__('Plugin structuré généré par NOVA Project Factory.', 'nova-wordpress-plugin'); ?></p>
                        <p>
                            <code>[nova_wp_plugin title="Titre" message="Message"]</code>
                        </p>
                    </div>
                    <?php
                }
            }
            """),
        ),
        (
            f"{project}/assets/css/frontend.css",
            _clean("""
            .nova-wp-plugin-box {
                border: 1px solid #d0d7de;
                border-radius: 8px;
                padding: 16px;
                margin: 16px 0;
                background: #ffffff;
            }

            .nova-wp-plugin-box h3 {
                margin-top: 0;
            }
            """),
        ),
        (
            f"{project}/assets/js/frontend.js",
            _clean("""
            document.addEventListener('DOMContentLoaded', function () {
                document.querySelectorAll('.nova-wp-plugin-box').forEach(function (box) {
                    box.setAttribute('data-nova-ready', 'true');
                });
            });
            """),
        ),
        (
            f"{project}/uninstall.php",
            _clean("""
            <?php

            if (!defined('WP_UNINSTALL_PLUGIN')) {
                exit;
            }

            // Aucune option persistante à supprimer pour cette V1.
            """),
        ),
    ]

def _dashboard_html_js_files(project: str, goal: str) -> list[tuple[str, str]]:
    return [
        (
            f"{project}/README.md",
            _clean(f"""
            # Dashboard HTML / JS

            Dashboard généré par NOVA Project Factory V1.6.

            Objectif utilisateur :
            {goal}

            ## Fonctionnalités

            - interface HTML autonome ;
            - cartes KPI ;
            - graphiques simples en JavaScript natif ;
            - données JSON séparées ;
            - styles CSS dédiés ;
            - validation de structure par script Python ;
            - aucun framework externe requis.

            ## Lancement

            Ouvre simplement `index.html` dans un navigateur.

            Ou depuis le dossier du projet :

            ```bash
            python3 -m http.server 8080
            ```

            Puis ouvre :

            ```text
            http://127.0.0.1:8080
            ```

            ## Validation

            ```bash
            python3 tests/validate_structure.py
            ```
            """),
        ),
        (
            f"{project}/index.html",
            _clean("""
            <!doctype html>
            <html lang="fr">
            <head>
                <meta charset="utf-8">
                <meta name="viewport" content="width=device-width, initial-scale=1">
                <title>NOVA Dashboard</title>
                <link rel="stylesheet" href="assets/css/style.css">
            </head>
            <body>
                <main class="dashboard">
                    <header class="dashboard-header">
                        <div>
                            <p class="eyebrow">NOVA Project Factory</p>
                            <h1>Dashboard KPI</h1>
                            <p class="subtitle">Vue synthétique générée en HTML, CSS et JavaScript natif.</p>
                        </div>
                        <button id="refresh-button" type="button">Recharger les données</button>
                    </header>

                    <section id="kpi-grid" class="kpi-grid" aria-label="Indicateurs clés"></section>

                    <section class="panel">
                        <div class="panel-header">
                            <h2>Évolution mensuelle</h2>
                            <p>Données chargées depuis <code>assets/data/sample-data.json</code></p>
                        </div>
                        <div id="chart" class="chart" aria-label="Graphique mensuel"></div>
                    </section>

                    <section class="panel">
                        <div class="panel-header">
                            <h2>Activité récente</h2>
                        </div>
                        <ul id="activity-list" class="activity-list"></ul>
                    </section>
                </main>

                <script src="assets/js/app.js"></script>
            </body>
            </html>
            """),
        ),
        (
            f"{project}/assets/css/style.css",
            _clean("""
            :root {
                --bg: #0f172a;
                --panel: #111827;
                --panel-soft: #1f2937;
                --text: #f9fafb;
                --muted: #9ca3af;
                --border: #374151;
                --accent: #38bdf8;
                --success: #22c55e;
                --warning: #f59e0b;
            }

            * {
                box-sizing: border-box;
            }

            body {
                margin: 0;
                font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
                background: radial-gradient(circle at top left, #1e3a8a 0, var(--bg) 42%);
                color: var(--text);
                min-height: 100vh;
            }

            .dashboard {
                width: min(1180px, calc(100% - 32px));
                margin: 0 auto;
                padding: 32px 0;
            }

            .dashboard-header {
                display: flex;
                align-items: center;
                justify-content: space-between;
                gap: 24px;
                margin-bottom: 28px;
            }

            .eyebrow {
                color: var(--accent);
                text-transform: uppercase;
                letter-spacing: 0.12em;
                font-size: 0.78rem;
                margin: 0 0 8px;
            }

            h1, h2, p {
                margin-top: 0;
            }

            h1 {
                font-size: clamp(2rem, 5vw, 4rem);
                margin-bottom: 8px;
            }

            .subtitle {
                color: var(--muted);
                margin-bottom: 0;
            }

            button {
                border: 1px solid var(--accent);
                background: transparent;
                color: var(--text);
                border-radius: 999px;
                padding: 10px 16px;
                cursor: pointer;
            }

            .kpi-grid {
                display: grid;
                grid-template-columns: repeat(4, minmax(0, 1fr));
                gap: 16px;
                margin-bottom: 16px;
            }

            .kpi-card,
            .panel {
                background: rgba(17, 24, 39, 0.86);
                border: 1px solid var(--border);
                border-radius: 18px;
                box-shadow: 0 24px 80px rgba(0, 0, 0, 0.28);
            }

            .kpi-card {
                padding: 18px;
            }

            .kpi-label {
                color: var(--muted);
                font-size: 0.86rem;
                margin-bottom: 8px;
            }

            .kpi-value {
                font-size: 2rem;
                font-weight: 800;
                margin-bottom: 8px;
            }

            .kpi-trend {
                color: var(--success);
                font-size: 0.9rem;
            }

            .panel {
                padding: 20px;
                margin-top: 16px;
            }

            .panel-header {
                display: flex;
                align-items: baseline;
                justify-content: space-between;
                gap: 16px;
                border-bottom: 1px solid var(--border);
                padding-bottom: 12px;
                margin-bottom: 18px;
            }

            .panel-header p,
            code {
                color: var(--muted);
            }

            .chart {
                display: grid;
                grid-template-columns: repeat(6, 1fr);
                gap: 14px;
                align-items: end;
                min-height: 260px;
            }

            .bar-wrap {
                display: grid;
                gap: 8px;
                align-items: end;
                height: 240px;
            }

            .bar {
                min-height: 8px;
                border-radius: 12px 12px 4px 4px;
                background: linear-gradient(180deg, var(--accent), #2563eb);
            }

            .bar-label {
                text-align: center;
                color: var(--muted);
                font-size: 0.82rem;
            }

            .activity-list {
                list-style: none;
                padding: 0;
                margin: 0;
                display: grid;
                gap: 10px;
            }

            .activity-list li {
                display: flex;
                justify-content: space-between;
                gap: 12px;
                padding: 12px;
                border-radius: 12px;
                background: var(--panel-soft);
            }

            @media (max-width: 860px) {
                .dashboard-header {
                    align-items: flex-start;
                    flex-direction: column;
                }

                .kpi-grid {
                    grid-template-columns: repeat(2, minmax(0, 1fr));
                }

                .chart {
                    grid-template-columns: repeat(3, 1fr);
                }
            }

            @media (max-width: 520px) {
                .kpi-grid,
                .chart {
                    grid-template-columns: 1fr;
                }
            }
            """),
        ),
        (
            f"{project}/assets/js/app.js",
            _clean("""
            const DATA_URL = "assets/data/sample-data.json";

            const formatNumber = new Intl.NumberFormat("fr-FR");

            async function loadDashboardData() {
                const response = await fetch(DATA_URL, { cache: "no-store" });

                if (!response.ok) {
                    throw new Error(`Impossible de charger ${DATA_URL}`);
                }

                return response.json();
            }

            function renderKpis(kpis) {
                const grid = document.getElementById("kpi-grid");
                grid.innerHTML = "";

                kpis.forEach((kpi) => {
                    const card = document.createElement("article");
                    card.className = "kpi-card";

                    card.innerHTML = `
                        <div class="kpi-label">${kpi.label}</div>
                        <div class="kpi-value">${formatNumber.format(kpi.value)}${kpi.suffix || ""}</div>
                        <div class="kpi-trend">${kpi.trend}</div>
                    `;

                    grid.appendChild(card);
                });
            }

            function renderChart(monthly) {
                const chart = document.getElementById("chart");
                chart.innerHTML = "";

                const max = Math.max(...monthly.map((item) => item.value), 1);

                monthly.forEach((item) => {
                    const wrap = document.createElement("div");
                    wrap.className = "bar-wrap";

                    const bar = document.createElement("div");
                    bar.className = "bar";
                    bar.style.height = `${Math.max((item.value / max) * 220, 8)}px`;
                    bar.title = `${item.month} : ${item.value}`;

                    const label = document.createElement("div");
                    label.className = "bar-label";
                    label.textContent = item.month;

                    wrap.appendChild(bar);
                    wrap.appendChild(label);
                    chart.appendChild(wrap);
                });
            }

            function renderActivities(activities) {
                const list = document.getElementById("activity-list");
                list.innerHTML = "";

                activities.forEach((activity) => {
                    const item = document.createElement("li");
                    item.innerHTML = `
                        <span>${activity.label}</span>
                        <strong>${activity.value}</strong>
                    `;
                    list.appendChild(item);
                });
            }

            async function renderDashboard() {
                const button = document.getElementById("refresh-button");
                button.disabled = true;
                button.textContent = "Chargement...";

                try {
                    const data = await loadDashboardData();
                    renderKpis(data.kpis);
                    renderChart(data.monthly);
                    renderActivities(data.activities);
                } catch (error) {
                    console.error(error);
                    alert(error.message);
                } finally {
                    button.disabled = false;
                    button.textContent = "Recharger les données";
                }
            }

            document.addEventListener("DOMContentLoaded", () => {
                document.getElementById("refresh-button").addEventListener("click", renderDashboard);
                renderDashboard();
            });
            """),
        ),
        (
            f"{project}/assets/data/sample-data.json",
            _clean("""
            {
              "kpis": [
                {
                  "label": "Chiffre d'affaires",
                  "value": 42800,
                  "suffix": " €",
                  "trend": "+12 % ce mois"
                },
                {
                  "label": "Marge brute",
                  "value": 68,
                  "suffix": " %",
                  "trend": "+4 points"
                },
                {
                  "label": "Commandes",
                  "value": 312,
                  "suffix": "",
                  "trend": "+31 commandes"
                },
                {
                  "label": "Temps moyen",
                  "value": 14,
                  "suffix": " min",
                  "trend": "-3 min"
                }
              ],
              "monthly": [
                {
                  "month": "Jan",
                  "value": 120
                },
                {
                  "month": "Fév",
                  "value": 180
                },
                {
                  "month": "Mar",
                  "value": 150
                },
                {
                  "month": "Avr",
                  "value": 220
                },
                {
                  "month": "Mai",
                  "value": 260
                },
                {
                  "month": "Juin",
                  "value": 310
                }
              ],
              "activities": [
                {
                  "label": "Nouvelle analyse générée",
                  "value": "il y a 3 min"
                },
                {
                  "label": "Objectif marge dépassé",
                  "value": "+8 %"
                },
                {
                  "label": "Données synchronisées",
                  "value": "OK"
                }
              ]
            }
            """),
        ),
        (
            f"{project}/tests/validate_structure.py",
            _clean("""
            from pathlib import Path
            import json


            ROOT = Path(__file__).resolve().parents[1]


            REQUIRED_FILES = [
                "README.md",
                "index.html",
                "assets/css/style.css",
                "assets/js/app.js",
                "assets/data/sample-data.json",
                "tests/validate_structure.py",
            ]


            def assert_file(path):
                target = ROOT / path
                assert target.is_file(), f"Fichier manquant : {path}"


            def validate_json_data():
                data_path = ROOT / "assets/data/sample-data.json"
                data = json.loads(data_path.read_text(encoding="utf-8"))

                assert isinstance(data.get("kpis"), list)
                assert isinstance(data.get("monthly"), list)
                assert isinstance(data.get("activities"), list)
                assert len(data["kpis"]) >= 4
                assert len(data["monthly"]) >= 3


            def validate_html_links():
                html = (ROOT / "index.html").read_text(encoding="utf-8")

                assert "assets/css/style.css" in html
                assert "assets/js/app.js" in html
                assert "kpi-grid" in html
                assert "chart" in html


            def main():
                for path in REQUIRED_FILES:
                    assert_file(path)

                validate_json_data()
                validate_html_links()

                print("DASHBOARD_HTML_JS_STRUCTURE_OK")


            if __name__ == "__main__":
                main()
            """),
        ),
    ]

def _generic_files(project: str, goal: str) -> list[tuple[str, str]]:
    return [
        (
            f"{project}/README.md",
            _clean(f"""
            # Projet Python NOVA

            Projet multi-fichiers généré par NOVA Project Factory V1.

            Objectif utilisateur :
            {goal}

            ## Structure

            - `main.py` : point d'entrée
            - `app/config.py` : configuration
            - `app/core.py` : logique métier
            - `app/exporter.py` : export JSON
            - `app/ui.py` : interface CLI
            - `tests/test_core.py` : test runtime minimal
            """),
        ),
        (
            f"{project}/requirements.txt",
            _clean("""
            # Aucune dépendance externe requise pour la V1.
            """),
        ),
        (
            f"{project}/.env.example",
            _clean("""
            NOVA_PROJECT_MODE=development
            NOVA_OUTPUT_FILE=output.json
            """),
        ),
        (
            f"{project}/main.py",
            _clean("""
            #!/usr/bin/env python3
            from app.ui import run

            if __name__ == "__main__":
                run()
            """),
        ),
        (f"{project}/app/__init__.py", ""),
        (
            f"{project}/app/config.py",
            _clean("""
            import os
            from dataclasses import dataclass


            @dataclass
            class AppConfig:
                mode: str = os.getenv("NOVA_PROJECT_MODE", "development")
                output_file: str = os.getenv("NOVA_OUTPUT_FILE", "output.json")
            """),
        ),
        (
            f"{project}/app/core.py",
            _clean(f"""
            def build_result():
                return {{
                    "status": "ok",
                    "project": "NOVA complex Python project",
                    "goal": {goal!r},
                }}
            """),
        ),
        (
            f"{project}/app/exporter.py",
            _clean("""
            import json


            def export_json(data, path):
                with open(path, "w", encoding="utf-8") as handle:
                    json.dump(data, handle, indent=2, ensure_ascii=False)
            """),
        ),
        (
            f"{project}/app/ui.py",
            _clean("""
            import argparse

            from .config import AppConfig
            from .core import build_result
            from .exporter import export_json


            def run(argv=None):
                parser = argparse.ArgumentParser(description="Projet Python NOVA multi-fichiers.")
                parser.add_argument("--self-test", action="store_true")
                parser.add_argument("--output", default=None)
                args = parser.parse_args(argv)

                result = build_result()

                if args.self_test:
                    assert result["status"] == "ok"
                    print("NOVA_COMPLEX_PROJECT_SELF_TEST_OK")
                    return

                config = AppConfig()
                output = args.output or config.output_file
                export_json(result, output)
                print(f"Export terminé : {output}")
            """),
        ),
        (
            f"{project}/tests/test_core.py",
            _clean("""
            from pathlib import Path
            import sys

            ROOT = Path(__file__).resolve().parents[1]
            sys.path.insert(0, str(ROOT))

            from app.core import build_result


            def test_build_result():
                result = build_result()
                assert result["status"] == "ok"


            if __name__ == "__main__":
                test_build_result()
                print("NOVA_COMPLEX_TEST_CORE_OK")
            """),
        ),
    ]


def _gmail_project_name(command: str) -> str:
    return "gmail_scraper_python"


def _task_manager_project_name(command: str) -> str:
    return "task_manager_python"


def _fastapi_backend_project_name(command: str) -> str:
    return "fastapi_backend_python"


def _dashboard_html_js_project_name(command: str) -> str:
    return "dashboard_html_js"


def _wordpress_plugin_project_name(command: str) -> str:
    return "nova_wordpress_plugin"


def _generic_project_name(command: str) -> str:
    return _slugify_project_name(command)


def _gmail_runtime_commands(project: str) -> list[str]:
    return [
        f"python3 {project}/main.py --self-test",
        f"python3 {project}/tests/test_parser.py",
    ]


def _task_manager_runtime_commands(project: str) -> list[str]:
    return [
        f"python3 {project}/main.py --self-test",
        f"python3 {project}/tests/test_tasks.py",
    ]


def _fastapi_backend_runtime_commands(project: str) -> list[str]:
    return [
        f"python3 -m venv {project}/.venv",
        f"{project}/.venv/bin/python -m pip install --upgrade pip",
        f"{project}/.venv/bin/python -m pip install -r {project}/requirements.txt",
        f"{project}/.venv/bin/python {project}/main.py --self-test",
        f"{project}/.venv/bin/python {project}/tests/test_api.py",
    ]


def _dashboard_html_js_runtime_commands(project: str) -> list[str]:
    return [
        f"python3 {project}/tests/validate_structure.py",
    ]


def _wordpress_plugin_runtime_commands(project: str) -> list[str]:
    return [
        (
            f"if command -v php >/dev/null 2>&1; then "
            f"find {project} -name '*.php' -not -path '*/vendor/*' -print0 | xargs -0 -n1 php -l; "
            f"else echo PHP_NOT_AVAILABLE_SKIP_LINT; fi"
        ),
        (
            f"test -f {project}/nova-wordpress-plugin.php "
            f"&& test -f {project}/includes/class-nova-wp-shortcode.php "
            f"&& test -f {project}/includes/class-nova-wp-admin.php "
            f"&& echo WORDPRESS_PLUGIN_STRUCTURE_OK"
        ),
    ]


def _generic_runtime_commands(project: str) -> list[str]:
    return [
        f"python3 {project}/main.py --self-test",
        f"python3 {project}/tests/test_core.py",
    ]


PROJECT_TEMPLATE_REGISTRY = {
    "gmail_scraper_advanced": {
        "project_name": _gmail_project_name,
        "files": _gmail_files,
        "runtime_commands": _gmail_runtime_commands,
    },
    "task_manager": {
        "project_name": _task_manager_project_name,
        "files": _task_manager_files,
        "runtime_commands": _task_manager_runtime_commands,
    },
    "python_api_skeleton": {
        "project_name": _fastapi_backend_project_name,
        "files": _fastapi_backend_files,
        "runtime_commands": _fastapi_backend_runtime_commands,
    },
    "dashboard_html_js": {
        "project_name": _dashboard_html_js_project_name,
        "files": _dashboard_html_js_files,
        "runtime_commands": _dashboard_html_js_runtime_commands,
    },
    "wordpress_plugin": {
        "project_name": _wordpress_plugin_project_name,
        "files": _wordpress_plugin_files,
        "runtime_commands": _wordpress_plugin_runtime_commands,
    },
    "python_complex_app": {
        "project_name": _generic_project_name,
        "files": _generic_files,
        "runtime_commands": _generic_runtime_commands,
    },
}


DEFAULT_TEMPLATE_FAMILY = "python_complex_app"

NON_PYTHON_TEMPLATE_FAMILIES = {
    "dashboard_html_js",
    "wordpress_plugin",
}


def detect_non_python_project_family(command: str) -> str:
    n = _normalize(command)

    if _is_dashboard_html_js_family_request(n):
        return "dashboard_html_js"

    if _has_any(
        n,
        ["wordpress", "word press", "plugin wordpress", "plugin wp", "shortcode"],
    ):
        return "wordpress_plugin"

    return ""


def project_create_action_for_family(family: str) -> str:
    if family in NON_PYTHON_TEMPLATE_FAMILIES:
        return "create_project_folder"

    return "create_project"


def resolve_project_template(family: str, command: str) -> tuple[str, str, list[tuple[str, str]], list[str]]:
    selected_family = family if family in PROJECT_TEMPLATE_REGISTRY else DEFAULT_TEMPLATE_FAMILY
    template = PROJECT_TEMPLATE_REGISTRY[selected_family]

    project = template["project_name"](command)
    files = template["files"](project, command)
    runtime_commands = template["runtime_commands"](project)

    return selected_family, project, files, runtime_commands

def build_complex_python_project_plan(
    command: str,
    resolved: dict[str, Any] | None = None,
    kind: str = "",
) -> dict[str, Any] | None:
    if not is_complex_project_request(command, kind):
        return None

    family = detect_complex_project_family(command, kind)
    family, project, files, runtime_commands = resolve_project_template(family, command)

    py_files = [path for path, _ in files if path.endswith(".py")]
    compile_command = "python3 -m py_compile " + " ".join(py_files)
    create_action = project_create_action_for_family(family)

    steps: list[dict[str, Any]] = [
        {
            "action": create_action,
            "name": project,
            "text": project,
            "command": "",
            "url": "",
        }
    ]

    for path, content in files:
        steps.append(_write_step(path, content))

    if py_files:
        steps.append(_run_step(compile_command))

    for command_line in runtime_commands:
        steps.append(_run_step(command_line))

    steps.append({
        "action": "open_vscode",
        "path": project,
        "text": project,
        "command": "",
        "url": "",
    })

    return {
        "goal": command,
        "steps": steps,
        "profile_router": {
            "version": "complex_project_builder_v1",
            "intent": "create_complex_python_project",
            "project_kind": "complex:" + family,
            "page_type": "vscode",
            "resolved_app_name": (resolved or {}).get("resolved_app_name", "Visual Studio Code"),
            "project": project,
            "files_count": len(files),
        },
        "auto_normalized": "complex_project_builder_v1",
    }
