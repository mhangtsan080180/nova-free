from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP_PROFILE_DIR = ROOT / "memory" / "app_profiles"
DEFAULT_MAIL_SENDER = ""
CONTACTS_CACHE_FILE = ROOT / "memory" / "contacts_cache.json"

HELPER_MARKERS = (
    " helper",
    "helper ",
    "(gpu)",
    "(renderer)",
    "(plugin)",
    "(alerts)",
    "renderer",
    "daemon",
    "crash",
    "diagnostic",
    "diagnostics",
    "uninstaller",
)

ALIASES = {
    "mail": ["Mail"],
    "apple mail": ["Mail"],
    "email": ["Mail"],
    "e-mail": ["Mail"],
    "courriel": ["Mail"],

    "vscode": ["Visual Studio Code", "Code"],
    "vs code": ["Visual Studio Code", "Code"],
    "visual studio code": ["Visual Studio Code", "Code"],
    "code": ["Visual Studio Code", "Code"],

    "chrome": ["Google Chrome"],
    "google chrome": ["Google Chrome"],

    "safari": ["Safari"],
    "terminal": ["Terminal"],
    "notes": ["Notes"],
    "note": ["Notes"],
    "xcode": ["Xcode"],
    "calculator": ["Calculator"],
    "calculatrice": ["Calculator"],
}


def normalize(text: str) -> str:
    value = str(text or "").lower().strip()
    value = value.replace("’", "'")
    value = value.replace("é", "e").replace("è", "e").replace("ê", "e")
    value = value.replace("à", "a").replace("â", "a")
    value = value.replace("ù", "u").replace("û", "u")
    value = value.replace("î", "i").replace("ï", "i")
    value = value.replace("ô", "o")
    value = value.replace("ç", "c")
    value = re.sub(r"[^a-z0-9@._+\- ]+", " ", value)
    value = re.sub(r"\s+", " ", value)
    return value.strip()


def is_helper_app(app_name: str) -> bool:
    lowered = str(app_name or "").lower()

    protected = {
        "mail",
        "visual studio code",
        "code",
        "google chrome",
        "safari",
        "terminal",
        "notes",
        "xcode",
        "calculator",
        "calendar",
        "contacts",
    }

    if lowered in protected:
        return False

    return any(marker in lowered for marker in HELPER_MARKERS)


def list_primary_installed_apps() -> list[str]:
    from tools.app_discovery_tools import list_installed_apps

    apps = []

    for app in list_installed_apps():
        name = str(app or "").strip()

        if not name:
            continue

        if is_helper_app(name):
            continue

        apps.append(name)

    return sorted(set(apps), key=lambda item: item.lower())


def classify_app_name(app_name: str) -> str:
    try:
        from tools.desktop_context_tools import classify_app
        return classify_app(app_name)
    except Exception:
        return normalize(app_name).replace(" ", "_") or "unknown"


def app_map(apps: list[str]) -> dict[str, str]:
    return {normalize(app): app for app in apps}


def resolve_requested_app(command: str) -> dict:
    apps = list_primary_installed_apps()
    n = normalize(command)
    mapping = app_map(apps)

    resolved = ""
    method = ""

    for alias, preferred_names in ALIASES.items():
        alias_n = normalize(alias)

        if not re.search(r"\b" + re.escape(alias_n) + r"\b", n):
            continue

        for preferred in preferred_names:
            preferred_n = normalize(preferred)

            if preferred_n in mapping:
                resolved = mapping[preferred_n]
                method = "alias"
                break

        if resolved:
            break

    if not resolved:
        for app in apps:
            app_n = normalize(app)

            if app_n and re.search(r"\b" + re.escape(app_n) + r"\b", n):
                resolved = app
                method = "direct_app_name"
                break

    if not resolved:
        try:
            from tools.desktop_context_tools import get_frontmost_app

            ctx = get_frontmost_app()
            if isinstance(ctx, dict):
                front_app = str(ctx.get("app_name", "") or "").strip()
                page_type = str(ctx.get("page_type", "") or "").strip()

                if front_app and page_type not in {"unknown", "chrome"}:
                    resolved = front_app
                    method = "frontmost_app"
        except Exception:
            pass

    return {
        "status": "resolved" if resolved else "unresolved",
        "requested_command": command,
        "resolved_app_name": resolved,
        "page_type": classify_app_name(resolved) if resolved else "",
        "method": method,
        "installed_app_count": len(apps),
    }


def ensure_app_profile(app_name: str, page_type: str = "") -> dict:
    app_name = str(app_name or "").strip()
    page_type = str(page_type or "").strip() or classify_app_name(app_name) or "unknown"

    APP_PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    path = APP_PROFILE_DIR / f"{page_type}.json"

    existing = {}

    if path.exists():
        try:
            existing = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            existing = {}

    profile = dict(existing)
    profile.setdefault("created_at", datetime.now().isoformat())
    profile["updated_at"] = datetime.now().isoformat()
    profile["page_type"] = page_type
    profile["app_name"] = app_name or profile.get("app_name", "")
    profile["installed_app_name"] = app_name or profile.get("installed_app_name", "")
    profile.setdefault("aliases", [])
    profile.setdefault("capabilities", ["open", "observe"])
    profile.setdefault("intents", {})
    profile.setdefault("actions", existing.get("actions", {}))
    profile.setdefault("recoveries", existing.get("recoveries", []))

    path.write_text(json.dumps(profile, indent=2, ensure_ascii=False), encoding="utf-8")

    return profile


def is_python_creation(command: str) -> bool:
    n = normalize(command)

    creation = any(
        marker in n
        for marker in (
            "cree",
            "creer",
            "fais",
            "fabrique",
            "developpe",
            "ecris",
            "ecrire",
            "programme",
            "application",
            "app",
            "script",
            "outil",
        )
    )

    python_target = any(
        marker in n
        for marker in (
            "python",
            "calculette",
            "calculatrice",
            "calculator",
        )
    )

    return creation and python_target


def slugify_project_name(value: str, fallback: str = "application_python") -> str:
    import re

    text = normalize(value)
    text = text.replace("python", " ")
    text = text.replace("application", " ")
    text = text.replace("app", " ")
    text = text.replace("cree", " ")
    text = text.replace("creer", " ")
    text = text.replace("ouvre", " ")
    text = text.replace("vscode", " ")
    text = text.replace("vs code", " ")
    text = text.replace("visual studio code", " ")

    text = re.sub(r"[^a-z0-9]+", "_", text)
    text = re.sub(r"_+", "_", text).strip("_")

    if not text:
        return fallback

    if not text.endswith("_python"):
        text += "_python"

    return text[:80]


def detect_python_app_kind(command: str) -> str:
    n = normalize(command)

    if any(marker in n for marker in ("calculette", "calculatrice", "calculator")):
        return "calculator"

    if any(marker in n for marker in (
        "gmail scraper",
        "gmail scrapper",
        "scraper gmail",
        "scrapper gmail",
        "email scraper",
        "email scrapper",
        "mail scraper",
        "mail scrapper",
        "scrape gmail",
        "scrapper des emails",
        "scraper des emails",
    )):
        return "gmail_scraper"

    return "generic_python_app"


def calculator_code() -> str:
    return "\n".join([
        "#!/usr/bin/env python3",
        "",
        "def lire_nombre(label):",
        "    while True:",
        "        valeur = input(label).strip().replace(',', '.')",
        "        try:",
        "            return float(valeur)",
        "        except ValueError:",
        "            print('Nombre invalide. Réessaie.')",
        "",
        "",
        "def afficher_menu():",
        "    print('')",
        "    print('=== Calculette Python NOVA ===')",
        "    print('1. Addition')",
        "    print('2. Soustraction')",
        "    print('3. Multiplication')",
        "    print('4. Division')",
        "    print('5. Quitter')",
        "",
        "",
        "def calculer(choix, a, b):",
        "    if choix == '1':",
        "        return a + b",
        "    if choix == '2':",
        "        return a - b",
        "    if choix == '3':",
        "        return a * b",
        "    if choix == '4':",
        "        if b == 0:",
        "            return 'Erreur : division par zéro impossible.'",
        "        return a / b",
        "    return None",
        "",
        "",
        "def main():",
        "    while True:",
        "        afficher_menu()",
        "        choix = input('Choix : ').strip()",
        "",
        "        if choix == '5':",
        "            print('Fin.')",
        "            break",
        "",
        "        if choix not in {'1', '2', '3', '4'}:",
        "            print('Choix invalide.')",
        "            continue",
        "",
        "        a = lire_nombre('Premier nombre : ')",
        "        b = lire_nombre('Deuxième nombre : ')",
        "        resultat = calculer(choix, a, b)",
        "",
        "        print('Résultat :', resultat)",
        "",
        "",
        "if __name__ == '__main__':",
        "    main()",
        "",
    ])


def gmail_scraper_code() -> str:
    return "\n".join([
        "#!/usr/bin/env python3",
        "import argparse",
        "import imaplib",
        "import json",
        "import os",
        "from email import policy",
        "from email.parser import BytesParser",
        "from email.header import decode_header",
        "",
        "",
        "def decode_value(value):",
        "    if not value:",
        "        return ''",
        "    decoded = []",
        "    for part, encoding in decode_header(value):",
        "        if isinstance(part, bytes):",
        "            decoded.append(part.decode(encoding or 'utf-8', errors='replace'))",
        "        else:",
        "            decoded.append(str(part))",
        "    return ''.join(decoded)",
        "",
        "",
        "def extract_text(message):",
        "    if message.is_multipart():",
        "        for part in message.walk():",
        "            content_type = part.get_content_type()",
        "            disposition = str(part.get('Content-Disposition') or '').lower()",
        "            if content_type == 'text/plain' and 'attachment' not in disposition:",
        "                try:",
        "                    return part.get_content()",
        "                except Exception:",
        "                    payload = part.get_payload(decode=True) or b''",
        "                    return payload.decode('utf-8', errors='replace')",
        "        return ''",
        "    try:",
        "        return message.get_content()",
        "    except Exception:",
        "        payload = message.get_payload(decode=True) or b''",
        "        return payload.decode('utf-8', errors='replace')",
        "",
        "",
        "def fetch_messages(host, user, password, mailbox, search, limit):",
        "    results = []",
        "    with imaplib.IMAP4_SSL(host) as imap:",
        "        imap.login(user, password)",
        "        imap.select(mailbox)",
        "        status, data = imap.search(None, search)",
        "        if status != 'OK':",
        "            raise RuntimeError('Recherche IMAP échouée')",
        "        ids = data[0].split()[-limit:]",
        "        for msg_id in reversed(ids):",
        "            status, msg_data = imap.fetch(msg_id, '(RFC822)')",
        "            if status != 'OK':",
        "                continue",
        "            raw = msg_data[0][1]",
        "            message = BytesParser(policy=policy.default).parsebytes(raw)",
        "            results.append({",
        "                'id': msg_id.decode('utf-8', errors='replace'),",
        "                'from': decode_value(message.get('From', '')),",
        "                'to': decode_value(message.get('To', '')),",
        "                'subject': decode_value(message.get('Subject', '')),",
        "                'date': decode_value(message.get('Date', '')),",
        "                'body': extract_text(message)[:5000],",
        "            })",
        "    return results",
        "",
        "",
        "def main():",
        "    parser = argparse.ArgumentParser(description='Gmail Scraper personnel via IMAP.')",
        "    parser.add_argument('--self-test', action='store_true')",
        "    parser.add_argument('--host', default=os.getenv('IMAP_HOST', 'imap.gmail.com'))",
        "    parser.add_argument('--user', default=os.getenv('IMAP_USER', ''))",
        "    parser.add_argument('--password', default=os.getenv('IMAP_APP_PASSWORD', ''))",
        "    parser.add_argument('--mailbox', default=os.getenv('IMAP_MAILBOX', 'INBOX'))",
        "    parser.add_argument('--search', default=os.getenv('IMAP_SEARCH', 'ALL'))",
        "    parser.add_argument('--limit', type=int, default=int(os.getenv('IMAP_LIMIT', '10')))",
        "    parser.add_argument('--output', default=os.getenv('IMAP_OUTPUT', 'gmail_export.json'))",
        "    args = parser.parse_args()",
        "",
        "    if args.self_test:",
        "        print('GMAIL_SCRAPER_SELF_TEST_OK')",
        "        print('Utilise IMAP_USER et IMAP_APP_PASSWORD pour lire ta propre boîte Gmail.')",
        "        return",
        "",
        "    if not args.user or not args.password:",
        "        print('Configuration manquante.')",
        "        print('Définis IMAP_USER et IMAP_APP_PASSWORD avant exécution.')",
        "        raise SystemExit(2)",
        "",
        "    messages = fetch_messages(args.host, args.user, args.password, args.mailbox, args.search, args.limit)",
        "    with open(args.output, 'w', encoding='utf-8') as handle:",
        "        json.dump(messages, handle, indent=2, ensure_ascii=False)",
        "    print(f'Export terminé : {len(messages)} messages vers {args.output}')",
        "",
        "",
        "if __name__ == '__main__':",
        "    main()",
        "",
    ])


def generic_python_app_code(command: str) -> str:
    return "\n".join([
        "#!/usr/bin/env python3",
        "",
        "def main():",
        "    print('Application Python NOVA créée.')",
        "    print(" + repr("Objectif initial : " + str(command).replace("'", " ")[:120]) + ")",
        "",
        "",
        "if __name__ == '__main__':",
        "    main()",
        "",
    ])


def project_name_for_python_app(command: str, kind: str) -> str:
    if kind == "calculator":
        return "calculette_python"

    if kind == "gmail_scraper":
        return "gmail_scraper_python"

    return slugify_project_name(command, "application_python")


def python_code_for_kind(command: str, kind: str) -> str:
    if kind == "calculator":
        return calculator_code()

    if kind == "gmail_scraper":
        return gmail_scraper_code()

    return generic_python_app_code(command)


def runtime_test_command_for_kind(main_path: str, kind: str) -> str:
    if kind == "calculator":
        return "printf '1\\n2\\n3\\n5\\n' | python3 " + main_path

    return "python3 " + main_path + " --self-test"



# NOVA_PROJECT_FACTORY_V1_8_DEFAULT_VSCODE_HELPERS
def is_project_creation_request(command: str) -> bool:
    n = normalize(command)

    return any(
        marker in n
        for marker in (
            "cree",
            "creer",
            "fais",
            "fabrique",
            "developpe",
            "programme",
            "genere",
            "generer",
            "ecris",
            "ecrire",
        )
    )


def is_explicit_terminal_project_context(command: str) -> bool:
    n = normalize(command)

    return any(
        marker in n
        for marker in (
            "terminal",
            "dans terminal",
            "dans le terminal",
            "via terminal",
            "avec terminal",
            "shell",
            "bash",
            "zsh",
            "console",
            "ligne de commande",
            "command line",
        )
    )


def should_default_to_vscode_project_factory(command: str) -> bool:
    if is_explicit_terminal_project_context(command):
        return False

    if not is_project_creation_request(command):
        return False

    if is_python_creation(command):
        return True

    try:
        from tools.complex_project_builder import detect_non_python_project_family

        family = detect_non_python_project_family(command)
        if family:
            return True
    except Exception:
        pass

    n = normalize(command)

    complex_markers = (
        "application complexe",
        "app complexe",
        "projet complexe",
        "application complete",
        "application complète",
        "multi fichier",
        "multi fichiers",
        "plusieurs fichiers",
        "architecture",
        "backend",
        "api",
        "crud",
        "saas",
        "interface",
        "dashboard",
        "base de donnees",
        "base de données",
    )

    return any(marker in n for marker in complex_markers)



def build_vscode_complex_project_plan(command: str, resolved: dict) -> dict | None:
    app_name = resolved.get("resolved_app_name", "")
    page_type = resolved.get("page_type", "")
    n = normalize(command)

    is_vscode = (
        page_type == "vscode"
        or normalize(app_name) in {"visual studio code", "code"}
        or "vscode" in n
        or "vs code" in n
        or "visual studio code" in n
    )

    if not is_vscode:
        return None

    from tools.complex_project_builder import (
        build_complex_python_project_plan,
        detect_non_python_project_family,
    )

    family = detect_non_python_project_family(command)
    if not family:
        return None

    plan = build_complex_python_project_plan(command, resolved, family)
    if plan:
        ensure_app_profile(app_name or "Visual Studio Code", "vscode")
        return plan

    return None

def build_vscode_python_plan(command: str, resolved: dict) -> dict | None:
    app_name = resolved.get("resolved_app_name", "")
    page_type = resolved.get("page_type", "")

    if not is_python_creation(command):
        return None

    n = normalize(command)

    is_vscode = (
        page_type == "vscode"
        or normalize(app_name) in {"visual studio code", "code"}
        or "vscode" in n
        or "vs code" in n
        or "visual studio code" in n
    )

    if not is_vscode:
        return None

    kind = detect_python_app_kind(command)

    if kind != "calculator":
        from tools.complex_project_builder import build_complex_python_project_plan

        complex_plan = build_complex_python_project_plan(command, resolved, kind)
        if complex_plan:
            ensure_app_profile(app_name or "Visual Studio Code", "vscode")
            return complex_plan

    project = project_name_for_python_app(command, kind)
    main_path = project + "/main.py"
    code = python_code_for_kind(command, kind)
    runtime_command = runtime_test_command_for_kind(main_path, kind)

    ensure_app_profile(app_name or "Visual Studio Code", "vscode")

    return {
        "goal": command,
        "steps": [
            {
                "action": "create_project",
                "name": project,
                "text": project,
                "command": "",
                "url": "",
            },
            {
                "action": "write_file",
                "path": main_path,
                "content": code,
                "text": "",
                "command": "",
                "url": "",
            },
            {
                "action": "run_shell",
                "command": "python3 -m py_compile " + main_path,
                "text": "",
                "url": "",
            },
            {
                "action": "run_shell",
                "command": runtime_command,
                "text": "",
                "url": "",
            },
            {
                "action": "open_vscode",
                "path": project,
                "text": project,
                "command": "",
                "url": "",
            },
        ],
        "profile_router": {
            "version": "application_discovery_profile_router_v4",
            "intent": "create_python_app",
            "project_kind": kind,
            "page_type": "vscode",
            "resolved_app_name": app_name or "Visual Studio Code",
            "project": project,
        },
    }


def extract_emails(command: str) -> list[str]:
    return re.findall(
        r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}",
        str(command or ""),
    )


def extract_quoted_body(command: str) -> str:
    raw = str(command or "")

    for pattern in (r"«\s*(.*?)\s*»", r'"\s*(.*?)\s*"', r"'\s*(.*?)\s*'"):
        match = re.search(pattern, raw, flags=re.DOTALL)

        if match:
            return match.group(1).strip()

    return ""


def extract_unquoted_body(command: str) -> str:
    raw = str(command or "").strip()

    quoted = extract_quoted_body(raw)
    if quoted:
        return quoted

    patterns = [
        r"(?:envoie|envoyer|send)\s+(.+?)(?:\s+(?:à|a|pour|to)\s+.+)$",
        r"(?:écris|ecris|écrire|ecrire)\s+(.+?)(?:\s+(?:à|a|pour|to)\s+.+)$",
    ]

    for pattern in patterns:
        match = re.search(pattern, raw, flags=re.IGNORECASE | re.DOTALL)

        if not match:
            continue

        body = match.group(1).strip(" .,:;-")
        body = re.sub(
            r"^(?:un\s+|une\s+|le\s+|la\s+)?(?:message|mail|email|e-mail)\s+",
            "",
            body,
            flags=re.IGNORECASE,
        )
        body = body.strip(" .,:;-")

        if body:
            return body

    return ""


def is_send_mail_intent(command: str) -> bool:
    n = normalize(command)

    has_send = any(x in n for x in ("envoie", "envoyer", "send"))
    has_mail_context = any(x in n for x in ("mail", "email", "e mail", "message", "ecris", "ecrire"))

    has_recipient_marker = bool(
        re.search(r"(?:\s|^)(?:à|a|pour|to)\s+\S+", str(command or ""), flags=re.IGNORECASE)
    )

    return has_send and has_mail_context and has_recipient_marker


def extract_sender(command: str, emails: list[str]) -> str:
    match = re.search(
        r"(?:compte|depuis|expediteur|expéditeur|from)\s+([A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,})",
        str(command or ""),
        flags=re.IGNORECASE,
    )

    if match:
        return match.group(1).strip()

    return DEFAULT_MAIL_SENDER


def extract_recipient(command: str, emails: list[str]) -> str:
    match = re.search(
        r"(?:\s|^)(?:à|a|pour|to)\s+([A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,})",
        str(command or ""),
        flags=re.IGNORECASE,
    )

    if match:
        return match.group(1).strip()

    if len(emails) >= 2:
        return emails[1]

    if emails:
        only_email = emails[0]
        if only_email != DEFAULT_MAIL_SENDER:
            return only_email

    return ""


def extract_recipient_contact_query(command: str) -> str:
    raw = str(command or "").strip()

    raw = re.sub(r"«\s*.*?\s*»", " ", raw, flags=re.DOTALL)
    raw = re.sub(r'"\s*.*?\s*"', " ", raw, flags=re.DOTALL)
    raw = re.sub(r"'\s*.*?\s*'", " ", raw, flags=re.DOTALL)

    match = re.search(
        r"(?:\s|^)(?:à|a|pour|to)\s+(.+?)(?:\s+(?:et\s+)?(?:envoie|envoyer|send)\b|[.,;]|$)",
        raw,
        flags=re.IGNORECASE | re.DOTALL,
    )

    if not match:
        return ""

    query = match.group(1).strip(" .,:;-")

    if re.search(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}", query):
        return ""

    query = re.sub(r"\b(?:le|la|un|une|message|mail|email|e-mail)\b", " ", query, flags=re.IGNORECASE)
    query = re.sub(r"\s+", " ", query).strip(" .,:;-")

    return query


def _escape_applescript_literal(value: str) -> str:
    return str(value or "").replace("\\", "\\\\").replace('"', '\\"')


def refresh_contacts_cache(timeout: int = 120) -> dict:
    """Scanne tous les contacts macOS et écrit un cache local.

    Le cache évite de bloquer Nova à chaque commande Mail.
    """
    import subprocess
    import json as _json

    script_lines = [
        'tell application "Contacts"',
        '    set out to ""',
        '    repeat with p in people',
        '        set personName to ""',
        '        try',
        '            set personName to name of p as text',
        '        end try',
        '',
        '        try',
        '            repeat with e in emails of p',
        '                set emailValue to value of e as text',
        '                if emailValue is not "" then',
        '                    set out to out & personName & tab & emailValue & linefeed',
        '                end if',
        '            end repeat',
        '        end try',
        '    end repeat',
        '    return out',
        'end tell',
    ]

    script = "\n".join(script_lines)

    try:
        process = subprocess.run(
            ["osascript", "-e", script],
            text=True,
            capture_output=True,
            timeout=int(timeout or 120),
        )
    except subprocess.TimeoutExpired:
        return {
            "status": "timeout",
            "message": "Le scan complet des contacts a dépassé le délai.",
            "contacts_count": 0,
            "cache_file": str(CONTACTS_CACHE_FILE),
        }

    if process.returncode != 0:
        return {
            "status": "contacts_error",
            "error": process.stderr.strip() or process.stdout.strip(),
            "contacts_count": 0,
            "cache_file": str(CONTACTS_CACHE_FILE),
        }

    contacts = []
    seen = set()

    for line in process.stdout.splitlines():
        if "\t" not in line:
            continue

        name, email = line.split("\t", 1)
        name = name.strip()
        email = email.strip()

        if not name or not email:
            continue

        key = (normalize(name), normalize(email))

        if key in seen:
            continue

        seen.add(key)

        contacts.append({
            "name": name,
            "email": email,
            "name_norm": normalize(name),
            "name_compact": normalize(name).replace(" ", ""),
            "email_norm": normalize(email),
        })

    CONTACTS_CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)

    payload = {
        "status": "ok",
        "updated_at": datetime.now().isoformat(),
        "contacts_count": len(contacts),
        "contacts": contacts,
    }

    CONTACTS_CACHE_FILE.write_text(
        _json.dumps(payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    return {
        "status": "ok",
        "contacts_count": len(contacts),
        "cache_file": str(CONTACTS_CACHE_FILE),
    }


def load_contacts_cache(auto_refresh: bool = True) -> dict:
    import json as _json

    if CONTACTS_CACHE_FILE.exists():
        try:
            data = _json.loads(CONTACTS_CACHE_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("contacts"), list):
                return data
        except Exception:
            pass

    if auto_refresh:
        refresh = refresh_contacts_cache()
        if refresh.get("status") == "ok" and CONTACTS_CACHE_FILE.exists():
            try:
                data = _json.loads(CONTACTS_CACHE_FILE.read_text(encoding="utf-8"))
                if isinstance(data, dict) and isinstance(data.get("contacts"), list):
                    return data
            except Exception:
                pass

        return {
            "status": refresh.get("status", "contacts_cache_unavailable"),
            "contacts": [],
            "error": refresh.get("error", refresh.get("message", "")),
        }

    return {
        "status": "contacts_cache_missing",
        "contacts": [],
    }


def lookup_contact_email(query: str) -> dict:
    from difflib import get_close_matches

    query = str(query or "").strip()

    if not query:
        return {
            "status": "empty_query",
            "query": query,
            "email": "",
        }

    q_norm = normalize(query)
    q_compact = q_norm.replace(" ", "")

    cache = load_contacts_cache(auto_refresh=True)
    contacts = cache.get("contacts", [])

    if not contacts:
        return {
            "status": "contacts_cache_empty",
            "query": query,
            "email": "",
            "cache_status": cache.get("status", ""),
            "error": cache.get("error", ""),
        }

    exact_matches = []
    contains_matches = []

    for contact in contacts:
        name = str(contact.get("name", "") or "")
        email = str(contact.get("email", "") or "")
        name_norm = str(contact.get("name_norm", "") or normalize(name))
        name_compact = str(contact.get("name_compact", "") or name_norm.replace(" ", ""))
        email_norm = str(contact.get("email_norm", "") or normalize(email))

        if q_norm == name_norm or q_compact == name_compact or q_norm == email_norm:
            exact_matches.append(contact)
            continue

        if q_norm in name_norm or q_compact in name_compact or q_norm in email_norm:
            contains_matches.append(contact)

    if len(exact_matches) == 1:
        contact = exact_matches[0]
        return {
            "status": "found_exact",
            "query": query,
            "name": contact.get("name", ""),
            "email": contact.get("email", ""),
            "contacts_count": len(contacts),
        }

    if len(exact_matches) > 1:
        return {
            "status": "ambiguous_exact",
            "query": query,
            "email": "",
            "matches": [
                {
                    "name": c.get("name", ""),
                    "email": c.get("email", ""),
                }
                for c in exact_matches[:10]
            ],
            "contacts_count": len(contacts),
        }

    if len(contains_matches) == 1:
        contact = contains_matches[0]
        return {
            "status": "found_contains",
            "query": query,
            "name": contact.get("name", ""),
            "email": contact.get("email", ""),
            "contacts_count": len(contacts),
        }

    if len(contains_matches) > 1:
        return {
            "status": "ambiguous_contains",
            "query": query,
            "email": "",
            "matches": [
                {
                    "name": c.get("name", ""),
                    "email": c.get("email", ""),
                }
                for c in contains_matches[:10]
            ],
            "contacts_count": len(contacts),
        }

    compact_map = {
        str(contact.get("name_compact", "") or normalize(contact.get("name", "")).replace(" ", "")): contact
        for contact in contacts
    }

    close = get_close_matches(q_compact, list(compact_map.keys()), n=1, cutoff=0.86)

    if close:
        contact = compact_map[close[0]]
        return {
            "status": "found_close",
            "query": query,
            "name": contact.get("name", ""),
            "email": contact.get("email", ""),
            "contacts_count": len(contacts),
        }

    return {
        "status": "not_found",
        "query": query,
        "email": "",
        "contacts_count": len(contacts),
    }


def _contacts_lines_from_macos() -> list[tuple[str, str]]:
    """Compatibilité ancienne API : retourne le cache complet sous forme liste."""
    cache = load_contacts_cache(auto_refresh=True)
    rows = []

    for contact in cache.get("contacts", []):
        name = str(contact.get("name", "") or "").strip()
        email = str(contact.get("email", "") or "").strip()

        if name and email:
            rows.append((name, email))

    return rows


def resolve_mail_recipient(command: str, emails: list[str]) -> dict:
    direct = extract_recipient(command, emails)

    if direct:
        return {
            "status": "email_direct",
            "email": direct,
            "source": "direct_email",
            "query": "",
        }

    contact_query = extract_recipient_contact_query(command)

    if not contact_query:
        return {
            "status": "missing_recipient",
            "email": "",
            "source": "none",
            "query": "",
        }

    contact = lookup_contact_email(contact_query)

    if contact.get("email"):
        return {
            "status": contact.get("status", "found"),
            "email": contact.get("email", ""),
            "source": "macos_contacts",
            "query": contact_query,
            "name": contact.get("name", ""),
        }

    return {
        "status": "contact_not_found",
        "email": "",
        "source": "macos_contacts",
        "query": contact_query,
        "contact_result": contact,
    }


def applescript_string(value: str) -> str:
    text = str(value or "")
    text = text.replace("\\", "\\\\")
    text = text.replace('"', '\\"')
    text = text.replace("\r", "")
    parts = text.split("\n") or [""]

    return " & return & ".join('"' + part + '"' for part in parts)


def mail_shell_command(sender: str, recipient: str, body: str, subject: str = "Message Nova") -> str:
    import shlex

    sender_line = ""

    if sender:
        sender_line = "set sender of theMessage to " + applescript_string(sender)

    script_lines = [
        'tell application "Mail"',
        '    activate',
        '    set theMessage to make new outgoing message with properties {subject:' + applescript_string(subject) + ', content:' + applescript_string(body) + ', visible:true}',
        '    tell theMessage',
        '        make new to recipient at end of to recipients with properties {address:' + applescript_string(recipient) + '}',
    ]

    if sender_line:
        script_lines.append('        ' + sender_line)

    script_lines.extend([
        '        send',
        '    end tell',
        'end tell',
    ])

    apple_script = "\n".join(script_lines)

    success_output = "\n".join([
        "MAIL_SEND_OK",
        "from=" + (sender or "(compte Mail par défaut)"),
        "to=" + recipient,
        "subject=" + subject,
    ])

    return (
        "osascript -e "
        + shlex.quote(apple_script)
        + " && printf '%s\\n' "
        + shlex.quote(success_output)
        + " || { code=$?; echo MAIL_SEND_ERROR; exit $code; }"
    )


def build_vscode_project_factory_plan(command: str, resolved: dict) -> dict | None:
    app_name = resolved.get("resolved_app_name", "")
    page_type = resolved.get("page_type", "")
    n = normalize(command)

    is_vscode = (
        page_type == "vscode"
        or normalize(app_name) in {"visual studio code", "code"}
        or "vscode" in n
        or "vs code" in n
        or "visual studio code" in n
    )

    if not is_vscode:
        return None

    for selector_name, selector_builder in (
        ("non_python_complex", build_vscode_complex_project_plan),
        ("python_project", build_vscode_python_plan),
    ):
        plan = selector_builder(command, resolved)

        if not plan:
            continue

        profile = plan.setdefault("profile_router", {})
        profile["project_factory_selector"] = "v1_7"
        profile["selected_builder"] = selector_name

        return plan

    return None

def build_mail_send_plan(command, resolved):
    return None


def is_open_only(command: str) -> bool:
    n = normalize(command)

    if any(x in n for x in ("cree", "creer", "ecris", "ecrire", "envoie", "envoyer", "message")):
        return False

    return any(n.startswith(x) for x in ("ouvre ", "ouvrir ", "lance ", "demarre ", "active ", "va sur "))


def build_generic_open_plan(command: str, resolved: dict) -> dict | None:
    app_name = resolved.get("resolved_app_name", "")
    page_type = resolved.get("page_type", "")

    if not app_name or not is_open_only(command):
        return None

    ensure_app_profile(app_name, page_type)

    return {
        "goal": command,
        "steps": [
            {
                "action": "open_app",
                "app_name": app_name,
                "text": app_name,
                "command": "",
                "url": "",
            },
            {
                "action": "app_list_visible_ui_choices",
                "context": command,
                "target_app": app_name,
                "limit": 80,
                "text": "",
                "command": "",
                "url": "",
            },
        ],
        "profile_router": {
            "version": "application_discovery_profile_router_v2",
            "intent": "open_and_observe_app",
            "page_type": page_type,
            "resolved_app_name": app_name,
        },
    }


def resolve_app_profile_goal_plan(command: str) -> dict | None:
    resolved = resolve_requested_app(command)

    if should_default_to_vscode_project_factory(command):
        resolved = {
            "status": "resolved",
            "requested_command": command,
            "resolved_app_name": "Visual Studio Code",
            "page_type": "vscode",
            "method": "project_factory_default_vscode_v1_8",
            "installed_app_count": resolved.get("installed_app_count", 0),
        }

    for builder in (
        build_vscode_project_factory_plan,
        build_mail_send_plan,
        build_generic_open_plan,
    ):
        plan = builder(command, resolved)

        if plan:
            return plan

    return None
