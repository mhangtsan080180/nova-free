
import json

def log_execution(event_type, data):
    try:
        Path("logs").mkdir(exist_ok=True)
        with open("logs/execution_log.jsonl", "a") as f:
            f.write(json.dumps({
                "time": __import__("datetime").datetime.now().isoformat(),
                "type": event_type,
                "data": data
            }) + "\n")
    except:
        pass


import time
from state.task_state import load_tasks, save_tasks

task_queue = []


def is_resume_command(goal):
    lowered = str(goal or "").strip().lower()

    resume_commands = [
        "continue",
        "continuer",
        "reprends",
        "reprend",
        "reprendre",
        "continue le projet",
        "reprends le projet",
        "reprends là où tu t'étais arrêté",
        "reprend là où tu t'étais arrêté",
        "termine ce que tu faisais"
    ]

    return any(command in lowered for command in resume_commands)


def build_auto_resume_task(goal):
    try:
        from tools.app_profile_tools import get_universal_resume_state

        resume_state = get_universal_resume_state()
    except Exception as e:
        return {
            "goal": goal,
            "plan": {
                "steps": [
                    {
                        "action": "run_shell",
                        "command": "echo AUTO_RESUME_STATE_FAILED"
                    }
                ]
            },
            "auto_resume_error": str(e)
        }

    resume_hint = resume_state.get("resume_hint", "")
    current_goal = resume_state.get("current_goal", "")
    last_action = resume_state.get("last_action", "")
    last_success = resume_state.get("last_success", "")

    if current_goal and last_action and last_success is True:
        next_context = (
            "AUTO_RESUME_V3_NEXT_STEP | "
            "L'objectif précédent semble terminé. "
            "Détermine uniquement la prochaine action utile, concrète et sûre. "
            "Ne répète pas la dernière action si elle a déjà réussi. "
            f"current_goal={current_goal} | "
            f"last_action={last_action} | "
            f"last_success={last_success} | "
            f"resume_hint={resume_hint}"
        )

        try:
            context = build_context(current_goal + "\n\n" + next_context)
            decision = llm_decide(context)

            if isinstance(decision, dict) and "steps" in decision:
                steps = decision["steps"]

                if isinstance(steps, list) and steps:
                    return {
                        "goal": current_goal,
                        "auto_resume": True,
                        "auto_resume_v3": True,
                        "resume_state": resume_state,
                        "plan": {
                            "steps": steps
                        }
                    }
        except Exception as e:
            resume_v3_error = str(e)
        else:
            resume_v3_error = "llm_decide returned no next steps"

        command = "echo " + repr(
            "AUTO_RESUME_GOAL_ALREADY_DONE | "
            f"current_goal={current_goal} | "
            f"last_action={last_action} | "
            f"last_success={last_success} | "
            f"resume_hint={resume_hint} | "
            f"auto_resume_v3_error={resume_v3_error}"
        )

        return {
            "goal": goal,
            "auto_resume": True,
            "resume_state": resume_state,
            "plan": {
                "steps": [
                    {
                        "action": "run_shell",
                        "command": command
                    }
                ]
            }
        }

    if current_goal:
        resume_context = (
            "AUTO_RESUME_V2 | "
            f"current_goal={current_goal} | "
            f"last_action={last_action} | "
            f"last_success={last_success} | "
            f"resume_hint={resume_hint}"
        )

        try:
            context = build_context(current_goal + "\n\n" + resume_context)
            decision = llm_decide(context)

            if isinstance(decision, dict) and "steps" in decision:
                steps = decision["steps"]

                read_only_resume_actions = {
                    "chrome_get_last_assistant_message",
                    "chrome_get_active_title",
                    "chrome_get_page_text",
                    "observe_chrome"
                }

                if (
                    len(steps) == 1
                    and isinstance(steps[0], dict)
                    and steps[0].get("action") in read_only_resume_actions
                ):
                    raise ValueError("auto_resume_read_only_plan_refused")

                return {
                    "goal": current_goal,
                    "auto_resume": True,
                    "resume_state": resume_state,
                    "plan": {
                        "steps": steps
                    }
                }
        except Exception as e:
            resume_error = str(e)
        else:
            resume_error = "llm_decide returned no steps"

        command = "echo " + repr(
            "AUTO_RESUME_V2_FALLBACK | "
            f"current_goal={current_goal} | "
            f"last_action={last_action} | "
            f"last_success={last_success} | "
            f"resume_hint={resume_hint} | "
            f"error={resume_error}"
        )
    else:
        command = "echo " + repr(
            "AUTO_RESUME_NO_CURRENT_GOAL | "
            f"last_action={last_action} | "
            f"last_success={last_success} | "
            f"resume_hint={resume_hint}"
        )

    return {
        "goal": goal,
        "auto_resume": True,
        "resume_state": resume_state,
        "plan": {
            "steps": [
                {
                    "action": "run_shell",
                    "command": command
                }
            ]
        }
    }


def enqueue(task):
    task_queue.append(task)

def process_task(task):

    goal = task.get("goal", "").lower()

    # simple dispatcher v1
    if "flask" in goal:
        from tools.project_tools import create_python_project
        return create_python_project("flask_app")

    if "shell" in goal or "pwd" in goal:
        from tools.shell_tools import run_shell
        return run_shell("pwd")

    if ("observe" in goal or "analyse" in goal or "analyser" in goal) and ("chrome" in goal or "page" in goal or "navigateur" in goal):
        from tools.chrome_dom_tools import observe_chrome
        return observe_chrome()

    if ("écris" in goal or "ecris" in goal or "tape" in goal or "remplis" in goal or "fill" in goal) and not ("fichier" in goal or "file" in goal or ".py" in goal or ".txt" in goal or ".json" in goal):
        from tools.chrome_dom_tools import chrome_fill_active_or_first_input

        value = goal

        markers = ["écris", "ecris", "tape", "remplis", "fill"]

        for marker in markers:
            if marker in value:
                value = value.split(marker, 1)[1].strip()
                break

        for suffix in [" dans chrome", " dans le chrome", " dans la page", " sur la page", " dans le champ", " dans input", " dans l input"]:
            value = value.replace(suffix, "").strip()

        if not value:
            return {
                "status": "error",
                "message": "Texte à saisir introuvable."
            }

        if "chatgpt" in goal or "chrome" in goal:
            from tools.chrome_dom_tools import chrome_paste_text_native
            result = chrome_paste_text_native(value)
        else:
            result = chrome_fill_active_or_first_input(value)

        return {
            "status": "done",
            "filled_text": value,
            "result": result
        }

    if ("envoie" in goal or "envoye" in goal or "submit" in goal or "entrée" in goal or "enter" in goal) and ("chrome" in goal or "chatgpt" in goal or "page" in goal):
        from tools.chrome_dom_tools import chrome_submit_chatgpt

        result = chrome_submit_chatgpt()

        return {
            "status": "done",
            "result": result
        }

    if ("clique" in goal or "click" in goal) and ("chrome" in goal or "page" in goal or "bouton" in goal):

        from tools.chrome_dom_tools import chrome_click_text

        trigger = None

        markers = ["clique sur", "click on", "click", "clique"]

        lowered = goal.lower()

        for marker in markers:
            if marker in lowered:
                trigger = lowered.split(marker, 1)[1].strip()
                break

        if trigger:
            for suffix in [" dans chrome", " dans le chrome", " dans la page", " sur la page", " dans navigateur", " dans le navigateur"]:
                trigger = trigger.replace(suffix, "").strip()

        if not trigger:
            return {
                "status": "error",
                "message": "Texte cible introuvable."
            }

        result = chrome_click_text(trigger)

        return {
            "status": "done",
            "clicked_text": trigger,
            "result": result
        }

    if ("chrome" in goal or "navigateur" in goal or "ouvrir" in goal or "open" in goal) and (".com" in goal or "http" in goal):
        from tools.browser_tools import chrome_open_url, chrome_get_active_title, chrome_get_page_text
        from tools.chrome_dom_tools import chrome_wait_for_url_contains

        url = None

        for word in goal.replace(",", " ").split():
            if word.startswith("http://") or word.startswith("https://"):
                url = word
                break

            if "." in word and not word.endswith("."):
                url = "https://" + word
                break

        if not url:
            return {
                "status": "error",
                "message": "Aucune URL détectée."
            }

        opened = chrome_open_url(url)

        wait_fragment = url.replace("https://", "").replace("http://", "").split("/")[0]
        waited = chrome_wait_for_url_contains(wait_fragment, timeout=10)

        title = chrome_get_active_title()
        text = chrome_get_page_text()

        return {
            "status": "done",
            "url": url,
            "opened": opened,
            "waited": waited,
            "title": title,
            "text": text
        }

    return {
        "status": "executed_via_engine",
        "goal": task.get("goal", ""),
        "message": "Aucun executor disponible pour cette tâche."
    }


def run_engine():

    while True:

        # STEP 4: load persistent memory
        sync_memory()


        tasks = load_tasks()

        for t in tasks:
            if t.get("status") == "created":
                enqueue(t)

        if task_queue:
            task = task_queue.pop(0)

            try:
                result = process_task(task)
                task["status"] = "done"
                task["result"] = result

            except Exception as e:
                task["status"] = "error"
                task["error"] = str(e)

            save_tasks(tasks)

        time.sleep(0.5)



def auto_replan_task(task, previous_result):
    goal = task.get("goal", "")

    if task.get("auto_replanning_attempted"):
        return previous_result

    task["auto_replanning_attempted"] = True

    runtime_error_type = ""
    missing_module = ""

    if isinstance(previous_result, dict):
        runtime_error_type = str(previous_result.get("runtime_error_type", "") or "")

        for item in previous_result.get("results", []):
            if not isinstance(item, dict):
                continue

            runtime_evaluation = item.get("runtime_evaluation")
            if not isinstance(runtime_evaluation, dict):
                continue

            if not missing_module:
                missing_module = str(runtime_evaluation.get("missing_module", "") or "")

    runtime_context = ""

    if runtime_error_type:
        runtime_context += "\nType erreur runtime: " + runtime_error_type

    if missing_module:
        runtime_context += "\nModule manquant: " + missing_module

    if runtime_error_type == "missing_dependency":
        runtime_context += (
            "\nConsigne réparation: ne relance pas exactement la même commande. "
            "Si le module manquant semble être une vraie dépendance connue, propose une installation ciblée. "
            "Si le module semble local, inexistant ou inventé, propose une correction du code ou conserve needs_replanning."
        )

    context = build_context(
        goal
        + "\n\nAUTO REPLANNING CONTEXT:"
        + "\nLe plan précédent a demandé une replanification."
        + "\nRaison: "
        + str(previous_result.get("reason", "unknown"))
        + runtime_context
        + "\nReconstruis un plan minimal qui respecte strictement l'objectif initial."
    )

    decision = llm_decide(context)

    if not isinstance(decision, dict) or "steps" not in decision:
        return {
            "status": "needs_replanning",
            "reason": "auto_replanning_failed",
            "previous_result": previous_result,
            "decision": decision
        }

    task["plan"] = {
        "goal": goal,
        "steps": decision.get("steps", []),
        "auto_replanned": True,
        "previous_replanning_reason": previous_result.get("reason", "")
    }

    log_execution("auto_replanning_plan", task["plan"])
    previous_failed_commands = set()

    if isinstance(previous_result, dict):
        for item in previous_result.get("results", []):
            if not isinstance(item, dict):
                continue

            runtime_evaluation = item.get("runtime_evaluation")
            if not isinstance(runtime_evaluation, dict):
                continue

            if runtime_evaluation.get("runtime_success") is False:
                step = item.get("step", {})
                if isinstance(step, dict):
                    command = str(step.get("command", "") or "").strip()
                    if command:
                        previous_failed_commands.add(command)

    repeated_failed_commands = []
    plan_commands = [
        str(step.get("command", "") or "").strip()
        for step in task["plan"].get("steps", [])
        if isinstance(step, dict)
    ]

    has_repair_command = any(
        "python3 -m pip install" in command or "python -m pip install" in command
        for command in plan_commands
    )

    for command in plan_commands:
        if command and command in previous_failed_commands and not has_repair_command:
            repeated_failed_commands.append(command)

    if repeated_failed_commands:
        return {
            "status": "needs_replanning",
            "reason": "repeated_failed_runtime_command",
            "previous_replanning_reason": previous_result.get("reason", ""),
            "repeated_failed_commands": repeated_failed_commands,
            "previous_result": previous_result,
            "new_plan": task["plan"]
        }


    replanned_result = execute_structured_plan(task)

    final_status = "auto_replanned"

    if isinstance(replanned_result, dict) and replanned_result.get("status") == "needs_replanning":
        final_status = "needs_replanning"

    return {
        "status": final_status,
        "previous_result": previous_result,
        "new_plan": task["plan"],
        "execution": replanned_result
    }



def _normalize_nova_command(value):
    return str(value or "").lower().strip(" .,!?:;")


def _nova_clean_search_query(value):
    """Nettoie les mots parasites d'une requête navigateur."""
    import re

    query = str(value or "").strip()
    query = query.strip(" \t\n\r\"'«».,;:!?")

    browser_prefixes = [
        r"^google\s+chrome\s+sur\s+",
        r"^google\s+chrome\s+",
        r"^chrome\s+sur\s+",
        r"^google\s+sur\s+",
        r"^sur\s+",
        r"^dans\s+",
        r"^pour\s+",
        r"^de\s+",
        r"^du\s+",
        r"^des\s+",
        r"^à\s+",
        r"^a\s+",
    ]

    changed = True

    while changed:
        changed = False

        for pattern in browser_prefixes:
            new_query = re.sub(pattern, "", query, flags=re.IGNORECASE).strip()

            if new_query != query:
                query = new_query
                changed = True

    query = re.sub(r"\s+", " ", query).strip()

    return query


def _nova_extract_domain(value):
    """Extrait un domaine simple depuis une commande utilisateur."""
    import re

    raw = str(value or "").strip()

    match = re.search(
        r"\b((?:[a-zA-Z0-9-]+\.)+[a-zA-Z]{2,})(?:/[^\s]*)?",
        raw
    )

    if not match:
        return ""

    domain = match.group(1).strip().strip(".,;:!?")

    if not domain:
        return ""

    return domain


def _nova_has_read_page_intent(value):
    """Détecte une intention de lecture du contenu de page."""
    lowered = str(value or "").lower()

    read_terms = [
        "lis-moi la page",
        "lis moi la page",
        "lis la page",
        "lire la page",
        "dis-moi la page",
        "dis moi la page",
        "que dit la page",
        "résume la page",
        "resume la page",
        "analyse la page",
        "lis-moi le résultat",
        "lis moi le résultat",
        "lis-moi la température",
        "lis moi la température",
        "donne-moi la température",
        "donne moi la température",
    ]

    return any(term in lowered for term in read_terms)


def _nova_split_search_followups(tail):
    """Sépare query, cible de clic et intention de lecture."""
    import re

    raw_tail = str(tail or "").strip()

    read_intent = False
    read_target = ""
    working = raw_tail

    read_match = re.search(
        r"(?:(?:,|;)?\s*(?:ensuite|puis|et)\s+)?"
        r"(?:lis(?:-moi)?|lire|dis(?:-moi)?|donne(?:-moi)?|résume|resume|analyse)\s+"
        r"(.+)$",
        working,
        flags=re.IGNORECASE
    )

    if read_match:
        read_intent = True
        read_payload = read_match.group(1).strip(" \t\n\r\"'«».,;")
        working = working[:read_match.start()].strip(" \t\n\r\"'«».,;:")

        page_target_match = re.search(
            r"^(?:la\s+)?page\s+(.+)$",
            read_payload,
            flags=re.IGNORECASE
        )

        if page_target_match:
            candidate = page_target_match.group(1).strip(" \t\n\r\"'«».,;:")

            if candidate:
                read_target = candidate

    click_target = ""
    click_match = re.search(
        r"(?:(?:,|;)?\s*)?"
        r"(?:(?:ensuite|puis|et)\s+)?"
        r"(?:clique\s+sur|click\s+on|click)\s+(.+)$",
        working,
        flags=re.IGNORECASE
    )

    if click_match:
        click_target = click_match.group(1).strip(" \t\n\r\"'«».,;")
        query = working[:click_match.start()].strip(" \t\n\r\"'«».,;:!?")
    else:
        query = working.strip(" \t\n\r\"'«».,;:!?")

    if read_target and not click_target:
        click_target = read_target

    return {
        "query": _nova_clean_search_query(query),
        "click_target": click_target,
        "read_intent": read_intent,
        "read_target": read_target,
    }


def normalize_explicit_youtube_search_goal_plan(command):
    """Recherche YouTube explicite.

    Contrat :
    - "recherche sur YouTube X" ouvre directement YouTube ;
    - aucune recherche Google intermédiaire ;
    - aucun autoclic ;
    - observation immédiate des résultats ;
    - l'utilisateur choisit ensuite avec "choix N".
    """
    import re
    import urllib.parse

    raw = str(command or "").strip()

    if not raw:
        return None

    patterns = [
        r"^(?:recherche|cherche|search)\s+(?:sur|dans)\s+youtube\s+(.+)$",
        r"^(?:recherche|cherche|search)\s+youtube\s+(.+)$",
        r"^(?:ouvre|ouvrir|va\s+sur|vas\s+sur)\s+youtube\s+(?:et\s+)?(?:recherche|cherche)\s+(.+)$",
    ]

    query = ""

    for pattern in patterns:
        match = re.search(pattern, raw, flags=re.IGNORECASE)

        if match:
            query = str(match.group(1) or "").strip(" \t\n\r\"'«».,;:!?")
            break

    if not query:
        return None

    query = re.sub(
        r"\s*,?\s*(?:et|puis|ensuite)\s+(?:clique|clic|click|ouvre|ouvrir|choisis|choisir|sélectionne|selectionne|lance)\b.*$",
        "",
        query,
        flags=re.IGNORECASE
    ).strip()

    query = re.sub(r"\s+", " ", query).strip()

    if not query:
        return None

    search_url = (
        "https://www.youtube.com/results?search_query="
        + urllib.parse.quote_plus(query)
    )

    return {
        "goal": raw,
        "steps": [
            {
                "action": "open_app",
                "app_name": "Google Chrome",
                "text": "Google Chrome",
                "url": "",
                "command": ""
            },
            {
                "action": "chrome_open_url",
                "url": search_url,
                "text": query,
                "command": ""
            },
            {
                "action": "chrome_list_visible_ui_choices",
                "context": "youtube_search:" + query,
                "url": "",
                "command": "",
                "limit": 80,
                "session_guard": False
            }
        ],
        "auto_normalized": "explicit_youtube_search_observe_v1",
        "requires_user_choice": True
    }


def normalize_browser_search_goal_plan(command):
    """Plan déterministe pour recherche Google, recherche + clic, ou recherche + lecture."""
    import re
    import urllib.parse

    raw = str(command or "").strip()

    if not raw:
        return None
    lowered = raw.lower()

    search_terms = (
        "recherche",
        "cherche",
        "search"
    )

    if not any(term in lowered for term in search_terms):
        return None

    has_browser_context = (
        "google" in lowered
        or "chrome" in lowered
        or "navigateur" in lowered
        or "browser" in lowered
        or lowered.startswith("recherche ")
        or lowered.startswith("cherche ")
        or lowered.startswith("search ")
    )

    if not has_browser_context:
        return None

    cleaned = (
        raw
        .replace("«", "")
        .replace("»", "")
        .replace("“", "")
        .replace("”", "")
    )

    search_match = re.search(
        r"(?:recherche|cherche|search(?:\s+for)?)\s+(.+)$",
        cleaned,
        flags=re.IGNORECASE
    )

    if not search_match:
        return None

    tail = search_match.group(1).strip()

    explicit_google_search = bool(re.search(
        r"^(?:recherche|cherche|search)\s+(?:sur|dans)\s+google\b|^(?:recherche|cherche|search)\s+google\b",
        cleaned,
        flags=re.IGNORECASE
    ))

    if explicit_google_search:
        tail = re.sub(
            r"^(?:sur|dans)\s+google\s+",
            "",
            tail,
            flags=re.IGNORECASE
        ).strip()

        tail = re.sub(
            r"^google\s+",
            "",
            tail,
            flags=re.IGNORECASE
        ).strip()

    split = _nova_split_search_followups(tail)

    query = split["query"]
    click_target = split["click_target"]
    read_intent = split["read_intent"]

    if not query:
        return None

    domain = _nova_extract_domain(query)

    steps = [
        {
            "action": "open_app",
            "app_name": "Google Chrome",
            "text": "Google Chrome",
            "url": "",
            "command": ""
        }
    ]

    # Si l'utilisateur demande clairement de lire une page d'un domaine, ouvrir le domaine directement.
    if domain and read_intent and not click_target:
        steps.append({
            "action": "chrome_open_url",
            "url": "https://" + domain,
            "text": "",
            "command": ""
        })

        steps.append({
            "action": "chrome_get_page_text",
            "url": "",
            "text": "",
            "command": ""
        })

        return {
            "goal": raw,
            "steps": steps,
            "auto_normalized": "composite_browser_intent_v1_direct_domain_read"
        }

    search_query = query

    if click_target:
        normalized_query = query.lower()
        normalized_target = click_target.lower()

        if normalized_target not in normalized_query:
            search_query = query + " " + click_target

    search_url = (
        "https://www.google.com/search?q="
        + urllib.parse.quote_plus(search_query)
    )

    steps.append({
        "action": "chrome_open_url",
        "url": search_url,
        "text": search_query,
        "command": ""
    })

    if explicit_google_search and not click_target and not read_intent:
        steps.append({
            "action": "chrome_list_visible_ui_choices",
            "context": "google_search:" + search_query,
            "url": "",
            "command": "",
            "limit": 80,
            "session_guard": False
        })

    if click_target:
        steps.append({
            "action": "chrome_click_text",
            "url": "",
            "text": click_target,
            "command": ""
        })

    if read_intent:
        steps.append({
            "action": "chrome_get_page_text",
            "url": "",
            "text": "",
            "command": ""
        })

    return {
        "goal": raw,
        "steps": steps,
        "auto_normalized": "composite_browser_intent_v1"
    }


def normalize_read_page_goal_plan(command):
    """Force les demandes 'lis/dis/résume la page' vers la lecture du contenu, pas le titre."""
    raw = str(command or "").strip()

    if not raw:
        return None

    if not _nova_has_read_page_intent(raw):
        return None

    return {
        "goal": raw,
        "steps": [
            {
                "action": "chrome_get_page_text",
                "url": "",
                "text": "",
                "command": ""
            }
        ],
        "auto_normalized": "read_page_command_guard_v1"
    }


def normalize_exact_click_goal_plan(command):
    """Empêche le LLM d'inventer plusieurs clics quand l'utilisateur demande un clic exact."""
    import re

    raw = str(command or "").strip()

    if not raw:
        return None

    lowered = raw.lower()

    if any(term in lowered for term in ("recherche", "cherche", "search")):
        return None

    first_result_terms = (
        "premier résultat",
        "premier resultat",
        "1er résultat",
        "1er resultat",
        "first result"
    )

    if any(term in lowered for term in first_result_terms):
        return None

    match = re.search(
        r"^\s*(?:clique\s+sur|clique|click\s+on|click)\s+(.+?)\s*$",
        raw,
        flags=re.IGNORECASE
    )

    if not match:
        return None

    target = match.group(1).strip(" \t\n\r\"'«».,;")

    if len(target) < 3:
        return None

    return {
        "goal": raw,
        "steps": [
            {
                "action": "chrome_click_text",
                "url": "",
                "text": target,
                "command": ""
            }
        ],
        "auto_normalized": "exact_click_guard_v1"
    }



def youtube_context_path():
    from pathlib import Path
    return Path(__file__).resolve().parents[1] / "memory" / "youtube_context.json"


def load_youtube_context():
    import json

    path = youtube_context_path()

    if not path.exists():
        return {}

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_youtube_context_update(update):
    import json
    from datetime import datetime

    path = youtube_context_path()
    path.parent.mkdir(parents=True, exist_ok=True)

    data = load_youtube_context()

    if not isinstance(update, dict):
        update = {}

    data.update(update)
    data["updated_at"] = datetime.now().isoformat()

    path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    return data


def build_youtube_retry_plan_from_context(raw):
    """Rejoue la dernière recherche YouTube en excluant le résultat précédent."""
    import urllib.parse

    ctx = load_youtube_context()
    query = str(ctx.get("last_search_query", "") or "").strip()

    if not query:
        return None

    search_url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote_plus(query)

    return {
        "goal": str(raw or "").strip(),
        "steps": [
            {
                "action": "chrome_open_url",
                "url": search_url,
                "text": query,
                "command": ""
            },
            {
                "action": "chrome_click_youtube_best_result",
                "text": query,
                "url": "",
                "command": "",
                "allow_shorts": False,
                "prefer_long": True,
                "exclude_previous": True
            },
            {
                "action": "chrome_verify_youtube_video_started",
                "text": "",
                "url": "",
                "command": ""
            }
        ],
        "auto_normalized": "youtube_correction_replay_v1"
    }


def remember_user_feedback_memory(feedback_type, raw, payload=None):
    """Mémorise un feedback utilisateur exploitable par NOVA."""
    try:
        from pathlib import Path
        from datetime import datetime
        import json

        root = Path(__file__).resolve().parents[1]
        memory_dir = root / "memory"
        memory_file = memory_dir / "user_feedback_memory.jsonl"

        memory_dir.mkdir(parents=True, exist_ok=True)

        entry = {
            "created_at": datetime.now().isoformat(),
            "type": str(feedback_type or "").strip(),
            "raw": str(raw or "").strip(),
            "payload": payload if isinstance(payload, dict) else {}
        }

        with memory_file.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")

        return True

    except Exception:
        return False


def has_user_feedback_memory(feedback_type):
    """Indique si un feedback utilisateur de ce type a déjà été enregistré."""
    try:
        from pathlib import Path
        import json

        root = Path(__file__).resolve().parents[1]
        memory_file = root / "memory" / "user_feedback_memory.jsonl"

        if not memory_file.exists():
            return False

        target = str(feedback_type or "").strip()

        for line in memory_file.read_text(encoding="utf-8").splitlines()[-200:]:
            try:
                item = json.loads(line)
            except Exception:
                continue

            if item.get("type") == target:
                return True

    except Exception:
        return False

    return False


def _nova_allows_chatgpt(command):
    """ChatGPT est interdit sauf demande explicite."""
    lowered = str(command or "").lower()

    explicit_terms = [
        "chatgpt",
        "chat gpt",
        "dans chatgpt",
        "dans chat gpt",
        "ouvre chatgpt",
        "ouvre chat gpt",
        "demande à chatgpt",
        "demande a chatgpt",
        "écris dans chatgpt",
        "ecris dans chatgpt",
        "envoie dans chatgpt",
        "envoie à chatgpt",
        "envoie a chatgpt",
    ]

    return any(term in lowered for term in explicit_terms)


def _nova_plan_uses_chatgpt(plan):
    """Détecte si un plan tente d'utiliser ChatGPT."""
    if not isinstance(plan, dict):
        return False

    steps = plan.get("steps", [])

    if not isinstance(steps, list):
        return False

    chatgpt_actions = {
        "chrome_fill_chatgpt_input",
        "chrome_submit_chatgpt",
        "chrome_get_last_assistant_message",
    }

    for step in steps:
        if not isinstance(step, dict):
            continue

        action = str(step.get("action", "") or "")

        if action in chatgpt_actions:
            return True

        blob = " ".join([
            str(step.get("text", "") or ""),
            str(step.get("command", "") or ""),
            str(step.get("url", "") or "")
        ]).lower()

        if "chatgpt" in blob or "chat gpt" in blob:
            return True

    return False


def _nova_chatgpt_forbidden_plan(raw):
    """Remplace toute tentative ChatGPT non explicite par une réponse locale."""
    try:
        remember_user_feedback_memory(
            "chatgpt_forbidden_by_default",
            raw,
            {
                "rule": "do_not_use_chatgpt_unless_explicitly_requested",
                "forbidden_actions": [
                    "chrome_fill_chatgpt_input",
                    "chrome_submit_chatgpt",
                    "chrome_get_last_assistant_message"
                ],
                "allowed_only_if_user_says": [
                    "ChatGPT",
                    "dans ChatGPT",
                    "demande à ChatGPT",
                    "écris dans ChatGPT"
                ]
            }
        )
    except Exception:
        pass

    return _nova_direct_voice_answer_plan(
        raw,
        "Je n'utilise pas ChatGPT sauf si tu me le demandes explicitement. Je traite cette demande avec NOVA et ma mémoire locale.",
        "chatgpt_explicit_only_guard_v1"
    )


def convert_youtube_autoclick_to_choice_plan(plan):
    """Remplace le choix automatique YouTube par une liste de titres proposée à l'utilisateur."""
    if not isinstance(plan, dict):
        return plan

    steps = plan.get("steps", [])

    if not isinstance(steps, list):
        return plan

    converted = False
    new_steps = []

    for step in steps:
        if not isinstance(step, dict):
            new_steps.append(step)
            continue

        action = str(step.get("action", "") or "")

        if action == "chrome_click_youtube_best_result":
            new_steps.append({
                "action": "chrome_list_youtube_watch_candidates",
                "text": step.get("text", ""),
                "url": "",
                "command": "",
                "allow_shorts": step.get("allow_shorts", False),
                "prefer_long": step.get("prefer_long", True),
                "limit": 6
            })
            converted = True
            continue

        if action == "chrome_verify_youtube_video_started" and converted:
            continue

        new_steps.append(step)

    if converted:
        plan = dict(plan)
        plan["steps"] = new_steps
        plan["auto_normalized"] = "youtube_choice_list_v1"
        plan["requires_user_choice"] = True

    return plan


def normalize_media_pause_goal_plan(command):
    """Arrête/pause le média actif sans dépendre d'un profil spécial."""
    import re
    raw = str(command or "").strip()

    # Sécurité hors boucle vocale : si la commande arrive encore avec le wake word,
    # on le retire avant normalisation.
    raw = re.sub(
        r"^\s*(nova|nouva|nava|no\s+va)\b[\s,;:.!?-]*",
        "",
        raw,
        flags=re.IGNORECASE
    ).strip()

    lowered = raw.lower().strip(" .,!?:;")

    if not raw:
        return None

    media_terms = [
        "vidéo",
        "video",
        "clip",
        "titre",
        "musique",
        "chanson",
        "son",
        "lecture",
        "audio",
        "média",
        "media",
        "programme",
    ]

    stop_terms = [
        "arrête",
        "arrete",
        "stoppe",
        "stop",
        "pause",
        "mets en pause",
        "met en pause",
        "coupe",
    ]

    bare_media_commands = {
        "pause",
        "mets en pause",
        "met en pause",
        "stoppe la lecture",
        "arrête la lecture",
        "arrete la lecture",
    }

    if not any(term in lowered for term in stop_terms):
        return None

    if lowered not in bare_media_commands and not any(term in lowered for term in media_terms):
        return None

    return {
        "goal": raw,
        "steps": [
            {
                "action": "chrome_pause_media",
                "text": "",
                "url": "",
                "command": ""
            }
        ],
        "auto_normalized": "media_pause_v1"
    }

def normalize_media_resume_goal_plan(command):
    """Relance/reprend un média actif, avec focus YouTube si demandé."""
    import re

    raw = str(command or "").strip()
    lowered = raw.lower().strip(" .,!?:;")

    if not raw:
        return None

    resume_terms = [
        "redémarre",
        "redemarre",
        "redémarrer",
        "redemarrer",
        "reprends",
        "reprend",
        "reprendre",
        "relance",
        "relancer",
        "continue",
        "continuer",
        "démarre",
        "demarre",
        "lance",
    ]

    media_terms = [
        "vidéo",
        "video",
        "média",
        "media",
        "lecture",
        "musique",
        "audio",
        "son",
        "youtube",
    ]

    if not any(term in lowered for term in resume_terms):
        return None

    if not any(term in lowered for term in media_terms):
        return None

    steps = []

    if "youtube" in lowered or "onglet youtube" in lowered:
        steps.append({
            "action": "chrome_focus_or_open_target_and_observe",
            "target": "YouTube",
            "text": "YouTube",
            "url": "",
            "command": "",
            "limit": 24
        })

    steps.append({
        "action": "chrome_resume_media_and_observe",
        "text": "",
        "url": "",
        "command": "",
        "limit": 40
    })

    return {
        "goal": raw,
        "steps": steps,
        "auto_normalized": "media_resume_v1"
    }


def normalize_youtube_pause_goal_plan(command):
    """Compatibilité ancienne : redirige vers la pause média universelle."""
    return normalize_media_pause_goal_plan(command)



def _nova_has_saved_ui_choices():
    try:
        import json
        from pathlib import Path

        path = Path(__file__).resolve().parents[1] / "memory" / "ui_choices.json"

        if not path.exists():
            return False

        data = json.loads(path.read_text(encoding="utf-8"))

        return (
            isinstance(data, dict)
            and isinstance(data.get("choices"), list)
            and len(data.get("choices")) > 0
        )
    except Exception:
        return False



def _nova_ascii_lower(value):
    """Normalisation robuste pour comparaison vocale."""
    import re
    import unicodedata

    raw = str(value or "").strip().lower()
    raw = raw.replace("’", "'")

    normalized = unicodedata.normalize("NFD", raw)
    normalized = "".join(
        ch for ch in normalized
        if unicodedata.category(ch) != "Mn"
    )

    normalized = re.sub(r"[^a-z0-9'.:/+-]+", " ", normalized)
    normalized = re.sub(r"\s+", " ", normalized).strip()

    return normalized


def _nova_collapse_repeated_voice_command(command):
    """Nettoie les répétitions STT : 'observe notte. observe notte' -> 'observe notte'."""
    import re

    raw = str(command or "").strip()

    if not raw:
        return ""

    raw = re.sub(
        r"\b(?:nova|nouva|nava|no\s+va)\b[\s,;:.!?-]*",
        " ",
        raw,
        flags=re.IGNORECASE
    )

    raw = re.sub(r"\s+", " ", raw).strip(" \t\n\r,;:.!?")

    parts = [
        p.strip(" \t\n\r,;:.!?")
        for p in re.split(r"[.!?]+", raw)
        if p.strip(" \t\n\r,;:.!?")
    ]

    if len(parts) >= 2:
        first_norm = _nova_ascii_lower(parts[0])
        second_norm = _nova_ascii_lower(parts[1])

        if first_norm and second_norm:
            if first_norm == second_norm:
                return parts[0]

            if first_norm in second_norm or second_norm in first_norm:
                return parts[0]

    repeated = re.match(
        r"^(observe|regarde|analyse|analyser)\s+(.+?)\s+\1\s+\2$",
        _nova_ascii_lower(raw),
        flags=re.IGNORECASE
    )

    if repeated:
        return repeated.group(1) + " " + repeated.group(2)

    return raw


def _nova_is_negative_app_correction(command):
    """Détecte une correction utilisateur : pas Chrome, pas Terminal, pas navigateur."""
    lowered = _nova_ascii_lower(command)

    negative_markers = [
        "pas chrome",
        "pas le chrome",
        "pas navigateur",
        "pas le navigateur",
        "pas onglet",
        "pas l onglet",
        "pas page",
        "pas terminal",
        "pas terminale",
        "pas le terminal",
    ]

    return any(marker in lowered for marker in negative_markers)


def _nova_known_web_target(value):
    """Indique si une cible est clairement web et peut aller vers Chrome."""
    lowered = _nova_ascii_lower(value)

    if not lowered:
        return False

    web_targets = {
        "youtube",
        "google",
        "chatgpt",
        "chat gpt",
        "github",
        "drive",
        "google drive",
        "gmail",
        "colab",
        "wordpress",
        "openai",
        "runpod",
        "shopformfrance",
        "meteo",
        "météo",
    }

    if lowered in web_targets:
        return True

    if lowered.startswith(("http://", "https://")):
        return True

    if "." in lowered and " " not in lowered:
        return True

    return False


def _nova_app_aliases():
    return {
        "note": "Notes",
        "notes": "Notes",
        "notte": "Notes",
        "nottes": "Notes",
        "notre": "Notes",
        "notres": "Notes",
        "nôtre": "Notes",
        "bloc note": "Notes",
        "bloc notes": "Notes",

        "vlc": "VLC",
        "lecteur vlc": "VLC",

        "code": "Visual Studio Code",
        "vscode": "Visual Studio Code",
        "vs code": "Visual Studio Code",
        "visual studio code": "Visual Studio Code",

        "mail": "Mail",
        "mails": "Mail",
        "email": "Mail",
        "emails": "Mail",

        "finder": "Finder",
        "findeur": "Finder",

        "terminal": "Terminal",
        "terminale": "Terminal",

        "chrome": "Google Chrome",
        "google chrome": "Google Chrome",
    }


def _nova_resolve_app_candidate(candidate):
    """Résout une cible vocale vers une application installée."""
    import re
    from difflib import get_close_matches

    raw = str(candidate or "").strip(" \t\n\r,;:.!?")
    raw = re.sub(r"\.app$", "", raw, flags=re.IGNORECASE).strip()

    if not raw:
        return ""

    lowered = _nova_ascii_lower(raw)

    # Coupe les corrections/insultes après la vraie cible.
    lowered = re.split(
        r"\s+(?:pas|non|tu|qu est|qu est ce|quest ce|a la fin|à la fin)\b",
        lowered,
        maxsplit=1
    )[0].strip()

    if not lowered:
        return ""

    aliases = _nova_app_aliases()

    if lowered in aliases:
        return aliases[lowered]

    if _nova_known_web_target(lowered):
        return ""

    try:
        from tools.app_discovery_tools import list_installed_apps
        apps = list_installed_apps()
    except Exception:
        apps = []

    if not apps:
        return aliases.get(lowered, "")

    exact = [
        app for app in apps
        if _nova_ascii_lower(app) == lowered
    ]

    if exact:
        return exact[0]

    contains = [
        app for app in apps
        if lowered and lowered in _nova_ascii_lower(app)
    ]

    if contains:
        return sorted(contains, key=len)[0]

    alias_keys = list(aliases.keys())
    alias_match = get_close_matches(lowered, alias_keys, n=1, cutoff=0.58)

    if alias_match:
        return aliases[alias_match[0]]

    app_lookup = {
        _nova_ascii_lower(app): app
        for app in apps
    }

    close = get_close_matches(lowered, list(app_lookup.keys()), n=1, cutoff=0.62)

    if close:
        return app_lookup[close[0]]

    return ""


def _nova_extract_app_candidate_from_command(command):
    """Extrait une cible application depuis une commande vocale."""
    import re

    raw = _nova_collapse_repeated_voice_command(command)

    if not raw:
        return ""

    patterns = [
        r"^(?:ouvre|ouvrir|lance|démarre|demarre)\s+(?:l['’]?\s*)?(?:application|app)\s+(.+)$",
        r"^(?:ouvre|ouvrir|lance|démarre|demarre)\s+(.+?\.app)$",
        r"^(?:ouvre|ouvrir|lance|démarre|demarre)\s+(.+)$",
        r"^(?:observe|regarde|analyse|analyser)\s+(?:l['’]?\s*)?(?:application|app)\s+(.+)$",
        r"^(?:observe|regarde|analyse|analyser)\s+(.+)$",
    ]

    for pattern in patterns:
        match = re.search(pattern, raw, flags=re.IGNORECASE)

        if not match:
            continue

        candidate = str(match.group(1) or "").strip(" \t\n\r,;:.!?")

        candidate = re.sub(
            r"\s+(?:et|puis|ensuite)\s+.*$",
            "",
            candidate,
            flags=re.IGNORECASE
        ).strip(" \t\n\r,;:.!?")

        candidate = re.split(
            r"\s+\bpas\b|,\s*tu\b|!\s*qu|[?]",
            candidate,
            maxsplit=1,
            flags=re.IGNORECASE
        )[0].strip(" \t\n\r,;:.!?")

        ignored = {
            "active",
            "actif",
            "ouverte",
            "ouvert",
            "l'application active",
            "l’application active",
            "application active",
            "l'application ouverte",
            "l’application ouverte",
            "application ouverte",
            "la fenêtre active",
            "la fenetre active",
            "fenêtre active",
            "fenetre active",
        }

        if _nova_ascii_lower(candidate) in {_nova_ascii_lower(x) for x in ignored}:
            return ""

        return candidate

    return ""


def _nova_resolve_app_name_from_command(command):
    candidate = _nova_extract_app_candidate_from_command(command)

    if not candidate:
        return ""

    return _nova_resolve_app_candidate(candidate)

def normalize_observe_target_tab_goal_plan(command):
    """Observe un onglet/page/site uniquement si la cible est clairement web."""
    import re

    raw = _nova_collapse_repeated_voice_command(command)
    lowered = _nova_ascii_lower(raw)

    if not raw:
        return None

    if _nova_is_negative_app_correction(raw):
        return None

    app_name = _nova_resolve_app_name_from_command(raw)

    if app_name and app_name != "Google Chrome":
        return None

    active_terms = {
        "observe",
        "regarde",
        "observe la page",
        "regarde la page",
        "observe l onglet actif",
        "regarde l onglet actif",
        "observe onglet actif",
        "observe la page active",
        "observe la session",
        "observe session",
    }

    if lowered in active_terms:
        return None

    explicit_web = False
    target = ""

    explicit_patterns = [
        r"^(?:observe|regarde|analyse|analyser)\s+(?:l['’]?\s*)?(?:onglet|page|site)\s+(.+)$",
        r"^(?:va\s+sur|bascule\s+sur|retourne\s+sur|ouvre|active|passe\s+sur|sélectionne|selectionne)\s+(?:l['’]?\s*)?(?:onglet|page|site)\s*(.+?)\s+(?:et\s+)?(?:observe|regarde|analyse|analyser)$",
    ]

    for pattern in explicit_patterns:
        match = re.search(pattern, raw, flags=re.IGNORECASE)

        if match:
            explicit_web = True
            target = str(match.group(1) or "").strip(" .,!?:;")
            break

    if not target:
        bare_match = re.search(
            r"^(?:observe|regarde|analyse|analyser)\s+(.+)$",
            raw,
            flags=re.IGNORECASE
        )

        if bare_match:
            candidate = str(bare_match.group(1) or "").strip(" .,!?:;")

            # Sans mot page/onglet/site, on n'autorise Chrome que pour des cibles web connues.
            if _nova_known_web_target(candidate):
                target = candidate
                explicit_web = True

    target = re.sub(
        r"\s+(?:et\s+)?(?:observe|regarde|analyse|analyser)\s*$",
        "",
        target,
        flags=re.IGNORECASE
    ).strip(" .,!?:;")

    if not target or not explicit_web:
        return None

    target_lower = _nova_ascii_lower(target)

    ignored_targets = {
        "actif",
        "active",
        "la page active",
        "page active",
        "onglet actif",
        "l onglet actif",
        "anglais actif",
        "l anglais actif",
        "application active",
        "app active",
        "fenetre active",
        "fenêtre active",
        "ce que tu vois",
        "la session",
        "session",
    }

    if target_lower in ignored_targets:
        return None

    if _nova_resolve_app_candidate(target) and not _nova_known_web_target(target):
        return None

    return {
        "goal": raw,
        "steps": [
            {
                "action": "chrome_focus_or_open_target_and_observe",
                "target": target,
                "text": target,
                "url": "",
                "command": "",
                "limit": 80
            }
        ],
        "auto_normalized": "observe_target_tab_web_only_v1"
    }


def normalize_navigation_observe_goal_plan(command):
    """Observe sans cliquer selon une grammaire propre.

    Contrat :
    - observe                         => contexte actif réel
    - observe l'application active    => application/fenêtre macOS active
    - observe Terminal/Finder/VSCode  => application ciblée
    - observe l'onglet actif          => onglet Chrome actif
    - observe la page active          => page Chrome active
    - observe la session              => session web NOVA mémorisée
    """
    import re

    raw = str(command or "").strip()

    # Sécurité : retire le wake word si la commande arrive encore avec "Nova".
    # Utile pour les tests directs moteur et pour les transcriptions vocales imparfaitement nettoyées.
    raw = re.sub(
        r"^\s*(nova|nouva|nava|no\s+va)\b[\s,;:.!?-]*",
        "",
        raw,
        flags=re.IGNORECASE
    ).strip()

    lowered = raw.lower().strip(" .,!?:;")

    if not raw:
        return None

    bare_patterns = [
        r"^(observe|regarde)$",
        r"^(liste ce que tu vois|affiche ce que tu vois|montre ce que tu vois)$",
        r"^(qu['’]?est ce que tu vois|qu['’]?est-ce que tu vois)$",
    ]

    web_patterns = [
        r"^(?:affiche|liste|montre)\s+(?:les\s+)?(?:liens|choix|actions).*$",
        r"^(observe|regarde|analyse|analyser)\s+(?:la\s+)?(?:page|onglet|anglais)\s+(?:actif|active)$",
        r"^(observe|regarde|analyse|analyser)\s+l['’]?(?:onglet|anglais)\s+actif$",
        r"^(observe|regarde|analyse|analyser)\s+(?:chrome|le navigateur|navigateur)$",

        # Formes vocales naturelles :
        # "observe Chrome sur l'onglet actif"
        # "regarde Chrome sur onglet actif"
        # "analyse Chrome sur la page active"
        r"^(observe|regarde|analyse|analyser)\s+(?:chrome|le\s+navigateur|navigateur)\s+(?:sur|de|du|dans)\s+(?:(?:l['’]?|la|le)\s*)?(?:onglet|page|navigateur)\s+(?:actif|active)$",

        r"^(liste les choix|affiche la liste|montre les choix)$",
    ]

    session_patterns = [
        r"^(observe la session|observe session|regarde la session)$",
        r"^(continue la session|reprends la session|reprend la session)$",
        r"^(continue la navigation|reprends la navigation|reprend la navigation)$",
    ]

    app_patterns = [
        r"^(observe|regarde|analyse|analyser)\s+l['’]?application\s+(?:active|actif)$",
        r"^(observe|regarde|analyse|analyser)\s+(?:l['’]?app|app|application)\s+(?:active|actif)$",
        r"^(observe|regarde|analyse|analyser)\s+(?:la\s+)?(?:fenêtre|fenetre)\s+(?:active|actif)$",
        r"^(observe|regarde|analyse|analyser)\s+(?:finder|terminal|vscode|vs code|visual studio code)$",
    ]

    is_bare = any(re.search(pattern, lowered, flags=re.IGNORECASE) for pattern in bare_patterns)
    is_web = any(re.search(pattern, lowered, flags=re.IGNORECASE) for pattern in web_patterns)
    is_session = any(re.search(pattern, lowered, flags=re.IGNORECASE) for pattern in session_patterns)
    is_app = any(re.search(pattern, lowered, flags=re.IGNORECASE) for pattern in app_patterns)

    if not is_bare and not is_web and not is_session and not is_app:
        return None

    if is_session:
        step = {
            "action": "chrome_list_visible_ui_choices",
            "context": raw,
            "url": "",
            "command": "",
            "limit": 80,
            "session_guard": True
        }
        auto = "navigation_observe_session_web_v2"

    elif is_web:
        step = {
            "action": "chrome_list_visible_ui_choices",
            "context": raw,
            "url": "",
            "command": "",
            "limit": 80,
            "session_guard": False
        }
        auto = "navigation_observe_chrome_active_v2"

    else:
        step = {
            "action": "observe_active_context",
            "context": raw,
            "url": "",
            "command": "",
            "limit": 80,
            "session_guard": False
        }
        auto = "navigation_observe_app_or_active_context_v2"

    return {
        "goal": raw,
        "steps": [step],
        "auto_normalized": auto
    }

def normalize_app_ui_observe_goal_plan(command):
    """Observe une application macOS via l'accessibilité universelle avant Chrome."""
    import re

    raw = _nova_collapse_repeated_voice_command(command)
    lowered = _nova_ascii_lower(raw)

    if not raw:
        return None

    app_name = _nova_resolve_app_name_from_command(raw)
    negative_app_correction = _nova_is_negative_app_correction(raw)

    generic_app_patterns = [
        r"^(observe|regarde|analyse|analyser)\s+l['’]?application\s+(?:active|ouverte|actif|ouvert)$",
        r"^(observe|regarde|analyse|analyser)\s+(?:l['’]?app|app|application)\s+(?:active|ouverte|actif|ouvert)$",
        r"^(observe|regarde|analyse|analyser)\s+(?:la\s+)?(?:fenêtre|fenetre)\s+(?:active|ouverte|actif|ouvert)$",
        r"^(lis|lire|lis-moi|lis moi|analyse|résume|resume)\s+(?:le\s+)?contenu\s+de\s+l['’]?application.*$",
    ]

    is_generic_app = any(
        re.search(pattern, lowered, flags=re.IGNORECASE)
        for pattern in generic_app_patterns
    )

    if not app_name and not is_generic_app and not negative_app_correction:
        return None

    if app_name == "Google Chrome" and not negative_app_correction:
        return None

    steps = []

    if app_name:
        steps.append({
            "action": "open_app",
            "app_name": app_name,
            "text": app_name,
            "url": "",
            "command": ""
        })

    steps.append({
        "action": "app_list_visible_ui_choices",
        "context": raw,
        "url": "",
        "text": app_name,
        "command": "",
        "limit": 80
    })

    return {
        "goal": raw,
        "steps": steps,
        "auto_normalized": "voice_app_intent_before_chrome_v1",
        "resolved_app_name": app_name,
        "negative_app_correction": negative_app_correction
    }

def normalize_app_ui_choice_open_goal_plan(command):
    """Ouvre le choix macOS universel mémorisé : choix 1, choix un, le premier."""
    import json
    from pathlib import Path

    raw = str(command or "").strip()

    if not raw:
        return None

    try:
        selected = _nova_voice_choice_text_to_index(raw)
    except Exception:
        selected = None

    if selected is None or selected < 1:
        return None

    root = Path(__file__).resolve().parents[1]
    app_path = root / "memory" / "app_ui_choices.json"
    chrome_path = root / "memory" / "ui_choices.json"

    if not app_path.exists():
        return None

    try:
        app_data = json.loads(app_path.read_text(encoding="utf-8"))
    except Exception:
        return None

    if not isinstance(app_data, dict) or not isinstance(app_data.get("choices"), list) or not app_data.get("choices"):
        return None

    try:
        if chrome_path.exists() and chrome_path.stat().st_mtime > app_path.stat().st_mtime:
            return None
    except Exception:
        pass

    return {
        "goal": raw,
        "steps": [
            {
                "action": "app_open_ui_choice_and_observe",
                "index": selected,
                "text": str(selected),
                "target_app": str(app_data.get("target_app", "") or app_data.get("requested_app", "") or app_data.get("app_name", "") or ""),
                "app_name": str(app_data.get("app_name", "") or ""),
                "url": "",
                "command": "",
                "limit": 80
            }
        ],
        "auto_normalized": "app_ui_choice_open_v1"
    }


def normalize_navigation_scroll_goal_plan(command):
    """Fait défiler le contexte web actif puis observe à nouveau."""
    import re

    raw = str(command or "").strip()
    lowered = raw.lower().strip(" .,!?:;")

    if not raw:
        return None

    down_patterns = [
        r"^(descends|descend|scroll|scrolle|scroll down)$",
        r"^(montre plus|affiche plus|voir plus|plus bas|va plus bas)$",
        r"^(continue vers le bas|page suivante|descends la page)$",
    ]

    up_patterns = [
        r"^(remonte|monte|scroll up|plus haut|va plus haut)$",
        r"^(remonte la page|page précédente verticale|page precedente verticale)$",
    ]

    top_patterns = [
        r"^(haut de page|début de page|debut de page|tout en haut)$",
    ]

    bottom_patterns = [
        r"^(bas de page|fin de page|tout en bas)$",
    ]

    direction = ""

    if any(re.search(pattern, lowered, flags=re.IGNORECASE) for pattern in down_patterns):
        direction = "down"
    elif any(re.search(pattern, lowered, flags=re.IGNORECASE) for pattern in up_patterns):
        direction = "up"
    elif any(re.search(pattern, lowered, flags=re.IGNORECASE) for pattern in top_patterns):
        direction = "top"
    elif any(re.search(pattern, lowered, flags=re.IGNORECASE) for pattern in bottom_patterns):
        direction = "bottom"
    else:
        return None

    return {
        "goal": raw,
        "steps": [
            {
                "action": "chrome_scroll_and_observe",
                "direction": direction,
                "pixels": 1000,
                "limit": 80,
                "text": "",
                "url": "",
                "command": ""
            }
        ],
        "auto_normalized": "navigation_scroll_observe_v1"
    }

def normalize_chrome_scroll_goal_plan(command):
    """Alias de compatibilité : l'ancien nom redirige vers le normalizer réel."""
    return normalize_navigation_scroll_goal_plan(command)


def normalize_navigation_back_goal_plan(command):
    """Retour en arrière dans le contexte de navigation courant."""
    import re

    raw = str(command or "").strip()
    lowered = raw.lower().strip(" .,!?:;")

    if not raw:
        return None

    patterns = [
        r"^(retour|retour arrière|retour arriere)$",
        r"^(reviens en arrière|reviens en arriere)$",
        r"^(page précédente|page precedente|précédent|precedent)$",
    ]

    if not any(re.search(pattern, lowered, flags=re.IGNORECASE) for pattern in patterns):
        return None

    return {
        "goal": raw,
        "steps": [
            {
                "action": "chrome_navigation_back",
                "text": "",
                "url": "",
                "command": "",
                "limit": 80
            }
        ],
        "auto_normalized": "navigation_back_v1"
    }


def normalize_navigation_home_goal_plan(command):
    """Retour à l'accueil du contexte courant."""
    import re

    raw = str(command or "").strip()
    lowered = raw.lower().strip(" .,!?:;")

    if not raw:
        return None

    patterns = [
        r"^(accueil|retour accueil|retour à l['’]?accueil|retour a l['’]?accueil)$",
        r"^(reviens à l['’]?accueil|reviens a l['’]?accueil)$",
        r"^(début|debut|retour au début|retour au debut)$",
        r"^(racine|mon drive|accueil drive)$",
    ]

    if not any(re.search(pattern, lowered, flags=re.IGNORECASE) for pattern in patterns):
        return None

    return {
        "goal": raw,
        "steps": [
            {
                "action": "chrome_navigation_home",
                "text": "",
                "url": "",
                "command": "",
                "limit": 80
            }
        ],
        "auto_normalized": "navigation_home_v1"
    }



def _nova_voice_choice_text_to_index(value):
    """Parseur vocal universel de choix numérotés.

    Supporte :
    - chiffres : 1, 7, 24, 99
    - français : un, vingt-quatre, quatre-vingt-dix-neuf
    - français ordinal : premier, deuxième, vingt quatrième
    - anglais : one, twenty four, ninety nine
    - anglais ordinal : first, second, twenty fourth
    - formes vocales : choix, option, numéro, number, choice, x7, x 7.
    """
    import re
    import unicodedata

    raw = str(value or "").strip()

    if not raw:
        return None

    normalized = raw.replace("n°", " numero ").replace("N°", " numero ")
    normalized = normalized.replace("°", " ")
    normalized = normalized.replace("-", " ")
    normalized = normalized.replace("_", " ")
    normalized = normalized.replace("’", "'")

    normalized = unicodedata.normalize("NFD", normalized)
    normalized = "".join(
        ch for ch in normalized
        if unicodedata.category(ch) != "Mn"
    )

    normalized = normalized.lower()
    normalized = re.sub(r"([a-z])(\d)", r"\1 \2", normalized)
    normalized = re.sub(r"(\d)([a-z])", r"\1 \2", normalized)
    normalized = re.sub(r"[^a-z0-9']+", " ", normalized)
    normalized = re.sub(r"\s+", " ", normalized).strip()

    if not normalized:
        return None

    # Retire progressivement les préfixes de commande, déterminants et marqueurs de choix.
    prefix_patterns = [
        r"^(?:ouvre|ouvrir|choisis|choisir|selectionne|selectionner|selectionnes|sélectionne|sélectionner|prends|prendre|va|vas|aller|go|open|choose|select|pick|take|click|clique)\s+",
        r"^(?:sur|au|a|à|the|le|la|les|l')\s+",
        r"^(?:choix|option|numero|num|n|number|choice|item|resultat|résultat|result)\s+",
        r"^x\s+",
    ]

    changed = True
    while changed and normalized:
        changed = False
        for pattern in prefix_patterns:
            new_value = re.sub(pattern, "", normalized, flags=re.IGNORECASE).strip()
            if new_value != normalized:
                normalized = new_value
                changed = True

    if not normalized:
        return None

    if re.fullmatch(r"\d{1,3}", normalized):
        try:
            number = int(normalized)
            if 0 <= number <= 99:
                return number
            return None
        except Exception:
            return None

    words = normalized.split()

    fr_alias = {
        "zero": "zero",
        "zeroth": "zero",

        "un": "un",
        "une": "un",
        "premier": "un",
        "premiere": "un",
        "1er": "un",
        "1ere": "un",

        "deux": "deux",
        "deuxieme": "deux",
        "second": "deux",
        "seconde": "deux",

        "trois": "trois",
        "troisieme": "trois",

        "quatre": "quatre",
        "quatrieme": "quatre",

        "cinq": "cinq",
        "cinquieme": "cinq",

        "six": "six",
        "sixieme": "six",

        "sept": "sept",
        "septieme": "sept",

        "huit": "huit",
        "huitieme": "huit",

        "neuf": "neuf",
        "neuvieme": "neuf",

        "dix": "dix",
        "dixieme": "dix",

        "onze": "onze",
        "onzieme": "onze",

        "douze": "douze",
        "douzieme": "douze",

        "treize": "treize",
        "treizieme": "treize",

        "quatorze": "quatorze",
        "quatorzieme": "quatorze",

        "quinze": "quinze",
        "quinzieme": "quinze",

        "seize": "seize",
        "seizieme": "seize",

        "vingt": "vingt",
        "vingts": "vingt",
        "vingtieme": "vingt",

        "trente": "trente",
        "trentieme": "trente",

        "quarante": "quarante",
        "quarantieme": "quarante",

        "cinquante": "cinquante",
        "cinquantieme": "cinquante",

        "soixante": "soixante",
        "soixantieme": "soixante",
    }

    fr_units = {
        "zero": 0,
        "un": 1,
        "deux": 2,
        "trois": 3,
        "quatre": 4,
        "cinq": 5,
        "six": 6,
        "sept": 7,
        "huit": 8,
        "neuf": 9,
    }

    fr_under_17 = {
        **fr_units,
        "dix": 10,
        "onze": 11,
        "douze": 12,
        "treize": 13,
        "quatorze": 14,
        "quinze": 15,
        "seize": 16,
    }

    fr_tens = {
        "vingt": 20,
        "trente": 30,
        "quarante": 40,
        "cinquante": 50,
        "soixante": 60,
    }

    def normalize_fr_tokens(tokens):
        output = []
        for token in tokens:
            if token in ("et", "eme", "ieme"):
                continue
            output.append(fr_alias.get(token, token))
        return output

    def parse_fr_under_20(tokens):
        tokens = normalize_fr_tokens(tokens)

        if not tokens:
            return None

        if len(tokens) == 1 and tokens[0] in fr_under_17:
            return fr_under_17[tokens[0]]

        if len(tokens) == 2 and tokens[0] == "dix" and tokens[1] in fr_units:
            value = 10 + fr_units[tokens[1]]
            if 17 <= value <= 19:
                return value

        return None

    def parse_fr(tokens):
        tokens = normalize_fr_tokens(tokens)

        if not tokens:
            return None

        direct = parse_fr_under_20(tokens)
        if direct is not None:
            return direct

        # 20, 30, 40, 50, 60 + unité
        if tokens[0] in fr_tens:
            base = fr_tens[tokens[0]]
            rest = tokens[1:]

            if not rest:
                return base

            unit = parse_fr_under_20(rest)

            if unit is not None:
                value = base + unit

                if 0 <= value <= 99:
                    return value

        # 70-79 : soixante dix, soixante onze, etc.
        if tokens[0] == "soixante":
            rest = tokens[1:]
            unit = parse_fr_under_20(rest)

            if unit is not None:
                value = 60 + unit

                if 70 <= value <= 79:
                    return value

        # 80-99 : quatre vingt, quatre vingt dix neuf, etc.
        if len(tokens) >= 2 and tokens[0] == "quatre" and tokens[1] == "vingt":
            rest = tokens[2:]

            if not rest:
                return 80

            unit = parse_fr_under_20(rest)

            if unit is not None:
                value = 80 + unit

                if 81 <= value <= 99:
                    return value

        return None

    en_alias = {
        "zero": "zero",
        "zeroth": "zero",

        "one": "one",
        "first": "one",

        "two": "two",
        "second": "two",

        "three": "three",
        "third": "three",

        "four": "four",
        "fourth": "four",

        "five": "five",
        "fifth": "five",

        "six": "six",
        "sixth": "six",

        "seven": "seven",
        "seventh": "seven",

        "eight": "eight",
        "eighth": "eight",

        "nine": "nine",
        "ninth": "nine",

        "ten": "ten",
        "tenth": "ten",

        "eleven": "eleven",
        "eleventh": "eleven",

        "twelve": "twelve",
        "twelfth": "twelve",

        "thirteen": "thirteen",
        "thirteenth": "thirteen",

        "fourteen": "fourteen",
        "fourteenth": "fourteen",

        "fifteen": "fifteen",
        "fifteenth": "fifteen",

        "sixteen": "sixteen",
        "sixteenth": "sixteen",

        "seventeen": "seventeen",
        "seventeenth": "seventeen",

        "eighteen": "eighteen",
        "eighteenth": "eighteen",

        "nineteen": "nineteen",
        "nineteenth": "nineteen",

        "twenty": "twenty",
        "twentieth": "twenty",

        "thirty": "thirty",
        "thirtieth": "thirty",

        "forty": "forty",
        "fourty": "forty",
        "fortieth": "forty",

        "fifty": "fifty",
        "fiftieth": "fifty",

        "sixty": "sixty",
        "sixtieth": "sixty",

        "seventy": "seventy",
        "seventieth": "seventy",

        "eighty": "eighty",
        "eightieth": "eighty",

        "ninety": "ninety",
        "ninetieth": "ninety",
    }

    en_under_20 = {
        "zero": 0,
        "one": 1,
        "two": 2,
        "three": 3,
        "four": 4,
        "five": 5,
        "six": 6,
        "seven": 7,
        "eight": 8,
        "nine": 9,
        "ten": 10,
        "eleven": 11,
        "twelve": 12,
        "thirteen": 13,
        "fourteen": 14,
        "fifteen": 15,
        "sixteen": 16,
        "seventeen": 17,
        "eighteen": 18,
        "nineteen": 19,
    }

    en_tens = {
        "twenty": 20,
        "thirty": 30,
        "forty": 40,
        "fifty": 50,
        "sixty": 60,
        "seventy": 70,
        "eighty": 80,
        "ninety": 90,
    }

    def normalize_en_tokens(tokens):
        output = []
        for token in tokens:
            if token in ("and", "the"):
                continue
            output.append(en_alias.get(token, token))
        return output

    def parse_en(tokens):
        tokens = normalize_en_tokens(tokens)

        if not tokens:
            return None

        if len(tokens) == 1:
            token = tokens[0]

            if token in en_under_20:
                return en_under_20[token]

            if token in en_tens:
                return en_tens[token]

        if tokens[0] in en_tens:
            base = en_tens[tokens[0]]
            rest = tokens[1:]

            if not rest:
                return base

            if len(rest) == 1 and rest[0] in en_under_20 and 1 <= en_under_20[rest[0]] <= 9:
                return base + en_under_20[rest[0]]

        return None

    for parser in (parse_fr, parse_en):
        parsed = parser(words)

        if parsed is not None and 0 <= parsed <= 99:
            return parsed

    return None


def normalize_ui_choice_open_goal_plan(command):
    """Ouvre le choix UI générique mémorisé : choix 1, choix un, le premier."""
    import re

    raw = str(command or "").strip()
    lowered = raw.lower().strip(" .,!?:;")

    if not raw:
        return None

    if not _nova_has_saved_ui_choices():
        return None

    selected = _nova_voice_choice_text_to_index(raw)

    if selected is None:
        return None

    if selected < 1:
        return None

    return {
        "goal": raw,
        "steps": [
            {
                "action": "chrome_open_ui_choice_and_observe",
                "index": selected,
                "text": str(selected),
                "url": "",
                "command": ""
            }
        ],
        "auto_normalized": "ui_choice_open_v1"
    }


def normalize_ui_choice_list_goal_plan(command):
    """Transforme les clics/ouverures UI ambiguës en liste de choix numérotée."""
    import re

    raw = str(command or "").strip()
    lowered = raw.lower().strip(" .,!?:;")

    if not raw:
        return None

    if "youtube" in lowered or "météo" in lowered or "meteo" in lowered:
        return None

    if re.search(r"\b(application|app)\b|\.app\b", lowered, flags=re.IGNORECASE):
        return None

    target = ""

    patterns = [
        r"(?:^|,\s*)(?:clique\s+sur|clique|clic\s+sur|appuie\s+sur)\s+(.+)$",
        r"(?:^|,\s*)(?:ouvre|ouvrir|sélectionne|selectionne)\s+(.+?)\s+(?:dans|sur)\s+(.+)$",
        r"^dans\s+.+?,\s*(?:clique\s+sur|clique|ouvre|sélectionne|selectionne)\s+(.+)$",
    ]

    for pattern in patterns:
        match = re.search(pattern, raw, flags=re.IGNORECASE)

        if match:
            target = match.group(1).strip()
            break

    if not target:
        return None

    target = re.sub(r"\s+(?:dans|sur)\s+(?:chrome|la page|le site|drive|google drive|mon drive|l'onglet.+)$", "", target, flags=re.IGNORECASE)
    target = target.replace(",", " ")
    target = re.sub(r"\s+", " ", target).strip(" \t\n\r\"'«».,;:!?")

    if len(target) < 2:
        return None

    return {
        "goal": raw,
        "steps": [
            {
                "action": "chrome_list_ui_choices",
                "text": target,
                "context": raw,
                "url": "",
                "command": "",
                "limit": 8
            }
        ],
        "auto_normalized": "ui_choice_list_v1",
        "requires_user_choice": True
    }


def normalize_youtube_choice_goal_plan(command):
    """Ouvre le choix YouTube numéroté : choisis 1, ouvre le 2, lance la troisième."""
    import re
    import json
    from pathlib import Path

    raw = str(command or "").strip()
    lowered = raw.lower().strip(" .,!?:;")

    if not raw:
        return None

    # Priorité à la couche UI universelle si une liste UI est active.
    # Évite que "le un" ou "un" ouvre une ancienne vidéo YouTube mémorisée.
    try:
        if _nova_has_saved_ui_choices() and _nova_voice_choice_text_to_index(raw) is not None:
            return None
    except Exception:
        pass

    application_context_patterns = [
        r"\bapplication\b",
        r"\bapp\b",
        r"\.app\b",
        r"\badobe\b",
        r"\bpremiere\s+pro\b",
        r"\bvscode\b",
        r"\bvs\s*code\b",
        r"\bvisual\s+studio\s+code\b",
        r"\bfilezilla\b",
        r"\bvlc\b",
    ]

    if any(re.search(pattern, lowered, flags=re.IGNORECASE) for pattern in application_context_patterns):
        return None

    # Important :
    # on intercepte toujours un choix numéroté.
    # Si aucune liste YouTube n'existe encore, chrome_open_youtube_choice()
    # retournera YOUTUBE_CHOICE_NO_SAVED_CHOICES au lieu de laisser le planner dériver.
    number_words = {
        "premier": 1,
        "première": 1,
        "premiere": 1,
        "un": 1,
        "une": 1,
        "deux": 2,
        "deuxième": 2,
        "deuxieme": 2,
        "second": 2,
        "seconde": 2,
        "trois": 3,
        "troisième": 3,
        "troisieme": 3,
        "quatre": 4,
        "quatrième": 4,
        "quatrieme": 4,
        "cinq": 5,
        "cinquième": 5,
        "cinquieme": 5,
        "six": 6,
        "sixième": 6,
        "sixieme": 6,
    }

    selected = None

    choice_triggers = [
        "choisis",
        "choisi",
        "ouvre",
        "lance",
        "clique",
        "prends",
        "sélectionne",
        "selectionne",
        "fais-y",
        "fais y",
        "fais",
        "vas-y",
        "vas y",
        "mets",
        "met",
    ]

    trigger_pattern = (
        r"(?:choisis|choisi|ouvre|lance|clique|prends|sélectionne|selectionne|"
        r"fais-y|fais\s+y|fais|vas-y|vas\s+y|mets|met)"
    )

    has_choice_trigger = any(trigger in lowered for trigger in choice_triggers)

    def has_saved_youtube_choices():
        try:
            choices_path = Path(__file__).resolve().parents[1] / "memory" / "youtube_choices.json"

            if not choices_path.exists():
                return False

            data = json.loads(choices_path.read_text(encoding="utf-8"))

            return (
                isinstance(data, dict)
                and isinstance(data.get("choices"), list)
                and len(data.get("choices")) > 0
            )
        except Exception:
            return False

    numeric_match = re.search(
        r"\b" + trigger_pattern + r"\b\s*(?:sur\s+)?(?:le|la|num[eé]ro|n°)?\s*(\d+)\b",
        lowered
    )

    if numeric_match:
        selected = int(numeric_match.group(1))

    if selected is None:
        bare_numeric_match = re.fullmatch(
            r"(?:le|la|num[eé]ro|n°)?\s*(\d+)",
            lowered
        )

        if bare_numeric_match and has_saved_youtube_choices():
            selected = int(bare_numeric_match.group(1))

    if selected is None:
        saved_choices_available = has_saved_youtube_choices()

        for word, value in number_words.items():
            if re.search(r"\b" + re.escape(word) + r"\b", lowered):
                bare_word_choice = re.fullmatch(
                    r"(?:le|la|num[eé]ro|n°)?\s*" + re.escape(word),
                    lowered
                )

                if has_choice_trigger or (bare_word_choice and saved_choices_available):
                    selected = value
                    break

    if selected is None:
        return None

    return {
        "goal": raw,
        "steps": [
            {
                "action": "chrome_open_youtube_choice",
                "index": selected,
                "text": str(selected),
                "url": "",
                "command": ""
            }
        ],
        "auto_normalized": "youtube_choice_open_v1"
    }


def normalize_youtube_click_followup_goal_plan(command):
    """Si l'utilisateur dit 'clique dessus' après une recherche YouTube, rejouer la recherche YouTube."""
    import re

    raw = str(command or "").strip()
    lowered = raw.lower().strip(" .,!?:;")

    if not raw:
        return None

    ctx = load_youtube_context()
    last_query = str(ctx.get("last_search_query", "") or "").strip()

    if not last_query:
        return None

    followup_patterns = [
        r"^mais clique dessus$",
        r"^clique dessus$",
        r"^clique sur le clip$",
        r"^clique sur la vidéo$",
        r"^clique sur la video$",
        r"^lance le clip$",
        r"^lance la vidéo$",
        r"^lance la video$",
        r"^ouvre le clip$",
        r"^ouvre la vidéo$",
        r"^ouvre la video$",
        r"pourquoi.*tu cliques pas",
        r"clique.*nulle part",
        r"rien.*se lance",
    ]

    if not any(re.search(pattern, lowered) for pattern in followup_patterns):
        return None

    retry_plan = build_youtube_retry_plan_from_context(raw)

    if retry_plan:
        retry_plan["auto_normalized"] = "youtube_click_followup_replay_v1"
        return retry_plan

    return None


def _nova_direct_voice_answer_plan(raw, answer, tag="direct_voice_answer_v1"):
    """Crée un plan vocal direct sans passer par Chrome."""
    import shlex

    clean_answer = str(answer or "").strip()

    return {
        "goal": str(raw or "").strip(),
        "steps": [
            {
                "action": "run_shell",
                "command": "printf '%s\\n' " + shlex.quote(clean_answer),
                "text": "",
                "url": "",
                "voice_result": True,
                "voice_direct": True
            }
        ],
        "auto_normalized": tag
    }


def normalize_local_conversation_goal_plan(command):
    """Répond directement aux phrases conversationnelles qui ne doivent pas piloter Chrome."""
    import re

    raw = str(command or "").strip()
    lowered = raw.lower().strip(" .,!?:;")

    if not raw:
        return None

    memory_write_patterns = [
        r"écris.*dans ta mémoire",
        r"ecris.*dans ta mémoire",
        r"écris.*dans la mémoire",
        r"ecris.*dans la mémoire",
        r"enregistre.*dans ta mémoire",
        r"enregistre.*dans la mémoire",
        r"mémorise.*erreur",
        r"memorise.*erreur",
        r"enregistre.*erreur",
        r"où sont les erreurs",
        r"ou sont les erreurs",
        r"ne pas les reproduire",
        r"ne plus les reproduire",
        r"cherche dans ta mémoire",
        r"va chercher dans ta mémoire",
        r"chatgpt n['’]?a rien à voir",
        r"chatgpt n['’]?a rien a voir",
    ]

    if any(re.search(pattern, lowered) for pattern in memory_write_patterns):
        remember_user_feedback_memory(
            "explicit_memory_instruction",
            raw,
            {
                "rule": "do_not_route_memory_requests_to_chatgpt",
                "preferred_action": "write_local_memory",
                "forbidden_action": "chrome_fill_chatgpt_input"
            }
        )

        return _nova_direct_voice_answer_plan(
            raw,
            "D'accord. J'écris cette correction dans ma mémoire locale : les demandes de mémoire ne doivent pas être envoyées dans ChatGPT. Je dois chercher et écrire dans mes fichiers mémoire locaux.",
            "local_memory_write_request_v1"
        )

    local_youtube_correction_patterns = [
        r"tu n['’]?as pas cliqu[ée]",
        r"tu as pas cliqu[ée]",
        r"tu n['’]?as rien cliqu[ée]",
        r"tu as rien cliqu[ée]",
        r"n['’]?as pas cliqu[ée]",
        r"pas cliqu[ée]",
        r"rien cliqu[ée]",
        r"aucun clip.*lanc",
        r"clip.*pas.*lanc",
        r"rien.*lanc",
        r"pas lanc[ée]",
        r"titre demand[ée]",
        r"titre que je t['’]?ai demand[ée]",
        r"ce n['’]?est pas le titre",
        r"c['’]?est pas le titre",
        r"pas le titre que je t['’]?ai demand[ée]",
        r"remix de dr dre",
        r"remix de doctor dre",
        r"pas celui[-\\s]?là",
        r"pas celui[-\\s]?la",
        r"pas le bon",
        r"je veux un clip long",
        r"je veux le clip long",
        r"je veux une version longue",
        r"je veux la version longue",
    ]

    if (
        any(re.search(pattern, lowered) for pattern in local_youtube_correction_patterns)
        and (
            "youtube" in lowered
            or "titre" in lowered
            or "cliqu" in lowered
            or "clip" in lowered
            or "video" in lowered
            or "vidéo" in lowered
            or "remix" in lowered
            or "dre" in lowered
            or "bon" in lowered
            or "lanc" in lowered
        )
    ):
        remember_user_feedback_memory(
            "youtube_wrong_selection",
            raw,
            {
                "rule": "reject_shorts_prefer_watch_verify_launch",
                "forbidden": ["/shorts/", "Guide", "Afficher les commentaires"],
                "preferred": ["/watch?v=", "video_longue", "titre_exact"]
            }
        )

        retry_plan = build_youtube_retry_plan_from_context(raw)

        if retry_plan:
            retry_plan["feedback_recorded"] = True
            retry_plan = convert_youtube_autoclick_to_choice_plan(retry_plan)
            return retry_plan

        return _nova_direct_voice_answer_plan(
            raw,
            "D'accord. J'enregistre cette erreur : je dois éviter les Shorts, éviter les liens comme commentaires ou Guide, et choisir une vraie vidéo longue correspondant au titre exact. Redis-moi le titre complet ou la recherche complète.",
            "local_youtube_correction_guard_v2"
        )

    if "quelle heure fait-il" in lowered or "quelle heure fait il" in lowered:
        return _nova_direct_voice_answer_plan(
            raw,
            "Tu veux dire quelle température fait-il, ou quelle heure est-il ?",
            "local_clarification_time_weather_v1"
        )

    name_patterns = [
        r"comment tu t'appelles",
        r"comment t'appelles-tu",
        r"quel est ton nom",
        r"ton nom",
        r"tu t'appelles",
    ]

    if any(re.search(pattern, lowered) for pattern in name_patterns):
        return _nova_direct_voice_answer_plan(
            raw,
            "Je m'appelle Nova. Je suis ton agent local sur Mac.",
            "local_identity_answer_v1"
        )

    wellbeing_patterns = [
        r"tu vas bien",
        r"ça va",
        r"ca va",
        r"comment tu vas",
    ]

    if any(re.search(pattern, lowered) for pattern in wellbeing_patterns):
        return _nova_direct_voice_answer_plan(
            raw,
            "Oui, je fonctionne. Je continue à apprendre à mieux contrôler ton Mac et à corriger mes erreurs.",
            "local_wellbeing_answer_v1"
        )

    self_analysis_patterns = [
        r"peux-tu t'analyser",
        r"peux tu t'analyser",
        r"analyse-toi",
        r"analyse toi",
        r"auto-analyse",
        r"auto analyse",
    ]

    if any(re.search(pattern, lowered) for pattern in self_analysis_patterns):
        return _nova_direct_voice_answer_plan(
            raw,
            "Oui. Mon état actuel est le suivant : je sais naviguer dans Chrome, lire des pages, extraire la météo, créer et lire des projets Python, mais je dois encore progresser sur la recherche dans la page, les tableaux et le maintien du contexte.",
            "local_self_analysis_answer_v1"
        )

    learning_patterns = [
        r"apprends[-\s]?tu de tes erreurs",
        r"tu apprends de tes erreurs",
        r"as[-\s]?tu appris de tes erreurs",
        r"tu as appris de tes erreurs",
        r"est[-\s]?ce que tu as appris",
        r"est[-\s]?ce que tu apprends",
        r"mémorise[-\s]?tu tes erreurs",
        r"memorise[-\s]?tu tes erreurs",
        r"est[-\s]?ce que tu retiens",
    ]

    if any(re.search(pattern, lowered) for pattern in learning_patterns):
        return _nova_direct_voice_answer_plan(
            raw,
            "Oui, mais je dois encore renforcer cette partie. Maintenant, je peux enregistrer tes corrections dans une mémoire de feedback et les utiliser pour éviter de répéter certaines erreurs, comme choisir un Short au lieu d'un clip long sur YouTube.",
            "local_learning_answer_v1"
        )

    acknowledgement_patterns = [
        r"^ouais,?\s*c'est bon",
        r"^oui,?\s*c'est bon",
        r"^ok,?\s*c'est bon",
        r"^c'est bon$",
        r"^très bien$",
        r"^tres bien$",
        r"^enfin,?\s*c'est pas trop tôt",
        r"^enfin,?\s*c'est pas trop tot",
        r"^voilà$",
        r"^voila$",
        r"^c'est ça$",
        r"^c'est ca$",
        r"^oui c'est ça$",
        r"^oui c'est ca$",
    ]

    if any(re.search(pattern, lowered) for pattern in acknowledgement_patterns):
        return _nova_direct_voice_answer_plan(
            raw,
            "D'accord.",
            "local_acknowledgement_v2"
        )

    youtube_correction_patterns = [
        r"c'est pas celui[-\s]?là.*clip long",
        r"ce n'est pas celui[-\s]?là.*clip long",
        r"pas celui[-\s]?là.*version longue",
        r"pas celui[-\s]?la.*version longue",
        r"je veux le clip long",
        r"je veux la version longue",
    ]

    if any(re.search(pattern, lowered) for pattern in youtube_correction_patterns):
        return _nova_direct_voice_answer_plan(
            raw,
            "D'accord. Je dois éviter les Shorts et choisir une vidéo longue. Donne-moi le titre exact à rechercher ou redis la recherche complète.",
            "youtube_correction_needs_target_v1"
        )

    capability_patterns = [
        r"qu['’]?est[-\s]?ce que tu peux analyser",
        r"que peux[-\s]?tu analyser",
        r"tu peux analyser quoi",
        r"qu['’]?elle peut analyser",
        r"qu['’]?elle putut analyser",
        r"quelle peut analyser",
        r"qu[ée] peut analyser",
    ]

    if any(re.search(pattern, lowered) for pattern in capability_patterns):
        return _nova_direct_voice_answer_plan(
            raw,
            "Je peux analyser une page Chrome, une météo, un site web, le texte visible, un projet du workspace, un fichier Python et une sortie de commande. Je dois encore progresser sur les tableaux, les sections précises et la recherche dans la page active.",
            "local_capability_analysis_answer_v1"
        )

    return None


def _nova_extract_weather_date_label_from_question(command):
    """Extrait la date demandée dans une question météo."""
    import re

    raw = str(command or "").lower()

    date_patterns = [
        "après-demain",
        "apres-demain",
        "demain",
        "aujourd'hui",
        "aujourdhui",
        "maintenant",
        "ce matin",
        "cet après-midi",
        "cet apres-midi",
        "ce soir",
        "cette nuit",
        "lundi",
        "mardi",
        "mercredi",
        "jeudi",
        "vendredi",
        "samedi",
        "dimanche",
    ]

    for label in date_patterns:
        if re.search(r"\b" + re.escape(label) + r"\b", raw, flags=re.IGNORECASE):
            return label

    return "aujourd'hui"


def _nova_extract_weather_zone_from_question(command):
    """Extrait une zone météo depuis une question météo naturelle.

    V2 :
    - accepte "fait-il", "fera-t-il", "va-t-il faire" ;
    - accepte le jour avant la ville : "samedi à Bourges en France" ;
    - accepte le jour après la ville : "à Bourges, en France, samedi" ;
    - nettoie les dates et les pays sans envoyer "samedi" au géocodeur.
    """
    import re

    raw = str(command or "").strip()

    if not raw:
        return ""

    date_terms = (
        r"aujourd'hui|aujourdhui|demain|après-demain|apres-demain|maintenant|"
        r"ce matin|cet après-midi|cet apres-midi|ce soir|cette nuit|"
        r"lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche"
    )

    weather_head = (
        r"quel\s+temps\s+(?:fait[-\s]?il|fera[-\s]?t[-\s]?il|va[-\s]?t[-\s]?il\s+faire)|"
        r"temps\s+(?:fait[-\s]?il|fera[-\s]?t[-\s]?il)|"
        r"météo|meteo|température|temperature|prévision|prevision|pleut|pluie"
    )

    patterns = [
        # Exemple : quel temps fera-t-il samedi à Bourges en France
        r"(?:" + weather_head + r").*?\b(?:" + date_terms + r")\b.*?\b(?:à|a|de|du|des|pour|sur)\s+(.+?)(?:[?.!,;]|$)",

        # Exemple : quel temps fera-t-il à Bourges, en France, samedi
        r"(?:" + weather_head + r").*?\b(?:à|a|de|du|des|pour|sur)\s+(.+?)(?:\s+(?:" + date_terms + r")\b|[?.!,;]|$)",

        # Exemple : météo Paris samedi
        r"^(?:météo|meteo|prévision|prevision)\s+(.+?)(?:\s+(?:" + date_terms + r")\b|[?.!,;]|$)",

        # Exemple : à Bourges samedi / pour New York demain
        r"\b(?:à|a|de|du|des|pour|sur)\s+(.+?)(?:\s+(?:" + date_terms + r")\b|[?.!,;]|$)",
    ]

    def clean_zone(value):
        zone = str(value or "").strip(" \t\n\r\"'«».,;:!?")

        if not zone:
            return ""

        zone = zone.replace("’", "'")
        zone = re.sub(r"[?,;:!]+", " ", zone)

        # Retire les dates capturées avec la zone.
        zone = re.sub(
            r"\b(" + date_terms + r")\b",
            " ",
            zone,
            flags=re.IGNORECASE
        )

        # Nettoie les restes de formulations météo.
        zone = re.sub(
            r"\b(?:quel|quelle|temps|fait|fera|faire|météo|meteo|température|temperature|prévision|prevision|donne|moi)\b",
            " ",
            zone,
            flags=re.IGNORECASE
        )

        # Normalise certains pays pour aider le géocodeur.
        country_replacements = [
            # WEATHER_FRANCE_CLEANUP_FIX_V1
            # "Bourges en France" doit devenir "Bourges", pas "Bourges France".
            (r"\ben\s+france\b", ""),
            (r"\bdans\s+la\s+france\b", ""),
            (r"\baux\s+états[-\s]?unis\b", "États-Unis"),
            (r"\baux\s+etats[-\s]?unis\b", "États-Unis"),
            (r"\ben\s+italie\b", "Italie"),
            (r"\ben\s+espagne\b", "Espagne"),
            (r"\ben\s+allemagne\b", "Allemagne"),
            (r"\bau\s+royaume[-\s]?uni\b", "Royaume-Uni"),
            (r"\ben\s+angleterre\b", "Angleterre"),
        ]

        for pattern, replacement in country_replacements:
            zone = re.sub(pattern, replacement, zone, flags=re.IGNORECASE)

        zone = re.sub(r"\s+", " ", zone).strip(" \t\n\r\"'«».,;:!?")

        if not zone:
            return ""

        if zone.lower() in {
            "france",
            "en france",
            "samedi",
            "demain",
            "aujourd'hui",
            "aujourdhui",
            "maintenant",
        }:
            return ""

        return zone

    for pattern in patterns:
        match = re.search(pattern, raw, flags=re.IGNORECASE)

        if not match:
            continue

        zone = clean_zone(match.group(1))

        if zone:
            return zone

    return ""


def normalize_weather_question_goal_plan(command):
    """Force les questions météo naturelles vers une action météo structurée, sans Google."""
    import re

    raw = str(command or "").strip()
    lowered = raw.lower()

    if not raw:
        return None

    weather_terms = [
        "quel temps",
        "temps fait-il",
        "météo",
        "meteo",
        "température",
        "temperature",
        "degrés",
        "degres",
        "prévision",
        "prevision",
        "pleut",
        "pluie",
    ]

    if not any(term in lowered for term in weather_terms):
        return None

    zone = _nova_extract_weather_zone_from_question(raw)
    date_label = _nova_extract_weather_date_label_from_question(raw)

    if zone and re.search(r"\s+ou\s+", zone, flags=re.IGNORECASE):
        return _nova_direct_voice_answer_plan(
            raw,
            "Tu m'as donné plusieurs zones météo. Donne-moi une seule zone à analyser.",
            "weather_multi_zone_clarification_v1"
        )

    if not zone:
        return _nova_direct_voice_answer_plan(
            raw,
            "Indique la ville ou la zone météo à analyser.",
            "weather_missing_zone_clarification_v1"
        )

    return {
        "goal": raw,
        "steps": [
            {
                "action": "get_weather_forecast",
                "location": zone,
                "date_label": date_label,
                "text": zone,
                "url": "",
                "command": ""
            }
        ],
        "auto_normalized": "weather_direct_open_meteo_v1"
    }


def _nova_compact_name(value):
    """Compacte un nom pour matcher Email Scraper -> emailscraper."""
    import re
    return re.sub(r"[^a-z0-9]+", "", str(value or "").lower())


def _nova_find_workspace_project_from_goal(command):
    """Trouve un dossier projet dans workspace à partir du goal."""
    from pathlib import Path

    raw = str(command or "")
    compact_goal = _nova_compact_name(raw)

    root = Path(__file__).resolve().parents[1]
    workspace = root / "workspace"

    if not workspace.exists():
        return ""

    candidates = []

    for child in workspace.iterdir():
        if not child.is_dir():
            continue

        compact_child = _nova_compact_name(child.name)

        if not compact_child:
            continue

        if compact_child in compact_goal:
            candidates.append((len(compact_child), child.name))

    if not candidates:
        return ""

    candidates.sort(reverse=True)
    return candidates[0][1]


def normalize_workspace_file_read_goal_plan(command):
    """Normalise les demandes de lecture d'un fichier libre dans workspace.

    Version V3 :
    - accepte lis/lit/lire/affiche/montre/read ;
    - accepte les chemins directs du workspace ;
    - corrige les transcriptions vocales approximatives ;
    - évite les faux positifs sur fichiers génériques comme test.txt.
    """
    import re
    import unicodedata
    from difflib import SequenceMatcher
    from pathlib import Path

    raw = str(command or "").strip()
    lowered = raw.lower()

    if not raw:
        return None

    read_patterns = [
        r"\blis[-\s]?moi\b",
        r"\blis\b",
        r"\blit\b",
        r"\blire\b",
        r"\baffiche\b",
        r"\bmontre\b",
        r"\bouvre\b",
        r"\bread\b",
        r"\bcat\b",
    ]

    if not any(re.search(pattern, lowered, flags=re.IGNORECASE) for pattern in read_patterns):
        return None

    has_file_intent = (
        "fichier" in lowered
        or "file" in lowered
        or re.search(r"\.[a-z0-9]{1,12}\b", lowered) is not None
        or "/" in raw
        or "\\" in raw
    )

    if not has_file_intent:
        return None

    root = Path(__file__).resolve().parents[1]
    workspace = root / "workspace"

    if not workspace.exists():
        return None

    allowed_extensions = {
        ".txt", ".md", ".json", ".py", ".csv", ".html", ".htm",
        ".css", ".js", ".php", ".log", ".yml", ".yaml", ".xml",
        ".rtf", ".ini", ".conf"
    }

    def strip_accents(value):
        normalized = unicodedata.normalize("NFD", str(value or ""))
        return "".join(ch for ch in normalized if unicodedata.category(ch) != "Mn")

    def split_camel(value):
        return re.sub(r"([a-z])([A-Z])", r"\1 \2", str(value or ""))

    def compact(value):
        value = split_camel(value)
        value = strip_accents(value).lower()
        value = value.replace("underscore", "_")
        value = value.replace("under score", "_")
        value = value.replace("tiret", "-")
        value = value.replace("slash", "/")
        value = re.sub(r"[^a-z0-9]+", "", value)
        return value

    def word_tokens(value):
        value = split_camel(value)
        value = strip_accents(value).lower()
        value = value.replace("_", " ")
        value = value.replace("-", " ")
        value = value.replace("/", " ")
        value = value.replace(".", " ")
        value = re.sub(r"[^a-z0-9]+", " ", value)
        tokens = [token for token in value.split() if token]

        stop = {
            "le", "la", "les", "un", "une", "du", "des",
            "fichier", "file", "read", "lis", "lit", "lire",
            "txt", "md", "json", "py", "csv", "html", "htm",
            "css", "js", "php", "log", "yml", "yaml", "xml",
        }

        return [
            token
            for token in tokens
            if token not in stop and len(token) >= 3
        ]

    def token_matches(target_tokens, candidate_tokens):
        matched = []

        for target in target_tokens:
            for candidate in candidate_tokens:
                if target == candidate:
                    matched.append(target)
                    break

                if len(target) >= 4 and target in candidate:
                    matched.append(target)
                    break

                if len(candidate) >= 4 and candidate in target:
                    matched.append(target)
                    break

                if SequenceMatcher(None, target, candidate).ratio() >= 0.82:
                    matched.append(target)
                    break

        return sorted(set(matched))

    def clean_target(value):
        target = str(value or "").strip()
        target = target.strip(" \t\n\r\"'«».,;:!?")

        target = re.sub(r"^nova\s*,?\s*", "", target, flags=re.IGNORECASE)
        target = re.sub(
            r"^(?:lis[-\s]?moi|lis|lit|lire|affiche|montre|ouvre|read|cat)\s+",
            "",
            target,
            flags=re.IGNORECASE
        )
        target = re.sub(
            r"^(?:le|la|un|une|du|des)\s+",
            "",
            target,
            flags=re.IGNORECASE
        )
        target = re.sub(
            r"^(?:fichier|file)\s+",
            "",
            target,
            flags=re.IGNORECASE
        )
        target = re.sub(
            r"\s+(?:dans|du|de)\s+(?:le\s+)?workspace\s*$",
            "",
            target,
            flags=re.IGNORECASE
        )
        target = re.sub(
            r"\s+(?:s'il te plait|s’il te plaît|stp|merci)\s*$",
            "",
            target,
            flags=re.IGNORECASE
        )

        return target.strip(" \t\n\r\"'«».,;:!?")

    target_text = clean_target(raw)

    if not target_text:
        return None

    def is_allowed_file(path_obj):
        if not path_obj.is_file():
            return False

        parts = set(path_obj.parts)

        excluded_parts = {
            ".git",
            "__pycache__",
            "venv",
            ".venv",
            "node_modules",
            "voice",
            "screenshots",
        }

        if parts.intersection(excluded_parts):
            return False

        if path_obj.name == ".env":
            return False

        if path_obj.name.endswith(".env.example"):
            return True

        return path_obj.suffix.lower() in allowed_extensions

    files = [
        item
        for item in workspace.rglob("*")
        if is_allowed_file(item)
    ]

    def relpath(path_obj):
        return str(path_obj.relative_to(workspace))

    def direct_candidates(value):
        cleaned = value.strip(" \t\n\r\"'«».,;:!?")
        cleaned = cleaned.replace("\\", "/")

        candidates = []

        if cleaned.startswith("workspace/"):
            candidates.append(cleaned.split("workspace/", 1)[1])
        else:
            candidates.append(cleaned)

        candidates.append(cleaned.replace(" ", "_"))
        candidates.append(cleaned.replace("-", "_"))
        candidates.append(cleaned.replace(" ", "_").replace("-", "_"))
        candidates.append(cleaned.replace(" ", "/"))
        candidates.append(cleaned.replace("-", "_").replace(" ", "/"))

        seen = []
        for candidate in candidates:
            candidate = candidate.strip("/ ")
            if candidate and candidate not in seen:
                seen.append(candidate)

        return seen

    for candidate in direct_candidates(target_text):
        target_path = (workspace / candidate).resolve()

        try:
            target_path.relative_to(workspace.resolve())
        except Exception:
            continue

        if target_path.exists() and is_allowed_file(target_path):
            return {
                "goal": raw,
                "steps": [
                    {
                        "action": "read_file",
                        "path": relpath(target_path),
                        "url": "",
                        "text": "",
                        "command": ""
                    }
                ],
                "auto_normalized": "workspace_file_reader_v3_exact"
            }

    target_compact = compact(target_text)
    target_tokens = word_tokens(target_text)

    if not target_compact and not target_tokens:
        return None

    scored = []

    for item in files:
        rel = relpath(item)

        blob = " ".join([
            rel,
            item.name,
            item.stem,
            item.parent.name,
            rel.replace("/", " "),
            rel.replace("_", " "),
            rel.replace("-", " "),
        ])

        blob_compact = compact(blob)
        name_compact = compact(item.name)
        stem_compact = compact(item.stem)
        candidate_tokens = word_tokens(blob)

        if not blob_compact:
            continue

        ratio = SequenceMatcher(None, target_compact, blob_compact).ratio()
        name_ratio = SequenceMatcher(None, target_compact, name_compact).ratio()
        stem_ratio = SequenceMatcher(None, target_compact, stem_compact).ratio()

        matched_tokens = token_matches(target_tokens, candidate_tokens)
        token_ratio = (len(matched_tokens) / len(target_tokens)) if target_tokens else 0

        score = max(ratio, name_ratio, stem_ratio) * 0.45
        score += token_ratio * 1.15

        if target_compact and target_compact in blob_compact:
            score += 0.35

        if blob_compact and blob_compact in target_compact:
            score += 0.20

        if name_compact and name_compact in target_compact:
            score += 0.15

        if stem_compact and stem_compact in target_compact:
            score += 0.15

        if len(target_tokens) >= 2 and len(matched_tokens) < 2:
            score -= 0.85

        if len(target_tokens) >= 3 and len(matched_tokens) < 2:
            score -= 0.50

        generic_names = {"test.txt", "main.py", "index.html", "app.py"}

        if item.name.lower() in generic_names and len(target_tokens) >= 2 and len(matched_tokens) < 2:
            score -= 1.00

        # Bonus fort pour les fichiers dont le chemin couvre plusieurs mots dictés.
        if len(matched_tokens) >= 2:
            score += 0.20

        if len(matched_tokens) >= 3:
            score += 0.30

        scored.append((score, rel, item, matched_tokens, target_tokens))

    scored.sort(reverse=True, key=lambda row: row[0])

    if scored:
        best_score, best_rel, best_item, matched_tokens, target_tokens = scored[0]

        if best_score >= 0.74:
            return {
                "goal": raw,
                "steps": [
                    {
                        "action": "read_file",
                        "path": best_rel,
                        "url": "",
                        "text": "",
                        "command": ""
                    }
                ],
                "auto_normalized": "workspace_file_reader_v3_fuzzy",
                "fuzzy_score": round(best_score, 3),
                "fuzzy_target": target_text,
                "fuzzy_matched_tokens": matched_tokens
            }

    return {
        "goal": raw,
        "steps": [
            {
                "action": "run_shell",
                "command": "printf '%s\\n' 'Fichier introuvable dans le workspace. Je liste les fichiers disponibles.'",
                "url": "",
                "text": "",
                "voice_result": True
            },
            {
                "action": "list_workspace",
                "url": "",
                "text": "",
                "command": ""
            }
        ],
        "auto_normalized": "workspace_file_reader_v3_missing_target",
        "fuzzy_target": target_text
    }


def normalize_mail_send_goal_plan(command):
    return None

def normalize_email_scraper_active_tab_goal_plan(command):
    return None


def _nova_clean_youtube_query(value):
    """Nettoie et enrichit une requête YouTube."""
    import re

    query = str(value or "").strip()
    query = query.strip(" \t\n\r\"'«».,;:!?")

    try:
        query = _nova_strip_youtube_action_suffix(query)
    except NameError:
        pass

    query = re.sub(r"\bdoctor\s+dre\b", "Dr Dre", query, flags=re.IGNORECASE)
    query = re.sub(r"\bdr\.?\s+dre\b", "Dr Dre", query, flags=re.IGNORECASE)
    query = re.sub(r"\bd\.?\s*r\.?\s*e\.?\b\.?", "DRE", query, flags=re.IGNORECASE)
    query = re.sub(r"\bfeaturing\b", "ft", query, flags=re.IGNORECASE)
    query = re.sub(r"\bfeat\b", "ft", query, flags=re.IGNORECASE)

    query = re.sub(r"\b(le|la|un|une)\s+(clip|vidéo|video)\b", " ", query, flags=re.IGNORECASE)
    query = re.sub(r"\b(clip|vidéo|video|titre demandé|titre demande)\b", " ", query, flags=re.IGNORECASE)

    spoken_noise_patterns = [
        r"\bdans toute la page\b",
        r"\bquand tu l['’]?as trouv[ée]\b",
        r"\btu cliques dessus\b",
        r"\bclique dessus\b",
        r"\bcliques dessus\b",
        r"\btu le lances\b",
        r"\blance le clip\b",
        r"\ble type\b",
        r"\ble truc\b",
        r"\ble machin\b",
        r"\bputain\b",
        r"\bmerde\b",
        r"\btiré\b",
        r"\btiret\b",
    ]

    for pattern in spoken_noise_patterns:
        query = re.sub(pattern, " ", query, flags=re.IGNORECASE)

    # Nettoyage des restes de transcription vocale :
    # Exemple : "Eminem-tiré-lose-yourself" -> "Eminem Lose Yourself"
    # Après suppression de "tiré", il peut rester "Eminem- -lose-yourself".
    query = query.replace("DRE.", "DRE")
    query = re.sub(r"[-–—_]+", " ", query)
    query = re.sub(r"[,.;:!?]+", " ", query)
    query = re.sub(r"\s+", " ", query).strip()

    if (
        "snoop" in query.lower()
        and "dre" in query.lower()
        and "remix" in query.lower()
        and "still" not in query.lower()
    ):
        query += " Still DRE"

    return query


def _nova_strip_youtube_action_suffix(value):
    """Retire les suffixes d'action qui ne font pas partie de la recherche."""
    import re

    cleaned = str(value or "").strip(" \t\n\r\"'«».,;:!?")

    suffix_patterns = [
        r"(?:(?:,|;)?\s*)?(?:(?:et|puis|ensuite)\s+)?(?:clique\s+dessus|clic\s+dessus|clique\s+sur\s+ça|clique\s+sur\s+ca)\s*$",
        r"(?:(?:,|;)?\s*)?(?:(?:et|puis|ensuite)\s+)?(?:choisis\s+la\s+vidéo|choisis\s+la\s+video|choisis\s+ce\s+titre|choisis\s+ça|choisis\s+ca)\s*$",
        r"(?:(?:,|;)?\s*)?(?:(?:et|puis|ensuite)\s+)?(?:sélectionne\s+la\s+vidéo|selectionne\s+la\s+video|sélectionne\s+ce\s+titre|selectionne\s+ce\s+titre)\s*$",
        r"(?:(?:,|;)?\s*)?(?:(?:et|puis|ensuite)\s+)?(?:lance\s+la\s+vidéo|lance\s+la\s+video|ouvre\s+la\s+vidéo|ouvre\s+la\s+video)\s*$",
    ]

    changed = True

    while changed:
        changed = False

        for pattern in suffix_patterns:
            new_cleaned = re.sub(pattern, "", cleaned, flags=re.IGNORECASE).strip(" \t\n\r\"'«».,;:!?")

            if new_cleaned != cleaned:
                cleaned = new_cleaned
                changed = True

    return cleaned


def _nova_extract_youtube_search_and_target(command):
    """Extrait la recherche et la cible vidéo YouTube sans dupliquer les suffixes."""
    import re

    raw = str(command or "").strip()

    # Cas : "recherche X et clique sur Y"
    search_match = re.search(
        r"(?:recherche|cherche|search)\s+(?:dans\s+youtube\s+sur\s+|sur\s+youtube\s+|youtube\s+sur\s+|dans\s+youtube\s+|youtube\s+)?(.+)$",
        raw,
        flags=re.IGNORECASE
    )

    if search_match:
        tail = search_match.group(1).strip(" \t\n\r\"'«».,;:!?")

        explicit_target_match = re.search(
            r"(?:(?:,|;)?\s*)?(?:(?:et|puis|ensuite)\s+)?(?:clique\s+sur|choisis|sélectionne|selectionne|lance)\s+(.+)$",
            tail,
            flags=re.IGNORECASE
        )

        if explicit_target_match:
            search_part = tail[:explicit_target_match.start()].strip(" \t\n\r\"'«».,;:!?")
            target_part = explicit_target_match.group(1).strip(" \t\n\r\"'«».,;:!?")

            # Si la cible est juste "dessus / ça / le titre", elle ne contient pas d'information.
            if target_part.lower() in {"dessus", "ça", "ca", "le titre", "la vidéo", "la video"}:
                target_part = ""

        else:
            search_part = _nova_strip_youtube_action_suffix(tail)
            target_part = ""

        search_part = _nova_strip_youtube_action_suffix(search_part)

        if not target_part:
            target_part = search_part

        return search_part, target_part

    # Cas : "clique/choisis maintenant X" sur YouTube déjà ouvert
    click_match = re.search(
        r"(?:clique\s+sur|choisis(?:\s+maintenant)?|sélectionne|selectionne|lance)\s+(.+)$",
        raw,
        flags=re.IGNORECASE
    )

    if click_match:
        target = click_match.group(1).strip(" \t\n\r\"'«».,;:!?")
        target = _nova_strip_youtube_action_suffix(target)
        return "", target

    return "", ""


def _nova_youtube_same_intent(left, right):
    """Compare deux fragments YouTube après nettoyage."""
    import re

    a = _nova_clean_youtube_query(left)
    b = _nova_clean_youtube_query(right)

    def compact(value):
        return re.sub(r"[^a-z0-9]+", "", str(value or "").lower())

    ca = compact(a)
    cb = compact(b)

    if not ca or not cb:
        return False

    return ca == cb or ca in cb or cb in ca


def normalize_youtube_goal_plan(command):
    """Normalise les demandes YouTube avec distinction Shorts / vidéos longues."""
    import urllib.parse

    raw = str(command or "").strip()
    lowered = raw.lower()

    if not raw:
        return None

    ctx = load_youtube_context()
    has_recent_youtube_context = bool(str(ctx.get("last_search_query", "") or "").strip())

    if (
        "youtube" not in lowered
        and "dax" not in lowered
        and "snoop" not in lowered
        and "dre" not in lowered
        and not (
            has_recent_youtube_context
            and (lowered.startswith("recherche ") or lowered.startswith("cherche "))
            and "google" not in lowered
        )
    ):
        return None

    youtube_intent_terms = [
        "youtube",
        "clip",
        "remix",
        "short",
        "shorts",
        "version longue",
        "vidéo longue",
        "video longue",
        "titre demandé",
        "titre demande",
        "still dre",
        "still d.r.e",
    ]

    if not any(term in lowered for term in youtube_intent_terms):
        if not (
            has_recent_youtube_context
            and (lowered.startswith("recherche ") or lowered.startswith("cherche "))
            and "google" not in lowered
        ):
            return None

    search_part, target_part = _nova_extract_youtube_search_and_target(raw)

    if not search_part and not target_part:
        return None

    allow_shorts = "short" in lowered or "shorts" in lowered

    force_long = (
        "clip long" in lowered
        or "version longue" in lowered
        or "vidéo longue" in lowered
        or "video longue" in lowered
        or "clip" in lowered
        or "official" in lowered
        or "officiel" in lowered
        or "remix" in lowered
        or has_user_feedback_memory("youtube_wrong_selection")
    )

    if has_user_feedback_memory("youtube_wrong_selection"):
        allow_shorts = False

    clean_search = _nova_clean_youtube_query(search_part)
    clean_target = _nova_clean_youtube_query(target_part or search_part)

    if target_part:
        target = clean_target
    else:
        target = clean_search

    if search_part:
        if clean_target and not _nova_youtube_same_intent(clean_search, clean_target):
            search_query = _nova_clean_youtube_query((clean_search + " " + clean_target).strip())
        else:
            search_query = clean_search

        save_youtube_context_update({
            "last_search_query": search_query,
            "last_raw_command": raw,
            "allow_shorts": allow_shorts,
            "prefer_long": force_long or not allow_shorts
        })

        search_url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote_plus(search_query)

        return {
            "goal": raw,
            "steps": [
                {
                    "action": "chrome_open_url",
                    "url": search_url,
                    "text": search_query,
                    "command": ""
                },
                {
                    "action": "chrome_click_youtube_best_result",
                    "text": search_query,
                    "url": "",
                    "command": "",
                    "allow_shorts": allow_shorts,
                    "prefer_long": force_long or not allow_shorts
                },
                {
                    "action": "chrome_verify_youtube_video_started",
                    "text": "",
                    "url": "",
                    "command": ""
                }
            ],
            "auto_normalized": "youtube_result_selector_v1"
        }

    return {
        "goal": raw,
        "steps": [
            {
                "action": "chrome_click_youtube_best_result",
                "text": target,
                "url": "",
                "command": "",
                "allow_shorts": allow_shorts,
                "prefer_long": force_long or not allow_shorts
            },
            {
                "action": "chrome_verify_youtube_video_started",
                "text": "",
                "url": "",
                "command": ""
            }
        ],
        "auto_normalized": "youtube_result_selector_v1_current_page"
    }



def normalize_direct_url_open_goal_plan(command):
    """Ouvre directement une URL ou un domaine explicite dans Chrome, puis observe.

    Contrat :
    ouvrir une page web ne s'arrête jamais à l'ouverture.
    NOVA ouvre, observe la page, puis propose les actions possibles.
    """
    import re

    raw = str(command or "").strip()

    if not raw:
        return None

    cleaned = (
        raw
        .replace("«", "")
        .replace("»", "")
        .replace("“", "")
        .replace("”", "")
        .strip()
    )

    target = ""

    direct_match = re.search(
        r"^\s*(https?://[^\s]+|(?:[a-zA-Z0-9-]+\.)+[a-zA-Z]{2,}(?:/[^\s]*)?)\s*$",
        cleaned,
        flags=re.IGNORECASE
    )

    if direct_match:
        target = direct_match.group(1).strip()
    else:
        open_match = re.search(
            r"^\s*(?:ok,\s*)?"
            r"(?:ouvre|ouvrir|va\s+sur|vas\s+sur|accède\s+à|accede\s+a|lance)\s+"
            r"(?:(?:le|la|l['’])\s*)?"
            r"(?:(?:site|url|lien|page)\s*)?"
            r"[:\-]?\s*"
            r"(.+?)\s*$",
            cleaned,
            flags=re.IGNORECASE
        )

        if not open_match:
            return None

        target = open_match.group(1).strip(" \t\n\r\"'«».,;:")

    if not target:
        return None

    target = re.split(
        r"\s+(?:et|puis|ensuite)\s+",
        target,
        maxsplit=1,
        flags=re.IGNORECASE
    )[0].strip(" \t\n\r\"'«».,;:")

    # NOVA_WEB_KNOWN_TARGET_ALIASES_V1
    known_web_targets = {
        "youtube": "https://www.youtube.com/",
        "you tube": "https://www.youtube.com/",
        "yt": "https://www.youtube.com/",
        "google": "https://www.google.com/",
        "chatgpt": "https://chatgpt.com/",
        "chat gpt": "https://chatgpt.com/",
        "netflix": "https://www.netflix.com/",
        "m6+": "https://www.m6plus.fr/",
        "m6 plus": "https://www.m6plus.fr/",
        "m6plus": "https://www.m6plus.fr/",
    }

    target_key = target.lower().strip()
    target_key = target_key.replace("’", "'")
    target_key = target_key.strip(" .,:;!?")

    if target_key in known_web_targets:
        target = known_web_targets[target_key]

    if not re.search(
        r"^(?:https?://)?(?:[a-zA-Z0-9-]+\.)+[a-zA-Z]{2,}(?:/[^\s]*)?$",
        target,
        flags=re.IGNORECASE
    ):
        return None

    if not target.lower().startswith(("http://", "https://")):
        target = "https://" + target

    return {
        "goal": raw,
        "steps": [
            {
                "action": "open_app",
                "app_name": "Google Chrome",
                "text": "Google Chrome",
                "url": "",
                "command": ""
            },
            {
                "action": "chrome_open_url",
                "url": target,
                "text": "",
                "command": ""
            },
            {
                "action": "chrome_list_visible_ui_choices",
                "context": "after_open_web_page:" + target,
                "url": "",
                "command": "",
                "limit": 80,
                "session_guard": False
            }
        ],
        "auto_normalized": "direct_url_open_then_observe_v2"
    }

def normalize_open_application_goal_plan(command):
    """Ouvre une application macOS puis observe son interface universelle."""
    import re

    raw = _nova_collapse_repeated_voice_command(command)
    lowered = _nova_ascii_lower(raw)

    if not raw:
        return None

    is_open_request = re.search(
        r"\b(?:ouvre|ouvrir|lance|démarre|demarre)\b",
        lowered,
        flags=re.IGNORECASE
    )

    if not is_open_request:
        return None

    if (
        any(term in lowered for term in ["recherche", "cherche", "search", "meteo", "météo"])
        and "application" not in lowered
        and "app" not in lowered
        and ".app" not in lowered
    ):
        return None

    if re.search(r"https?://|(?:[a-zA-Z0-9-]+\.)+[a-zA-Z]{2,}", raw):
        return None

    target = _nova_resolve_app_name_from_command(raw)

    if not target:
        return None

    if target == "Google Chrome":
        observe_action = "observe_active_context"
    else:
        observe_action = "app_list_visible_ui_choices"

    return {
        "goal": raw,
        "steps": [
            {
                "action": "open_app",
                "app_name": target,
                "text": target,
                "url": "",
                "command": ""
            },
            {
                "action": observe_action,
                "context": "after_open_application:" + target,
                "url": "",
                "text": target,
                "target_app": target,
                "command": "",
                "limit": 80,
                "session_guard": False
            }
        ],
        "auto_normalized": "open_application_resolved_then_observe_v1",
        "resolved_app_name": target
    }


def _nova_submit_plan(command, plan):
    """Ajoute une tâche et exécute une étape moteur."""
    from state.task_state import add_task

    add_task(command, plan)
    return run_engine_step()


def _nova_mode_exit_or_step(command, system_state="nova"):
    """Gestion commune des commandes vides/arrêt/step pour les routes par mode."""
    normalized = _normalize_nova_command(command)

    exit_commands = {
        "quit",
        "exit",
        "q",
        "stop",
        "arrêt",
        "arrete",
        "arrête",
        "quitte",
        "kit",
    }

    if not command:
        return {
            "status": "empty_input",
            "message": "Commande vide ignorée.",
            "system_state": system_state,
        }

    if normalized in exit_commands:
        return {
            "status": "exit_requested",
            "message": "Arrêt demandé.",
            "system_state": system_state,
        }

    if normalized in ("step", "run", "execute"):
        return run_engine_step()

    return None



def normalize_web_tab_focus_goal_plan(command):
    """Mode web strict : focalise un onglet/page/site Chrome et observe.

    Important :
    - ne scanne jamais les applications macOS ;
    - ne résout jamais une app installée ;
    - traite uniquement des cibles web/onglets Chrome.
    """
    import re
    import urllib.parse

    raw = _nova_collapse_repeated_voice_command(command)

    if not raw:
        return None

    target = ""
    query = ""

    # Cas composé :
    # "va sur l'onglet YouTube et recherche DAX Still Dre"
    compound_patterns = [
        r"^(?:va|vas|aller|bascule|retourne|ouvre|active|passe|sélectionne|selectionne)\s+(?:sur\s+)?(?:l['’]?\s*)?(?:onglet|page|site)\s+(.+?)\s+(?:et\s+)?(?:recherche|cherche|search)\s+(.+)$",
    ]

    for pattern in compound_patterns:
        match = re.search(pattern, raw, flags=re.IGNORECASE)

        if match:
            target = str(match.group(1) or "").strip(" \t\n\r\"'«».,;:!?")
            query = str(match.group(2) or "").strip(" \t\n\r\"'«».,;:!?")
            break

    if target and query:
        target_lower = _nova_ascii_lower(target)

        # WEB_TAB_SEARCH_NO_PRE_OBSERVE_V1
        # Pour une commande composée "va sur l'onglet X et recherche Y",
        # on focalise l'onglet sans observer l'ancienne page.
        steps = [
            {
                "action": "focus_chrome_tab_containing",
                "target": target,
                "text": target,
                "url": "",
                "command": ""
            }
        ]

        if "youtube" in target_lower:
            search_url = (
                "https://www.youtube.com/results?search_query="
                + urllib.parse.quote_plus(query)
            )

            steps.append({
                "action": "chrome_open_url",
                "url": search_url,
                "text": query,
                "command": ""
            })

            steps.append({
                "action": "chrome_list_visible_ui_choices",
                "context": "youtube_search:" + query,
                "url": "",
                "command": "",
                "limit": 80,
                "timeout": 15,
                "session_guard": False
            })

        elif "google" in target_lower:
            search_url = (
                "https://www.google.com/search?q="
                + urllib.parse.quote_plus(query)
            )

            steps.append({
                "action": "chrome_open_url",
                "url": search_url,
                "text": query,
                "command": ""
            })

            steps.append({
                "action": "chrome_list_visible_ui_choices",
                "context": "google_search:" + query,
                "url": "",
                "command": "",
                "limit": 80,
                "timeout": 15,
                "session_guard": False
            })

        return {
            "goal": raw,
            "steps": steps,
            "auto_normalized": "web_tab_focus_search_v1",
            "target": target,
            "query": query,
        }

    # Cas simple :
    # "va sur l'onglet YouTube"
    simple_patterns = [
        r"^(?:va|vas|aller|bascule|retourne|ouvre|active|passe|sélectionne|selectionne)\s+(?:sur\s+)?(?:l['’]?\s*)?(?:onglet|page|site)\s+(.+)$",
        r"^(?:va|vas|aller|bascule|retourne|active|passe|sélectionne|selectionne)\s+sur\s+(.+)$",
    ]

    for pattern in simple_patterns:
        match = re.search(pattern, raw, flags=re.IGNORECASE)

        if match:
            target = str(match.group(1) or "").strip(" \t\n\r\"'«».,;:!?")
            break

    if not target:
        return None

    target = re.sub(
        r"\s+(?:et\s+)?(?:observe|regarde|analyse|analyser)\s*$",
        "",
        target,
        flags=re.IGNORECASE
    ).strip(" \t\n\r\"'«».,;:!?")

    if not target:
        return None

    return {
        "goal": raw,
        "steps": [
            {
                "action": "chrome_focus_or_open_target_and_observe",
                "target": target,
                "text": target,
                "url": "",
                "command": "",
                "limit": 80
            }
        ],
        "auto_normalized": "web_tab_focus_v1",
        "target": target,
    }


def execute_nova_web_command(user_input: str, system_state: str = "nova_web"):
    """Route stricte du mode web.

    Interdiction :
    - aucun normalizer application ;
    - aucun scan /Applications ;
    - aucune résolution d'application macOS.
    """
    command = str(user_input or "").strip()

    early = _nova_mode_exit_or_step(command, system_state)
    if early is not None:
        return early

    # GLOBAL_WEATHER_ROUTE_BEFORE_MODE_SPLIT_V1
    # La météo est une exception globale NOVA, pas une action web.
    plan = normalize_weather_question_goal_plan(command)
    if plan:
        return _nova_submit_plan(command, plan)

    # Administration YouTube / web spécialisée.
    # Règle : mode web uniquement, aucun scan d'applications macOS.
    # Priorité à la liste de choix, puis aux commandes YouTube explicites.
    plan = normalize_explicit_youtube_search_goal_plan(command)
    if plan:
        return _nova_submit_plan(command, plan)

    plan = normalize_web_tab_focus_goal_plan(command)
    if plan:
        return _nova_submit_plan(command, plan)

    plan = normalize_youtube_choice_goal_plan(command)
    if plan:
        return _nova_submit_plan(command, plan)

    plan = normalize_youtube_click_followup_goal_plan(command)
    if plan:
        return _nova_submit_plan(command, plan)

    plan = normalize_youtube_goal_plan(command)
    if plan:
        return _nova_submit_plan(command, plan)

    # Recherche/navigation web générique.
    plan = normalize_browser_search_goal_plan(command)
    if plan:
        return _nova_submit_plan(command, plan)

    plan = normalize_direct_url_open_goal_plan(command)
    if plan:
        return _nova_submit_plan(command, plan)

    plan = normalize_observe_target_tab_goal_plan(command)
    if plan:
        return _nova_submit_plan(command, plan)

    # Média web
    plan = normalize_media_resume_goal_plan(command)
    if plan:
        return _nova_submit_plan(command, plan)

    plan = normalize_media_pause_goal_plan(command)
    if plan:
        return _nova_submit_plan(command, plan)

    # Navigation web
    plan = normalize_navigation_scroll_goal_plan(command)
    if plan:
        return _nova_submit_plan(command, plan)

    plan = normalize_navigation_back_goal_plan(command)
    if plan:
        return _nova_submit_plan(command, plan)

    plan = normalize_navigation_home_goal_plan(command)
    if plan:
        return _nova_submit_plan(command, plan)

    plan = normalize_navigation_observe_goal_plan(command)
    if plan:
        return _nova_submit_plan(command, plan)

    # Choix/clic/lecture web
    plan = normalize_ui_choice_open_goal_plan(command)
    if plan:
        return _nova_submit_plan(command, plan)

    plan = normalize_ui_choice_list_goal_plan(command)
    if plan:
        return _nova_submit_plan(command, plan)

    plan = normalize_exact_click_goal_plan(command)
    if plan:
        return _nova_submit_plan(command, plan)

    plan = normalize_read_page_goal_plan(command)
    if plan:
        return _nova_submit_plan(command, plan)

    return {
        "status": "web_mode_no_route",
        "message": (
            "Commande non reconnue en mode web. "
            "Dis 'mode applications' pour contrôler une application macOS."
        ),
        "goal": command,
        "system_state": system_state,
    }


def execute_nova_app_command(user_input: str, system_state: str = "nova_applications"):
    """Route stricte du mode applications.

    Interdiction :
    - aucune observation DOM Chrome ;
    - aucune navigation web automatique ;
    - aucune liste de choix web.
    """
    command = str(user_input or "").strip()

    early = _nova_mode_exit_or_step(command, system_state)
    if early is not None:
        return early

    # GLOBAL_WEATHER_ROUTE_BEFORE_MODE_SPLIT_V1
    # La météo est une exception globale NOVA, pas une action application.
    plan = normalize_weather_question_goal_plan(command)
    if plan:
        return _nova_submit_plan(command, plan)

    # APPLICATION_DISCOVERY_PROFILE_ROUTER_V2
    # Route les intentions applicatives via les vraies apps installées
    # avant les routes génériques open_app / observe.
    try:
        from tools.app_profile_router import resolve_app_profile_goal_plan

        plan = resolve_app_profile_goal_plan(command)
        if plan:
            result = _nova_submit_plan(command, plan)
            profile_router = plan.get("profile_router", {}) if isinstance(plan, dict) else {}

            if isinstance(result, dict) and isinstance(profile_router, dict):
                result.setdefault("profile_router", profile_router)

                inner_result = result.get("result")
                if isinstance(inner_result, dict):
                    inner_result.setdefault("profile_router", profile_router)

            return result
    except Exception as app_profile_router_error:
        return {
            "status": "app_profile_router_error",
            "error": str(app_profile_router_error),
            "goal": command,
            "system_state": system_state,
        }

    # Choix application déjà mémorisés.
    plan = normalize_app_ui_choice_open_goal_plan(command)
    if plan:
        return _nova_submit_plan(command, plan)

    # Ouverture d'application.
    plan = normalize_open_application_goal_plan(command)
    if plan:
        return _nova_submit_plan(command, plan)

    # Observation application active ou ciblée.
    plan = normalize_app_ui_observe_goal_plan(command)
    if plan:
        return _nova_submit_plan(command, plan)

    return {
        "status": "app_mode_no_route",
        "message": (
            "Commande non reconnue en mode applications. "
            "Dis 'mode web' pour naviguer dans Chrome."
        ),
        "goal": command,
        "system_state": system_state,
    }



# NOVA_PACKAGE_INVENTORY_INTENT_ROUTING_V1_9_6
def _nova_package_inventory_known_package_from_text(value):
    """Résout les alias humains vers les noms de packages NOVA connus."""
    import re

    raw = str(value or "").strip()
    normalized = _nova_norm_intent(raw)

    direct_match = re.search(r"\bnova_[a-z0-9_]+\b", normalized)

    if direct_match:
        return direct_match.group(0)

    aliases = [
        ("package inventory", "nova_package_inventory_basic"),
        ("inventaire", "nova_package_inventory_basic"),
        ("inventory", "nova_package_inventory_basic"),
        ("youtube", "nova_youtube_basic"),
        ("meteo", "nova_weather_basic"),
        ("weather", "nova_weather_basic"),
        ("terminal pro", "nova_terminal_pro"),
        ("terminal", "nova_terminal_pro"),
        ("shell", "nova_terminal_pro"),
        ("web", "nova_web_basic"),
        ("chrome", "nova_web_basic"),
        ("navigateur", "nova_web_basic"),
        ("application", "nova_app_basic"),
        ("applications", "nova_app_basic"),
        ("app", "nova_app_basic"),
        ("dev", "nova_dev_basic"),
        ("developpement", "nova_dev_basic"),
        ("workspace", "nova_dev_basic"),
    ]

    for alias, package_name in aliases:
        if alias in normalized:
            return package_name

    return ""


def normalize_package_inventory_goal_plan(command):
    """Route les demandes naturelles liées aux packages NOVA.

    Contrat V1.9.6 :
    - aucun téléchargement ;
    - aucune installation ;
    - aucune exécution de code externe ;
    - lecture/inventaire uniquement.
    """
    raw = str(command or "").strip()

    if not raw:
        return None

    lowered = _nova_norm_intent(raw)

    intent_terms = [
        "package",
        "packages",
        "tool",
        "tools",
        "outil",
        "outils",
        "permission",
        "permissions",
        "module nova",
        "modules nova",
    ]

    known_package = _nova_package_inventory_known_package_from_text(raw)

    if not any(term in lowered for term in intent_terms):
        return None

    external_package_terms = [
        "pip ",
        "npm ",
        "composer ",
        "apt ",
        "brew ",
        "python package",
        "paquet linux",
    ]

    if (
        not known_package
        and "nova" not in lowered
        and any(term in lowered for term in external_package_terms)
    ):
        return None

    asks_package_list = (
        "liste les packages" in lowered
        or "list les packages" in lowered
        or "montre les packages" in lowered
        or "affiche les packages" in lowered
        or "packages nova" in lowered
        or "modules nova" in lowered
    )

    asks_tools = (
        "tool" in lowered
        or "tools" in lowered
        or "outil" in lowered
        or "outils" in lowered
    )

    asks_permissions = (
        "permission" in lowered
        or "permissions" in lowered
        or "autorisation" in lowered
        or "autorisations" in lowered
    )

    asks_detail = (
        "affiche" in lowered
        or "montre" in lowered
        or "detail" in lowered
        or "details" in lowered
        or "decrit" in lowered
        or "décrit" in lowered
    )

    status_filter = ""

    if (
        " pro" in lowered
        or lowered.endswith("pro")
        or "payant" in lowered
        or "payants" in lowered
        or "paid" in lowered
    ):
        status_filter = "pro"

    if (
        "gratuit" in lowered
        or "gratuits" in lowered
        or "free" in lowered
    ):
        status_filter = "free"

    source_filter = ""

    if (
        "local" in lowered
        or "locaux" in lowered
        or "localement" in lowered
    ):
        source_filter = "local_package"

    if (
        "interne" in lowered
        or "internes" in lowered
        or "core" in lowered
        or "registry" in lowered
        or "registre" in lowered
    ):
        source_filter = "core_registry"

    if asks_tools and known_package:
        return {
            "goal": raw,
            "steps": [
                {
                    "action": "list_nova_package_tools",
                    "package": known_package,
                    "text": known_package,
                    "url": "",
                    "command": ""
                }
            ],
            "auto_normalized": "package_inventory_tools_intent_v1"
        }

    if (asks_permissions or asks_detail) and known_package:
        return {
            "goal": raw,
            "steps": [
                {
                    "action": "get_nova_package",
                    "package": known_package,
                    "text": known_package,
                    "url": "",
                    "command": ""
                }
            ],
            "auto_normalized": "package_inventory_detail_intent_v1"
        }

    if asks_package_list or not known_package:
        step = {
            "action": "list_nova_packages",
            "include_errors": True,
            "text": "",
            "url": "",
            "command": ""
        }

        if status_filter:
            step["status"] = status_filter

        if source_filter:
            step["source"] = source_filter

        return {
            "goal": raw,
            "steps": [step],
            "auto_normalized": "package_inventory_list_intent_v1"
        }

    return {
        "goal": raw,
        "steps": [
            {
                "action": "get_nova_package",
                "package": known_package,
                "text": known_package,
                "url": "",
                "command": ""
            }
        ],
        "auto_normalized": "package_inventory_detail_intent_v1"
    }



# NOVA_TOOL_DISPATCHER_FIRST_V1
def build_tool_dispatcher_first_plan(command: str) -> dict | None:
    """Retourne un plan issu des tools sans exécuter.

    Contrat :
    - agent.py reste l'entrée unique ;
    - engine/nova_engine.py reste le moteur ;
    - tools/tool_dispatcher.py propose un plan en premier ;
    - si aucun tool ne sait traiter, l'ancien moteur garde le contrôle.
    """
    raw = str(command or "").strip()

    if not raw:
        return None

    try:
        from tools.tool_dispatcher import dispatch_command_to_tool_plan

        plan = dispatch_command_to_tool_plan(raw)
    except Exception:
        return None

    if not isinstance(plan, dict):
        return None

    steps = plan.get("steps")

    if not isinstance(steps, list) or not steps:
        return None

    plan = dict(plan)
    plan.setdefault("goal", raw)
    plan.setdefault("auto_normalized", "tool_dispatcher_first_v1")
    plan["engine_route"] = "tool_dispatcher_first"

    return plan



def execute_nova_command(user_input: str, system_state: str = "nova"):
    """Point d'entrée central NOVA.

    Cette fonction reprend le chemin texte officiel actuellement porté par
    agent.py.execute_user_command(), afin que le mode texte, le mode vocal
    et l'interface future puissent utiliser le même moteur.

    Elle ne remplace pas encore agent.py : elle prépare la centralisation.
    """
    command = str(user_input or "").strip()

    if not command:
        return {
            "status": "empty_input",
            "message": "Commande vide ignorée.",
            "system_state": system_state
        }

    normalized = _normalize_nova_command(command)

    exit_commands = {
        "quit",
        "exit",
        "q",
        "stop",
        "arrêt",
        "arrete",
        "arrête",
        "quitte",
        "kit"
    }

    if normalized in exit_commands:
        return {
            "status": "exit_requested",
            "message": "Arrêt demandé.",
            "system_state": system_state
        }

    if normalized in ("step", "run", "execute"):
        return run_engine_step()

    from state.task_state import add_task

    tool_dispatcher_plan = build_tool_dispatcher_first_plan(command)

    if tool_dispatcher_plan:
        add_task(command, tool_dispatcher_plan)
        return run_engine_step()

    early_app_ui_choice_plan = normalize_app_ui_choice_open_goal_plan(command)

    if early_app_ui_choice_plan:
        add_task(command, early_app_ui_choice_plan)
        return run_engine_step()

    if is_resume_command(command):
        task = build_auto_resume_task(command)
        add_task(command, task.get("plan", {}))
        return run_engine_step()

    mail_send_plan = normalize_mail_send_goal_plan(command)

    if mail_send_plan:
        add_task(command, mail_send_plan)
        return run_engine_step()

    local_conversation_plan = normalize_local_conversation_goal_plan(command)

    if local_conversation_plan:
        add_task(command, local_conversation_plan)
        return run_engine_step()

    weather_question_plan = normalize_weather_question_goal_plan(command)

    if weather_question_plan:
        add_task(command, weather_question_plan)
        return run_engine_step()

    # NOVA_PACKAGE_INVENTORY_INTENT_ROUTE_CALL_V1_9_6
    package_inventory_plan = normalize_package_inventory_goal_plan(command)

    if package_inventory_plan:
        add_task(command, package_inventory_plan)
        return run_engine_step()


    email_scraper_plan = normalize_email_scraper_active_tab_goal_plan(command)

    if email_scraper_plan:
        add_task(command, email_scraper_plan)
        return run_engine_step()

    workspace_file_plan = normalize_workspace_file_read_goal_plan(command)

    if workspace_file_plan:
        add_task(command, workspace_file_plan)
        return run_engine_step()

    # Universal Interaction Core V1 :
    # Les profils spéciaux internes sont désactivés dans le coeur NOVA.
    # YouTube ne doit plus passer avant la méthode générale observe/liste/choix/action.
    # Les anciennes fonctions restent présentes uniquement en compatibilité temporaire.

    explicit_youtube_search_plan = normalize_explicit_youtube_search_goal_plan(command)

    if explicit_youtube_search_plan:
        add_task(command, explicit_youtube_search_plan)
        return run_engine_step()

    browser_search_plan = normalize_browser_search_goal_plan(command)

    if browser_search_plan:
        add_task(command, browser_search_plan)
        return run_engine_step()

    direct_url_open_plan = normalize_direct_url_open_goal_plan(command)

    if direct_url_open_plan:
        add_task(command, direct_url_open_plan)
        return run_engine_step()

    open_application_plan = normalize_open_application_goal_plan(command)

    if open_application_plan:
        add_task(command, open_application_plan)
        return run_engine_step()

    media_resume_plan = normalize_media_resume_goal_plan(command)

    if media_resume_plan:
        add_task(command, media_resume_plan)
        return run_engine_step()

    media_pause_plan = normalize_media_pause_goal_plan(command)

    if media_pause_plan:
        add_task(command, media_pause_plan)
        return run_engine_step()

    navigation_scroll_plan = normalize_navigation_scroll_goal_plan(command)

    if navigation_scroll_plan:
        add_task(command, navigation_scroll_plan)
        return run_engine_step()

    navigation_back_plan = normalize_navigation_back_goal_plan(command)

    if navigation_back_plan:
        add_task(command, navigation_back_plan)
        return run_engine_step()

    navigation_home_plan = normalize_navigation_home_goal_plan(command)

    if navigation_home_plan:
        add_task(command, navigation_home_plan)
        return run_engine_step()

    app_ui_observe_plan = normalize_app_ui_observe_goal_plan(command)

    if app_ui_observe_plan:
        add_task(command, app_ui_observe_plan)
        return run_engine_step()

    app_ui_observe_plan_first = normalize_app_ui_observe_goal_plan(command)

    if app_ui_observe_plan_first:
        add_task(command, app_ui_observe_plan_first)
        return run_engine_step()

    target_observe_plan = normalize_observe_target_tab_goal_plan(command)

    if target_observe_plan:
        add_task(command, target_observe_plan)
        return run_engine_step()

    navigation_observe_plan = normalize_navigation_observe_goal_plan(command)

    if navigation_observe_plan:
        add_task(command, navigation_observe_plan)
        return run_engine_step()

    app_ui_choice_open_plan = normalize_app_ui_choice_open_goal_plan(command)

    if app_ui_choice_open_plan:
        add_task(command, app_ui_choice_open_plan)
        return run_engine_step()

    ui_choice_open_plan = normalize_ui_choice_open_goal_plan(command)

    if ui_choice_open_plan:
        add_task(command, ui_choice_open_plan)
        return run_engine_step()

    ui_choice_list_plan = normalize_ui_choice_list_goal_plan(command)

    if ui_choice_list_plan:
        add_task(command, ui_choice_list_plan)
        return run_engine_step()

    exact_click_plan = normalize_exact_click_goal_plan(command)

    if exact_click_plan:
        add_task(command, exact_click_plan)
        return run_engine_step()

    read_page_plan = normalize_read_page_goal_plan(command)

    if read_page_plan:
        add_task(command, read_page_plan)
        return run_engine_step()

    context = build_context(command)
    decision = llm_decide(context)

    if isinstance(decision, dict) and "steps" in decision:
        plan = {
            "goal": command,
            "steps": decision["steps"]
        }
    else:
        plan = {
            "goal": command,
            "steps": [
                {
                    "action": "run_shell",
                    "command": "echo 'llm_decide failed'",
                    "text": "",
                    "url": ""
                }
            ],
            "decision_error": decision
        }

    add_task(command, plan)

    return run_engine_step()


def run_engine_step():

    sync_memory()

    tasks = load_tasks()

    for task in reversed(tasks):
        if task.get("status") == "created":
            try:
                plan = task.get("plan", {})
                steps = plan.get("steps", [])

                executable_actions = {
                    "chrome_open_url",
                    "chrome_get_active_title",
                    # NOVA_LEGACY_ENGINE_EXECUTABLES_RECONNECT_V1
                    "chrome_get_active_url",
                    "chrome_list_tabs",
                    "focus_chrome_tab_containing",
                    "chrome_get_page_text",
                    "chrome_click_text",
                    "chrome_click_first_youtube_video",
                    "chrome_click_first_google_result",
                    "chrome_click_youtube_best_result",
                    "chrome_open_youtube_best_watch_url",
                    "chrome_list_youtube_watch_candidates",
                    "chrome_open_youtube_choice",
                    "chrome_verify_youtube_video_started",
                                        "chrome_pause_media",
"chrome_pause_youtube_video",
                    "chrome_fill_chatgpt_input",
                    "chrome_fill_active_or_first_input",
                    "chrome_submit_chatgpt",
                    "press_enter_key",
                    "chrome_get_last_assistant_message",
                    "observe_chrome",
                    "run_shell",
                    "write_file",
                    "create_project",
                    # NOVA_LEGACY_ENGINE_CREATE_PROJECT_FOLDER_EXECUTABLE_FIX_V1
                    "create_project_folder",
                    "open_vscode",
                    "open_file_in_vscode",
                    "save_current_file_in_vscode",
                    "read_file",
                    "list_workspace",
                    "open_app",
                    "open_url",
                                    "get_weather_forecast",
                                    # NOVA_PACKAGE_INVENTORY_EXECUTABLE_ACTIONS_V1_9_6
                                    "list_nova_packages",
                                    "get_nova_package",
                                    "list_nova_package_tools",
                    "chrome_list_ui_choices",
                    "chrome_open_ui_choice",
                    "chrome_open_ui_choice_and_observe",
                    "chrome_focus_or_open_target_and_observe",
                    "observe_active_context",
        "chrome_list_visible_ui_choices",
                    "chrome_scroll_and_observe",
                    "chrome_navigation_back",
                    "chrome_navigation_home",
                    "app_list_visible_ui_choices",
                    "app_open_ui_choice_and_observe",
                    "chrome_resume_media",
                    "chrome_resume_media_and_observe",
}

                has_structured = any(
                    isinstance(s, dict)
                    and s.get("action") in executable_actions
                    for s in steps
                )

                if has_structured:
                    log_execution("structured_plan_start", task)
                    result = execute_structured_plan(task)
                    log_execution("structured_plan_end", result)
                else:
                    result = process_task(task)

                if isinstance(result, dict) and result.get("status") == "needs_replanning":
                    log_execution("auto_replanning_start", result)
                    result = auto_replan_task(task, result)
                    log_execution("auto_replanning_end", result)

                    if isinstance(result, dict) and result.get("status") == "needs_replanning":
                        task["status"] = "needs_replanning"
                    else:
                        task["status"] = "done"
                else:
                    task["status"] = "done"

                task["result"] = result
                save_memory()
            except Exception as e:
                task["status"] = "error"
                task["error"] = str(e)

            save_tasks(tasks)

            return {
                "status": task.get("status"),
                "goal": task.get("goal", ""),
                "result": task.get("result", task.get("error", ""))
            }

    return {
        "status": "idle",
        "message": "Aucune tâche créée à exécuter."
    }

def planner(goal):

    goal = goal.lower()

    steps = []

    if "flask" in goal:
        steps = [
            {"action": "create_project", "name": "flask_app"},
            {"action": "write_file", "file": "flask_app/app.py"},
            {"action": "write_file", "file": "flask_app/requirements.txt"},
            {"action": "run_shell", "command": "pip install flask"}
        ]

    elif "site" in goal or "web" in goal:
        steps = [
            {"action": "create_project", "name": "web_app"},
            {"action": "write_file", "file": "web_app/index.html"}
        ]

    else:
        steps = [
            {"action": "run_shell", "command": "echo 'no plan found'"}
        ]

    return steps


def build_task_chain(task):

    goal = task.get("goal", "")
    steps = adaptive_planner(goal)

    chained = []

    for s in steps:
        chained.append({
            "goal": goal,
            "step": s,
            "status": "pending"
        })

    return chained



def _nova_norm_intent(value):
    import unicodedata

    text = unicodedata.normalize("NFD", str(value or ""))
    text = "".join(
        ch for ch in text
        if unicodedata.category(ch) != "Mn"
    )

    return (
        text
        .replace("’", "'")
        .replace("–", "-")
        .replace("—", "-")
        .lower()
        .strip()
    )


def should_rewrite_chrome_click_to_youtube_first_video(task, step):
    """Convertit l'intention "première vidéo" en action YouTube dédiée.

    Sans ce guard, le moteur cherche littéralement le texte "Première vidéo"
    dans le DOM, ce qui échoue sur YouTube.
    """
    try:
        if str(step.get("action", "")).lower() != "chrome_click_text":
            return False

        target = _nova_norm_intent(
            step.get("text", "")
            or step.get("command", "")
            or ""
        )

        first_video_requested = (
            (
                "premiere" in target
                or "premier" in target
                or "1ere" in target
                or "1er" in target
                or "first" in target
            )
            and "video" in target
        )

        if not first_video_requested:
            return False

        import json

        context = _nova_norm_intent(
            str(task.get("goal", ""))
            + " "
            + json.dumps(task.get("plan", {}), ensure_ascii=False)
        )

        return (
            "youtube" in context
            or "youtu.be" in context
            or "youtube.com" in context
        )

    except Exception:
        return False


def should_rewrite_chrome_click_to_google_first_result(task, step):
    """Convertit l'intention 'premier résultat Google' en action dédiée."""
    try:
        if str(step.get("action", "")).lower() != "chrome_click_text":
            return False

        import json

        target = _nova_norm_intent(
            step.get("text", "")
            or step.get("command", "")
            or ""
        )

        context = _nova_norm_intent(
            str(task.get("goal", ""))
            + " "
            + json.dumps(task.get("plan", {}), ensure_ascii=False)
        )

        asks_first_result = (
            "premier resultat" in context
            or "1er resultat" in context
            or "1ere resultat" in context
            or "first result" in context
        )

        google_context = (
            "google" in context
            or "google.com/search" in context
            or "recherche google" in context
        )

        if not asks_first_result or not google_context:
            return False

        return (
            not target
            or "premier resultat" in target
            or "1er resultat" in target
            or "first result" in target
            or len(target) <= 3
        )

    except Exception:
        return False



def nova_adaptive_wait_after_chrome_open_url(step=None):
    """Attend intelligemment après chrome_open_url.

    Objectif :
    - ne plus bloquer systématiquement 10 secondes ;
    - ne pas observer trop tôt si la connexion est lente ;
    - sortir dès que le DOM Chrome est exploitable.
    """
    import os
    import time

    try:
        max_wait = float(os.getenv("NOVA_CHROME_OPEN_MAX_WAIT", "18"))
    except Exception:
        max_wait = 18.0

    try:
        min_wait = float(os.getenv("NOVA_CHROME_OPEN_MIN_WAIT", "1.0"))
    except Exception:
        min_wait = 1.0

    max_wait = max(1.0, min(max_wait, 45.0))
    min_wait = max(0.0, min(min_wait, max_wait))

    started = time.perf_counter()

    if min_wait > 0:
        time.sleep(min_wait)

    ready_result = ""

    try:
        from tools.chrome_dom_tools import chrome_wait_for_dom_ready

        remaining = max(0.5, max_wait - (time.perf_counter() - started))
        ready_result = str(chrome_wait_for_dom_ready(timeout=remaining) or "")
    except Exception as e:
        ready_result = "CHROME_DOM_READY_WAIT_ERROR:" + str(e)

    last_url = ""
    last_title = ""

    while (time.perf_counter() - started) < max_wait:
        try:
            from tools.browser_tools import chrome_get_active_url, chrome_get_active_title

            last_url = str(chrome_get_active_url() or "").strip()
            last_title = str(chrome_get_active_title() or "").strip()

            bad_url = (
                not last_url
                or "Aucune fenêtre Chrome active" in last_url
                or last_url.startswith("about:blank")
            )

            bad_title = (
                not last_title
                or "Aucune fenêtre Chrome active" in last_title
            )

            if not bad_url and not bad_title:
                return {
                    "status": "CHROME_ADAPTIVE_WAIT_READY",
                    "elapsed": round(time.perf_counter() - started, 3),
                    "url": last_url,
                    "title": last_title,
                    "dom_ready": ready_result,
                }

        except Exception as e:
            last_title = "TITLE_CHECK_ERROR:" + str(e)

        time.sleep(0.4)

    return {
        "status": "CHROME_ADAPTIVE_WAIT_TIMEOUT",
        "elapsed": round(time.perf_counter() - started, 3),
        "url": last_url,
        "title": last_title,
        "dom_ready": ready_result,
    }


def execute_structured_plan(task):

    plan = task.get("plan", {})
    steps = plan.get("steps", [])

    if not steps:
        return {
            "status": "no_steps",
            "task": task
        }

    results = []

    for raw_step in steps:

        executable = None

        action = raw_step.get("action", "").lower()

        if should_rewrite_chrome_click_to_youtube_first_video(task, raw_step):
            raw_step = dict(raw_step)
            raw_step["action"] = "chrome_click_first_youtube_video"
            raw_step["text"] = ""
            action = "chrome_click_first_youtube_video"

        if should_rewrite_chrome_click_to_google_first_result(task, raw_step):
            raw_step = dict(raw_step)
            raw_step["action"] = "chrome_click_first_google_result"
            raw_step["text"] = ""
            action = "chrome_click_first_google_result"

        try:
            from tools.desktop_context_tools import get_frontmost_app

            goal_text = str(task.get("goal", "") or "").lower()
            desktop_context = get_frontmost_app()
            desktop_page_type = desktop_context.get("page_type", "unknown")

            explicit_browser_terms = [
                "chrome",
                "onglet",
                "navigateur",
                "page web",
                "site web",
                "url",
                "chatgpt",
                "wordpress"
            ]

            chrome_like_actions = {
                "chrome_open_url",
                "chrome_get_active_title",
                "chrome_list_tabs",
                "focus_chrome_tab_containing",
                "chrome_get_page_text",
                "chrome_click_text",
                "chrome_click_first_youtube_video",
                "chrome_fill_chatgpt_input",
                "chrome_fill_active_or_first_input",
                "chrome_submit_chatgpt",
                "chrome_get_last_assistant_message",
                "observe_chrome",
                "press_enter_key"
            }

            if (
                desktop_page_type == "terminal"
                and "terminal" in goal_text
                and action in chrome_like_actions
                and not any(term in goal_text for term in explicit_browser_terms)
            ):
                results.append({
                    "status": "goal_guard_blocked",
                    "reason": "terminal_goal_received_browser_action",
                    "desktop_context": desktop_context,
                    "step": raw_step
                })
                continue

            dev_goal_terms = [
                "python",
                "application",
                "script",
                "programme",
                "code",
                "calculatrice",
                ".py",
                "vscode",
                "vs code"
            ]

            if (
                action == "chrome_fill_chatgpt_input"
                and any(term in goal_text for term in dev_goal_terms)
                and not any(term in goal_text for term in explicit_browser_terms)
            ):
                results.append({
                    "status": "goal_guard_blocked",
                    "reason": "dev_goal_received_chatgpt_fill_action",
                    "desktop_context": desktop_context,
                    "step": raw_step
                })
                continue

            chatgpt_actions = {
                "chrome_fill_chatgpt_input",
                "chrome_submit_chatgpt",
                "chrome_get_last_assistant_message"
            }

            if action in chatgpt_actions and not _nova_allows_chatgpt(goal_text):
                remember_user_feedback_memory(
                    "chatgpt_action_blocked",
                    task.get("goal", ""),
                    {
                        "blocked_action": action,
                        "rule": "chatgpt_explicit_only"
                    }
                )

                results.append({
                    "step": {
                        "action": "run_shell",
                        "command": "printf '%s\\n' 'ChatGPT bloqué : utilisation interdite sans demande explicite.'",
                        "voice_result": True,
                        "voice_direct": True
                    },
                    "result": "ChatGPT bloqué : utilisation interdite sans demande explicite.",
                    "guard": "chatgpt_explicit_only_guard_v1"
                })
                continue

            app_target = str(
                raw_step.get("app_name")
                or raw_step.get("text")
                or raw_step.get("command")
                or ""
            ).lower()

            if (
                desktop_page_type == "terminal"
                and "terminal" in goal_text
                and "analyse" in goal_text
                and action == "open_app"
                and "terminal" in app_target
            ):
                results.append({
                    "status": "goal_guard_blocked",
                    "reason": "terminal_analysis_received_open_terminal_action",
                    "desktop_context": desktop_context,
                    "step": raw_step
                })
                continue

        except Exception as e:
            results.append({
                "status": "goal_guard_error",
                "error": str(e),
                "step": raw_step
            })
            continue

        if action == "chrome_open_url":
            executable = raw_step

        elif action == "chrome_get_active_title":
            executable = raw_step

        # NOVA_LEGACY_ENGINE_STRUCTURED_RECONNECT_V1
        elif action == "chrome_get_active_url":
            executable = raw_step

        elif action == "chrome_list_tabs":
            executable = raw_step

        elif action == "focus_chrome_tab_containing":
            executable = raw_step

        elif action == "chrome_get_page_text":
            executable = raw_step

        elif action == "observe_chrome":
            executable = raw_step

        elif action == "chrome_submit_chatgpt":
            executable = raw_step

        elif action == "press_enter_key":
            executable = raw_step

        elif action == "chrome_get_last_assistant_message":
            executable = raw_step

        elif action == "chrome_fill_chatgpt_input":
            executable = raw_step

        elif action == "chrome_fill_active_or_first_input":
            executable = raw_step

        elif action == "chrome_click_text":
            executable = raw_step

        elif action == "chrome_click_first_youtube_video":
            executable = raw_step

        elif action == "chrome_click_youtube_best_result":
            executable = raw_step

        elif action == "chrome_open_youtube_best_watch_url":
            executable = raw_step

        elif action == "chrome_list_youtube_watch_candidates":
            executable = raw_step

        elif action == "chrome_open_youtube_choice":
            executable = raw_step

        elif action == "chrome_list_ui_choices":
            executable = raw_step

        elif action == "chrome_open_ui_choice":
            executable = raw_step

        elif action == "chrome_open_ui_choice_and_observe":
            executable = raw_step

        elif action == "chrome_focus_or_open_target_and_observe":
            executable = raw_step

        elif action == "observe_active_context":
            executable = raw_step

        elif action == "chrome_list_visible_ui_choices":
            executable = raw_step

        elif action == "chrome_scroll_and_observe":
            executable = raw_step

        elif action == "chrome_navigation_back":
            executable = raw_step

        elif action == "chrome_navigation_home":
            executable = raw_step

        elif action == "chrome_verify_youtube_video_started":
            executable = raw_step

        elif action == "chrome_pause_media":
            executable = raw_step

        elif action == "chrome_pause_youtube_video":
            executable = raw_step

        elif action == "chrome_resume_media":
            executable = raw_step

        elif action == "chrome_resume_media_and_observe":
            executable = raw_step

        elif action == "chrome_click_first_google_result":
            executable = raw_step

        elif action == "run_shell":
            if not str(raw_step.get("command", "")).strip():
                results.append({
                    "status": "ignored_empty_shell_command",
                    "step": raw_step
                })
                continue
            executable = raw_step

        elif action == "write_file":
            executable = raw_step

        elif action == "create_project":
            if not raw_step.get("name"):
                raw_step["name"] = (
                    raw_step.get("app_name")
                    or raw_step.get("text")
                    or raw_step.get("command")
                    or "auto_project"
                )
            executable = raw_step

        elif action == "create_project_folder":
            if not raw_step.get("name"):
                raw_step["name"] = (
                    raw_step.get("app_name")
                    or raw_step.get("text")
                    or raw_step.get("command")
                    or "auto_project"
                )
            executable = raw_step

        elif action == "open_vscode":
            executable = raw_step

        elif action == "open_file_in_vscode":
            if not raw_step.get("path"):
                raw_step["path"] = raw_step.get("text") or raw_step.get("file")
            executable = raw_step

        elif action == "save_current_file_in_vscode":
            executable = raw_step

        elif action == "read_file":
            executable = raw_step

        elif action == "list_workspace":
            executable = raw_step

        elif action == "open_app":
            if not raw_step.get("app_name"):
                raw_step["app_name"] = raw_step.get("command") or raw_step.get("text")

            app_name = str(raw_step.get("app_name") or "").strip()
            if app_name.startswith("open -a"):
                match = re.search(r'open\s+-a\s+"?([^"]+)"?', app_name)
                if match:
                    raw_step["app_name"] = match.group(1).strip()

            executable = raw_step

        elif action == "open_url":
            executable = raw_step

        # NOVA_PACKAGE_INVENTORY_STRUCTURED_EXECUTION_V1_9_6
        elif action in {
            "list_nova_packages",
            "get_nova_package",
            "list_nova_package_tools",
        }:
            executable = raw_step

        elif action == "get_weather_forecast":
            executable = raw_step

        elif action == "app_list_visible_ui_choices":
            executable = raw_step

        elif action == "app_open_ui_choice_and_observe":
            executable = raw_step

        if not executable:
            results.append({
                "status": "ignored_non_executable_step",
                "step": raw_step
            })
            continue

        executable = dict(executable)

        if _nova_is_observation_first_action(action):
            executable["execution_policy"] = "observation_first"

        is_internal_auto_resume_step = (
            executable.get("action") == "run_shell"
            and "AUTO_RESUME_" in str(executable.get("command", ""))
        )

        if not is_internal_auto_resume_step:
            update_working_memory(
                task.get("goal", ""),
                executable.get("action", "")
            )

        result = safe_execute(executable)

        if executable.get("action") == "chrome_open_url":
            nova_adaptive_wait_after_chrome_open_url(executable)

        if executable.get("action") == "chrome_submit_chatgpt":
            import time
            time.sleep(10)

        try:
            from tools.app_profile_tools import (
                get_active_chrome_tab_profile,
                save_chrome_tab_profile,
                get_active_app_session_profile,
                save_app_session_profile
            )

            if not is_internal_auto_resume_step:
                profile = get_active_chrome_tab_profile()
                if isinstance(profile, dict) and profile.get("status") == "ok":
                    profile["last_action"] = executable.get("action", "")
                    profile["last_success"] = validate_result(result)
                    profile["resume_hint"] = working_memory.get("resume_hint", "")
                    save_chrome_tab_profile(profile)

                app_session = get_active_app_session_profile()
                if isinstance(app_session, dict) and app_session.get("status") == "ok":
                    app_session["last_action"] = executable.get("action", "")
                    app_session["last_success"] = validate_result(result)
                    app_session["resume_hint"] = working_memory.get("resume_hint", "")
                    save_app_session_profile(app_session)

        except Exception:
            pass

        log_step_result(executable, result)
        save_memory()

        runtime_evaluation = evaluate_runtime_result(executable, result)

        result_entry = {
            "step": executable,
            "result": result
        }

        if runtime_evaluation is not None:
            result_entry["runtime_evaluation"] = runtime_evaluation

        results.append(result_entry)

        if (
            isinstance(runtime_evaluation, dict)
            and runtime_evaluation.get("runtime_success") is False
            and runtime_evaluation.get("can_auto_repair") is True
            and runtime_evaluation.get("repair_strategy") == "pip_install"
            and runtime_evaluation.get("pip_package")
        ):
            pip_package = str(runtime_evaluation.get("pip_package", "")).strip()

            repair_step = {
                "action": "run_shell",
                "command": "python3 -m pip install " + pip_package,
                "text": "",
                "auto_repair": True,
                "repair_for": executable.get("command", "")
            }

            repair_result = safe_execute(repair_step)

            results.append({
                "step": repair_step,
                "result": repair_result,
                "auto_repair": True
            })

            if validate_result(repair_result):
                retest_step = dict(executable)
                retest_step["auto_retest_after_repair"] = True

                retest_result = safe_execute(retest_step)
                retest_runtime_evaluation = evaluate_runtime_result(retest_step, retest_result)

                retest_entry = {
                    "step": retest_step,
                    "result": retest_result,
                    "auto_retest_after_repair": True
                }

                if retest_runtime_evaluation is not None:
                    retest_entry["runtime_evaluation"] = retest_runtime_evaluation

                    memory_result = remember_runtime_repair_success(
                        runtime_evaluation,
                        repair_step,
                        repair_result,
                        retest_runtime_evaluation
                    )
                    if memory_result is not None:
                        retest_entry["runtime_memory"] = memory_result

                results.append(retest_entry)

    task_goal_text = str(task.get("goal", "") or "").lower()
    dev_goal_terms = [
        "python",
        "application",
        "script",
        "programme",
        "code",
        "calculatrice",
        ".py",
        "vscode",
        "vs code"
    ]

    executed_actions = [
        item.get("step", {}).get("action", "")
        for item in results
        if isinstance(item, dict)
    ]

    is_dev_goal = any(term in task_goal_text for term in dev_goal_terms)

    for item in results:
        if not isinstance(item, dict):
            continue

        runtime_evaluation = item.get("runtime_evaluation")
        if not isinstance(runtime_evaluation, dict):
            continue

        if (
            item.get("auto_retest_after_repair") is True
            and runtime_evaluation.get("runtime_success") is True
        ):
            return {
                "status": "structured_plan_executed",
                "auto_repair_success": True,
                "steps_analysis": annotate_steps_with_scores(steps),
                "results": results
            }

    for item in results:
        if not isinstance(item, dict):
            continue

        runtime_evaluation = item.get("runtime_evaluation")
        if not isinstance(runtime_evaluation, dict):
            continue

        if runtime_evaluation.get("runtime_success") is False:
            return {
                "status": "needs_replanning",
                "reason": "python_runtime_test_failed",
                "runtime_error_type": runtime_evaluation.get("error_type", ""),
                "goal": task.get("goal", ""),
                "steps_analysis": annotate_steps_with_scores(steps),
                "results": results
            }

        if runtime_evaluation.get("runtime_success") is True:
            return {
                "status": "structured_plan_executed",
                "steps_analysis": annotate_steps_with_scores(steps),
                "results": results
            }

    read_only_dev_goal_terms = [
        "lis",
        "lire",
        "lis-moi",
        "lis moi",
        "affiche",
        "montre",
        "read",
        "ouvrir le fichier",
        "ouvre le fichier",
    ]

    is_read_only_dev_goal = any(
        term in task_goal_text
        for term in read_only_dev_goal_terms
    )

    browser_only_actions = {
        "open_app",
        "open_url",
        "chrome_open_url",
        "chrome_get_page_text",
        "chrome_list_visible_ui_choices",
        "observe_active_context",
        "chrome_scroll_and_observe",
        "chrome_navigation_back",
        "chrome_navigation_home",
        "chrome_open_ui_choice_and_observe",
        "app_list_visible_ui_choices",
        "app_open_ui_choice_and_observe",
    }

    is_browser_only_goal = (
        bool(executed_actions)
        and all(action in browser_only_actions for action in executed_actions)
    )

    explicit_web_goal_terms = [
        "ouvre http",
        "ouvrir http",
        "ouvre https",
        "ouvrir https",
        "recherche",
        "cherche",
        "google",
        "youtube",
        "site",
        "url",
        "page web",
        "navigateur",
        "chrome",
    ]

    is_explicit_web_goal = any(term in task_goal_text for term in explicit_web_goal_terms)

    if (
        is_dev_goal
        and not is_read_only_dev_goal
        and not is_browser_only_goal
        and not is_explicit_web_goal
        and "write_file" not in executed_actions
        and "open_file_in_vscode" not in executed_actions
    ):
        return {
            "status": "needs_replanning",
            "reason": "dev_goal_without_code_write",
            "goal": task.get("goal", ""),
            "steps_analysis": annotate_steps_with_scores(steps),
            "results": results
        }

    has_python_write = False
    has_python_compile = False
    has_python_runtime_test = False
    has_path_guard_error = False

    for item in results:
        if not isinstance(item, dict):
            continue

        step = item.get("step", {})
        if not isinstance(step, dict):
            continue

        action = step.get("action", "")

        if action == "write_file":
            path_value = str(step.get("path", "") or step.get("file", ""))
            if path_value.endswith(".py"):
                has_python_write = True

            if step.get("path_guard_error"):
                has_path_guard_error = True

        if action == "run_shell":
            command_value = str(step.get("command", ""))
            if "python3 -m py_compile" in command_value or "python -m py_compile" in command_value:
                has_python_compile = True

            if (
                ".py" in command_value
                and "py_compile" not in command_value
                and ("python3 " in command_value or "python " in command_value)
            ):
                has_python_runtime_test = True

    if is_dev_goal and has_path_guard_error:
        return {
            "status": "needs_replanning",
            "reason": "write_file_path_guard_error",
            "goal": task.get("goal", ""),
            "steps_analysis": annotate_steps_with_scores(steps),
            "results": results
        }

    if is_dev_goal and has_python_write and not has_python_compile:
        return {
            "status": "needs_replanning",
            "reason": "python_write_without_py_compile",
            "goal": task.get("goal", ""),
            "steps_analysis": annotate_steps_with_scores(steps),
            "results": results
        }

    if is_dev_goal and has_python_write and has_python_compile and not has_python_runtime_test:
        return {
            "status": "needs_replanning",
            "reason": "python_write_without_runtime_test",
            "goal": task.get("goal", ""),
            "steps_analysis": annotate_steps_with_scores(steps),
            "results": results
        }

    return {
        "status": "structured_plan_executed",
        "steps_analysis": annotate_steps_with_scores(steps),
        "results": results
    }


def validate_result(result):

    if result is None:
        return False

    if isinstance(result, str):
        lowered = result.lower()

        failure_markers = [
            "error",
            "erreur",
            "failed",
            "failure",
            "timeout",
            "no such file or directory",
            "command not found",
            "permission denied",
            "operation not permitted",
            "not a directory",
            "is a directory",
            "syntax error",
            "traceback",
            "element_not_found",
            "input_not_found",
            "cdp_error",
            "chrome_engine_error",
        ]

        for line in lowered.splitlines():
            stripped = line.strip()

            if not stripped:
                continue

            for marker in failure_markers:
                if stripped.startswith(marker) or stripped.startswith("error:") or stripped.startswith("erreur:"):
                    return False

    if isinstance(result, dict):
        last_result = str(result.get("last_result", "") or "")
        lowered_last_result = last_result.lower()

        if (
            "requirement already satisfied" in lowered_last_result
            or "successfully installed" in lowered_last_result
        ):
            return True

        status = str(result.get("status", "")).lower()

        if status in ["failed", "error", "timeout", "blocked_by_simulation", "unknown_action"]:
            return False

    return True


def remember_runtime_repair_success(runtime_evaluation, repair_step, repair_result, retest_runtime_evaluation):
    if not isinstance(runtime_evaluation, dict):
        return None

    if not isinstance(retest_runtime_evaluation, dict):
        return None

    if retest_runtime_evaluation.get("runtime_success") is not True:
        return None

    missing_module = str(runtime_evaluation.get("missing_module", "") or "").strip()
    pip_package = str(runtime_evaluation.get("pip_package", "") or "").strip()

    if not missing_module or not pip_package:
        return None

    try:
        from pathlib import Path
        from datetime import datetime

        root = Path(__file__).resolve().parents[1]
        memory_dir = root / "memory"
        memory_file = memory_dir / "runtime_repair_memory.json"

        memory_dir.mkdir(parents=True, exist_ok=True)

        data = {}

        if memory_file.exists():
            try:
                loaded = json.loads(memory_file.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    data = loaded
            except Exception:
                data = {}

        key = "python_module:" + missing_module
        previous = data.get(key, {})

        if isinstance(previous, dict):
            success_count = int(previous.get("success_count", 0) or 0) + 1
        else:
            success_count = 1

        repair_output = ""
        source_repair_status = ""

        if isinstance(repair_result, dict):
            source_repair_status = str(repair_result.get("status", "") or "")
            repair_output = str(
                repair_result.get("last_result", "")
                or repair_result.get("result", "")
                or repair_result.get("error", "")
                or repair_result
            )
        else:
            repair_output = str(repair_result)

        lowered_repair_output = repair_output.lower()

        repair_success_detected = (
            "requirement already satisfied" in lowered_repair_output
            or "successfully installed" in lowered_repair_output
        )

        repair_output_has_warning = (
            "[notice]" in lowered_repair_output
            or "warning" in lowered_repair_output
            or "erreur:" in lowered_repair_output
        )

        normalized_repair_status = "success" if repair_success_detected else (source_repair_status or "unknown")

        data[key] = {
            "type": "missing_dependency",
            "module": missing_module,
            "pip_package": pip_package,
            "repair_strategy": runtime_evaluation.get("repair_strategy", ""),
            "repair_command": str(repair_step.get("command", "") or "") if isinstance(repair_step, dict) else "",
            "repair_for": str(repair_step.get("repair_for", "") or "") if isinstance(repair_step, dict) else "",
            "repair_status": normalized_repair_status,
            "source_repair_status": source_repair_status,
            "repair_output_has_warning": repair_output_has_warning,
            "success_count": success_count,
            "last_success_at": datetime.now().isoformat(),
            "last_repair_result_preview": repair_output[:500]
        }

        memory_file.write_text(
            json.dumps(data, indent=2, ensure_ascii=False),
            encoding="utf-8"
        )

        return {
            "status": "runtime_repair_memory_saved",
            "module": missing_module,
            "pip_package": pip_package,
            "success_count": success_count,
            "repair_status": normalized_repair_status,
            "repair_output_has_warning": repair_output_has_warning
        }

    except Exception as e:
        return {
            "status": "runtime_repair_memory_error",
            "error": str(e)
        }



def classify_missing_dependency(module_name):
    module_name = str(module_name or "").strip().strip("'\"")

    if not module_name:
        return {
            "can_auto_repair": False,
            "repair_strategy": "unknown",
            "pip_package": "",
            "reason": "module_name_empty"
        }

    try:
        from pathlib import Path
        import re

        root = Path(__file__).resolve().parents[1]
        memory_file = root / "memory" / "runtime_repair_memory.json"
        memory_key = "python_module:" + module_name

        if memory_file.exists():
            loaded = json.loads(memory_file.read_text(encoding="utf-8"))

            if isinstance(loaded, dict):
                memory_entry = loaded.get(memory_key, {})

                if isinstance(memory_entry, dict):
                    pip_package = str(memory_entry.get("pip_package", "") or "").strip()
                    success_count = int(memory_entry.get("success_count", 0) or 0)
                    memory_type = str(memory_entry.get("type", "") or "").strip()
                    memory_module = str(memory_entry.get("module", "") or "").strip()
                    memory_repair_strategy = str(memory_entry.get("repair_strategy", "") or "").strip()
                    memory_repair_status = str(memory_entry.get("repair_status", "") or "").strip()

                    if (
                        memory_type == "missing_dependency"
                        and memory_module == module_name
                        and memory_repair_strategy == "pip_install"
                        and memory_repair_status == "success"
                        and pip_package
                        and success_count > 0
                        and re.match(r"^[A-Za-z0-9_.-]+$", pip_package)
                    ):
                        return {
                            "can_auto_repair": True,
                            "repair_strategy": "pip_install",
                            "pip_package": pip_package,
                            "reason": "runtime_memory_known_repair",
                            "memory_success_count": success_count,
                            "memory_last_success_at": memory_entry.get("last_success_at", ""),
                            "memory_repair_status": memory_repair_status
                        }
    except Exception:
        pass

    known_pip_packages = {
        "flask": "flask",
        "requests": "requests",
        "dotenv": "python-dotenv",
        "bs4": "beautifulsoup4",
        "beautifulsoup4": "beautifulsoup4",
        "PIL": "pillow",
        "pillow": "pillow",
        "numpy": "numpy",
        "pandas": "pandas",
        "yaml": "pyyaml",
        "cv2": "opencv-python",
        "openai": "openai",
        "fastapi": "fastapi",
        "uvicorn": "uvicorn",
    }

    if module_name in known_pip_packages:
        return {
            "can_auto_repair": True,
            "repair_strategy": "pip_install",
            "pip_package": known_pip_packages[module_name],
            "reason": "known_pip_dependency"
        }

    if module_name.startswith(".") or module_name.startswith("_"):
        return {
            "can_auto_repair": False,
            "repair_strategy": "local_or_unknown_module",
            "pip_package": "",
            "reason": "module_looks_local_or_private"
        }

    if "test" in module_name or "inexistant" in module_name or "nova" in module_name:
        return {
            "can_auto_repair": False,
            "repair_strategy": "local_or_unknown_module",
            "pip_package": "",
            "reason": "module_looks_artificial_or_project_specific"
        }

    return {
        "can_auto_repair": False,
        "repair_strategy": "local_or_unknown_module",
        "pip_package": "",
        "reason": "unknown_dependency_not_allowlisted"
    }


def evaluate_runtime_result(step, result):
    if not isinstance(step, dict):
        return None

    if step.get("action") != "run_shell":
        return None

    command = str(step.get("command", "") or "")

    if ".py" not in command:
        return None

    if "py_compile" in command:
        return None

    if "python3 " not in command and "python " not in command:
        return None

    if isinstance(result, dict):
        output = str(result.get("last_result", "") or result.get("error", "") or result)
    else:
        output = "" if result is None else str(result)

    lowered = output.lower()

    if "modulenotfounderror" in lowered:
        missing_module = ""
        marker = "no module named"
        if marker in lowered:
            missing_module = lowered.split(marker, 1)[1].strip().strip("'\"").split()[0].strip("'\"")
        dependency_classification = classify_missing_dependency(missing_module)

        return {
            "runtime_success": False,
            "error_type": "missing_dependency",
            "missing_module": missing_module,
            "can_auto_repair": dependency_classification.get("can_auto_repair", False),
            "repair_strategy": dependency_classification.get("repair_strategy", ""),
            "pip_package": dependency_classification.get("pip_package", ""),
            "repair_reason": dependency_classification.get("reason", ""),
            "summary": "Dépendance Python manquante pendant le test runtime."
        }

    if "syntaxerror" in lowered:
        return {
            "runtime_success": False,
            "error_type": "syntax_error",
            "summary": "Erreur de syntaxe détectée pendant le test runtime."
        }

    if "traceback" in lowered:
        return {
            "runtime_success": False,
            "error_type": "runtime_exception",
            "summary": "Exception Python détectée pendant le test runtime."
        }

    if not output.strip():
        return {
            "runtime_success": False,
            "error_type": "empty_output",
            "summary": "Le test runtime n'a produit aucune sortie observable."
        }

    return {
        "runtime_success": True,
        "error_type": "",
        "summary": "Test runtime exécuté sans erreur Python détectée."
    }


def retry_step(step, max_retry=2):

    attempt = 0
    last_result = None

    while attempt < max_retry:

        last_result = execute_step(step)

        if validate_result(last_result):
            return last_result

        attempt += 1

    failure = {
        "status": "failed",
        "step": step,
        "last_result": last_result
    }

    if step.get("action") == "chrome_click_text" and str(last_result).upper() == "ELEMENT_NOT_FOUND":
        try:
            from tools.chrome_dom_tools import observe_chrome
            observed = observe_chrome()
            elements = observed.get("elements", []) if isinstance(observed, dict) else []
            visible_texts = []

            for el in elements:
                txt = str(el.get("text", "")).strip()
                if txt:
                    visible_texts.append(txt)

            failure["recovery_hint"] = "element_not_found_observe_chrome"
            failure["visible_alternatives"] = visible_texts[:20]

            try:
                import difflib
                target = str(step.get("text", "")).strip()

                try:
                    from tools.app_profile_tools import find_known_recovery

                    page_type = get_active_profile_page_type()
                    known = find_known_recovery(page_type, step.get("action"), target)

                    if known:
                        known_candidate = dict(step)
                        known_candidate["text"] = known
                        known_result = execute_step(known_candidate)

                        failure["known_recovery_step"] = known_candidate
                        failure["known_recovery_result"] = known_result

                        if validate_result(known_result):
                            return {
                                "status": "recovered_from_memory",
                                "original_step": step,
                                "recovered_step": known_candidate,
                                "result": known_result
                            }
                except Exception as e:
                    failure["known_recovery_error"] = str(e)

                matches = difflib.get_close_matches(target, visible_texts, n=3, cutoff=0.55)
                failure["suggested_alternatives"] = matches

                if matches:
                    retry_candidate = dict(step)
                    retry_candidate["text"] = matches[0]
                    retry_result = execute_step(retry_candidate)

                    failure["auto_retry_step"] = retry_candidate
                    failure["auto_retry_result"] = retry_result

                    if validate_result(retry_result):
                        recovered = {
                            "status": "recovered",
                            "original_step": step,
                            "recovered_step": retry_candidate,
                            "result": retry_result,
                            "suggested_alternatives": matches
                        }

                        try:
                            from tools.app_profile_tools import record_app_recovery

                            page_type = get_active_profile_page_type()
                            record_app_recovery(page_type, step, retry_candidate, retry_result)
                        except Exception:
                            pass

                        return recovered
            except Exception as e:
                failure["suggestion_error"] = str(e)
        except Exception as e:
            failure["recovery_hint"] = "observe_chrome_failed"
            failure["recovery_error"] = str(e)

    return failure


def observe_active_context(context="", limit=80, session_guard=False):
    """Observe le contexte actif réel au lieu de basculer automatiquement vers Chrome."""
    import json
    from datetime import datetime

    try:
        from tools.desktop_context_tools import get_frontmost_app
        desktop_context = get_frontmost_app()
    except Exception as e:
        desktop_context = {
            "status": "error",
            "app_name": "",
            "page_type": "unknown",
            "error": str(e),
            "updated_at": datetime.now().isoformat()
        }

    app_name = str(desktop_context.get("app_name", "") or "")
    page_type = str(desktop_context.get("page_type", "") or "unknown").lower()

    # Session navigation explicite : on garde le comportement Chrome/session.
    if session_guard:
        from tools.chrome_dom_tools import chrome_list_visible_ui_choices
        raw = chrome_list_visible_ui_choices(
            context=context,
            timeout=8,
            limit=limit,
            session_guard=True
        )

        try:
            data = json.loads(str(raw))
        except Exception:
            data = {
                "status": "UI_CHOICES_RAW",
                "raw": str(raw)[:1000]
            }

        if isinstance(data, dict):
            data["context_router"] = "chrome_session"
            data["observed_app_context"] = desktop_context

        return json.dumps(data, ensure_ascii=False)

    # Chrome réel actif : DOM Chrome.
    if page_type == "chrome":
        from tools.chrome_dom_tools import chrome_list_visible_ui_choices
        raw = chrome_list_visible_ui_choices(
            context=context,
            timeout=8,
            limit=limit,
            session_guard=False
        )

        try:
            data = json.loads(str(raw))
        except Exception:
            data = {
                "status": "UI_CHOICES_RAW",
                "raw": str(raw)[:1000]
            }

        if isinstance(data, dict):
            data["context_router"] = "chrome_dom"
            data["observed_app_context"] = desktop_context

        return json.dumps(data, ensure_ascii=False)

    # Finder actif : observation Finder structurée.
    if page_type == "finder":
        try:
            from tools.finder_tools import finder_get_current_folder, finder_get_selection
            folder = str(finder_get_current_folder() or "").strip()
            selection = str(finder_get_selection() or "").strip()
        except Exception as e:
            folder = ""
            selection = ""
            finder_error = str(e)
        else:
            finder_error = ""

        lines = [
            "Contexte observé : Finder.",
            "Application active : " + (app_name or "Finder"),
        ]

        if folder:
            lines.append("Dossier courant : " + folder)

        if selection and selection != "NO_FINDER_SELECTION":
            lines.append("Sélection :")
            lines.append(selection)
        else:
            lines.append("Aucune sélection Finder détectée.")

        if finder_error:
            lines.append("Erreur Finder : " + finder_error)

        lines.append("")
        lines.append("Je ne bascule pas vers Chrome.")
        lines.append("Les choix Finder numérotés seront ajoutés seulement quand les actions Finder seront câblées.")

        return json.dumps({
            "status": "ACTIVE_CONTEXT_OBSERVED",
            "context_router": "finder",
            "app_name": app_name,
            "page_type": page_type,
            "folder": folder,
            "selection": selection,
            "error": finder_error,
            "display_text": "\n".join(lines),
            "created_at": datetime.now().isoformat()
        }, ensure_ascii=False)

    # Terminal actif : ne pas observer Chrome.
    if page_type == "terminal":
        display = "\n".join([
            "Contexte observé : Terminal.",
            "Application active : " + (app_name or "Terminal"),
            "",
            "Je ne bascule pas vers Chrome.",
            "Pour agir ici, donne une commande explicite : liste le workspace, exécute pwd, lis un fichier, lance un test."
        ])

        return json.dumps({
            "status": "ACTIVE_CONTEXT_OBSERVED",
            "context_router": "terminal",
            "app_name": app_name,
            "page_type": page_type,
            "display_text": display,
            "created_at": datetime.now().isoformat()
        }, ensure_ascii=False)

    # VS Code actif : observation minimale.
    if page_type == "vscode":
        display = "\n".join([
            "Contexte observé : VS Code.",
            "Application active : " + (app_name or "Visual Studio Code"),
            "",
            "Je ne bascule pas vers Chrome.",
            "L'observation fine du fichier/projet actif sera câblée dans le module VS Code."
        ])

        return json.dumps({
            "status": "ACTIVE_CONTEXT_OBSERVED",
            "context_router": "vscode",
            "app_name": app_name,
            "page_type": page_type,
            "display_text": display,
            "created_at": datetime.now().isoformat()
        }, ensure_ascii=False)

    # Application macOS générique : menus / boutons / champs via Accessibility.
    try:
        if page_type not in ("chrome", "finder", "terminal", "vscode"):
            from tools.app_ui_tools import app_list_visible_ui_choices
            return app_list_visible_ui_choices(
                context=context,
                limit=limit
            )
    except Exception:
        pass

    # Fallback universel : screenshot + OCR.
    try:
        from tools.vision_tools import screenshot_and_ocr
        observed = screenshot_and_ocr()
        ocr_text = str(observed.get("text", "") or "").strip()
        screenshot = str(observed.get("screenshot", "") or "")
    except Exception as e:
        ocr_text = ""
        screenshot = ""
        vision_error = str(e)
    else:
        vision_error = ""

    excerpt = ocr_text[:1800].strip()

    lines = [
        "Contexte observé : " + (app_name or "application inconnue") + ".",
        "Type détecté : " + page_type + ".",
        "",
        "Je ne bascule pas vers Chrome.",
    ]

    if excerpt:
        lines.append("Texte visible détecté :")
        lines.append(excerpt)
    else:
        lines.append("Aucun texte exploitable détecté par OCR.")

    if vision_error:
        lines.append("Erreur OCR : " + vision_error)

    return json.dumps({
        "status": "ACTIVE_CONTEXT_OBSERVED",
        "context_router": "vision_ocr",
        "app_name": app_name,
        "page_type": page_type,
        "screenshot": screenshot,
        "text": ocr_text,
        "error": vision_error,
        "display_text": "\n".join(lines),
        "created_at": datetime.now().isoformat()
    }, ensure_ascii=False)


def execute_step(step):

    action = step.get("action")


    if action == "get_weather_forecast":
        from tools.weather_tools import get_weather_forecast
        return get_weather_forecast(
            location=step.get("location", step.get("text", "")),
            date_label=step.get("date_label", "aujourd'hui")
        )

    # NOVA_PACKAGE_INVENTORY_EXECUTE_STEP_V1_9_6
    if action in {
        "list_nova_packages",
        "get_nova_package",
        "list_nova_package_tools",
    }:
        from tools.agent_tools import execute_tool
        return execute_tool(action, step)

    # NOVA_LEGACY_ENGINE_EXECUTE_STEP_RECONNECT_V1
    if action == "chrome_open_youtube_best_watch_url":
        from tools.chrome_dom_tools import chrome_open_youtube_best_watch_url
        return chrome_open_youtube_best_watch_url(
            text=step.get("text", ""),
            allow_shorts=step.get("allow_shorts", False),
            prefer_long=step.get("prefer_long", True),
            timeout=step.get("timeout", 10),
            exclude_previous=step.get("exclude_previous", False)
        )

    if action == "chrome_click_youtube_best_result":
        from tools.chrome_dom_tools import chrome_click_youtube_best_result
        return chrome_click_youtube_best_result(
            text=step.get("text", ""),
            allow_shorts=step.get("allow_shorts", False),
            prefer_long=step.get("prefer_long", True),
            timeout=step.get("timeout", 10),
            exclude_previous=step.get("exclude_previous", False)
        )

    if action == "chrome_list_youtube_watch_candidates":
        from tools.chrome_dom_tools import chrome_list_youtube_watch_candidates
        return chrome_list_youtube_watch_candidates(
            text=step.get("text", ""),
            allow_shorts=step.get("allow_shorts", False),
            prefer_long=step.get("prefer_long", True),
            timeout=step.get("timeout", 10),
            limit=step.get("limit", 6)
        )

    if action == "chrome_open_youtube_choice":
        from tools.chrome_dom_tools import chrome_open_youtube_choice
        return chrome_open_youtube_choice(
            step.get("index", step.get("text", 1))
        )

    if action == "chrome_list_ui_choices":
        from tools.chrome_dom_tools import chrome_list_ui_choices
        return chrome_list_ui_choices(
            text=step.get("text", ""),
            context=step.get("context", ""),
            timeout=step.get("timeout", 8),
            limit=step.get("limit", 8)
        )

    if action == "chrome_open_ui_choice":
        from tools.chrome_dom_tools import chrome_open_ui_choice
        return chrome_open_ui_choice(
            step.get("index", step.get("text", 1))
        )

    if action == "chrome_open_ui_choice_and_observe":
        from tools.chrome_dom_tools import chrome_open_ui_choice_and_observe
        return chrome_open_ui_choice_and_observe(
            index=step.get("index", step.get("text", 1)),
            limit=step.get("limit", 24)
        )

    if action == "observe_active_context":
        return observe_active_context(
            context=step.get("context", step.get("text", "")),
            limit=step.get("limit", 80),
            session_guard=step.get("session_guard", False)
        )

    if action == "chrome_list_visible_ui_choices":
        from tools.chrome_dom_tools import chrome_list_visible_ui_choices
        return chrome_list_visible_ui_choices(
            context=step.get("context", step.get("text", "")),
            timeout=step.get("timeout", 8),
            limit=step.get("limit", 24),
            session_guard=step.get("session_guard", False)
        )

    if action == "chrome_navigation_back":
        from tools.chrome_dom_tools import chrome_navigation_back
        return chrome_navigation_back(
            limit=step.get("limit", 24)
        )

    if action == "chrome_navigation_home":
        from tools.chrome_dom_tools import chrome_navigation_home
        return chrome_navigation_home(
            limit=step.get("limit", 24)
        )

    if action == "chrome_verify_youtube_video_started":
        from tools.chrome_dom_tools import chrome_verify_youtube_video_started
        return chrome_verify_youtube_video_started()

    if action == "chrome_resume_media":
        from tools.chrome_dom_tools import chrome_resume_media
        return chrome_resume_media()

    if action == "chrome_resume_media_and_observe":
        from tools.chrome_dom_tools import chrome_resume_media_and_observe
        return chrome_resume_media_and_observe(
            limit=step.get("limit", 40)
        )

    if action == "chrome_pause_media":
        from tools.chrome_dom_tools import chrome_pause_media
        return chrome_pause_media()

    if action == "chrome_pause_youtube_video":
        from tools.chrome_dom_tools import chrome_pause_youtube_video
        return chrome_pause_youtube_video()

    if action == "create_project":
        from tools.project_tools import create_python_project
        return create_python_project(step["name"])

    if action == "create_project_folder":
        from tools.project_tools import create_project_folder
        return create_project_folder(step["name"])

    if action == "write_file":
        from tools.file_tools import write_file

        target_path = step.get("path") or step.get("file")
        if not target_path:
            return {
                "status": "failed",
                "error": "write_file requires path or file",
                "step": step
            }

        return write_file(target_path, step.get("content", "auto content"))

    if action == "run_shell":
        from tools.shell_tools import run_shell
        return run_shell(step["command"])

    if action == "chrome_open_url":
        from tools.browser_tools import chrome_open_url
        return chrome_open_url(step["url"])

    if action == "chrome_get_active_title":
        from tools.browser_tools import chrome_get_active_title
        return chrome_get_active_title()

    if action == "chrome_get_active_url":
        from tools.browser_tools import chrome_get_active_url
        return chrome_get_active_url()

    if action == "chrome_list_tabs":
        from tools.browser_tools import chrome_list_tabs
        return chrome_list_tabs()

    if action == "focus_chrome_tab_containing":
        from tools.browser_tools import focus_chrome_tab_containing
        return focus_chrome_tab_containing(step["text"])

    if action == "chrome_get_page_text":
        from tools.browser_tools import chrome_get_page_text
        return chrome_get_page_text()

    if action == "chrome_click_text":
        from tools.chrome_dom_tools import chrome_click_text
        return chrome_click_text(step["text"])

    if action == "chrome_click_first_youtube_video":
        from tools.chrome_dom_tools import chrome_click_first_youtube_video
        return chrome_click_first_youtube_video()

    if action == "chrome_click_first_google_result":
        from tools.chrome_dom_tools import chrome_click_first_google_result
        return chrome_click_first_google_result()

    if action == "chrome_fill_chatgpt_input":
        from tools.chrome_dom_tools import chrome_fill_chatgpt_input
        return chrome_fill_chatgpt_input(step["text"])

    if action == "chrome_fill_active_or_first_input":
        from tools.chrome_dom_tools import chrome_fill_active_or_first_input
        return chrome_fill_active_or_first_input(step["text"])

    if action == "chrome_submit_chatgpt":
        from tools.chrome_dom_tools import chrome_submit_chatgpt
        return chrome_submit_chatgpt()

    if action == "press_enter_key":
        from tools.browser_tools import press_enter_key
        return press_enter_key()

    if action == "chrome_get_last_assistant_message":
        from tools.chrome_dom_tools import chrome_get_last_assistant_message
        return chrome_get_last_assistant_message()

    if action == "observe_chrome":
        from tools.chrome_dom_tools import observe_chrome
        return observe_chrome()

    if action == "open_vscode":
        from tools.vscode_tools import open_vscode
        return open_vscode(step.get("path", "."))

    if action == "open_file_in_vscode":
        from tools.vscode_tools import open_file_in_vscode
        return open_file_in_vscode(step["path"])

    if action == "save_current_file_in_vscode":
        from tools.vscode_tools import save_current_file_in_vscode
        return save_current_file_in_vscode()

    if action == "read_file":
        from tools.file_tools import read_file
        return read_file(step["path"])

    if action == "list_workspace":
        from tools.file_tools import list_workspace
        return list_workspace()

    if action == "open_app":
        from tools.mac_control_tools import open_app
        return open_app(step["app_name"])

    if action == "open_url":
        from tools.mac_control_tools import open_url
        return open_url(step["url"])

    if action == "chrome_focus_or_open_target_and_observe":
        from tools.chrome_dom_tools import chrome_focus_or_open_target_and_observe
        return chrome_focus_or_open_target_and_observe(
            target=step.get("target", step.get("text", "")),
            limit=step.get("limit", 24)
        )

    if action == "chrome_scroll_and_observe":
        from tools.chrome_dom_tools import chrome_scroll_and_observe
        return chrome_scroll_and_observe(
            direction=step.get("direction", "down"),
            pixels=step.get("pixels", 1000),
            limit=step.get("limit", 80)
        )

    if action == "app_list_visible_ui_choices":
        from tools.app_ui_tools import app_list_visible_ui_choices

        target_app = (
            step.get("target_app")
            or step.get("app_name")
            or step.get("text")
            or ""
        )

        context_value = str(step.get("context", "") or "")

        if not target_app and context_value.startswith("after_open_application:"):
            target_app = context_value.split("after_open_application:", 1)[1].strip()

        return app_list_visible_ui_choices(
            context=context_value or step.get("text", ""),
            limit=step.get("limit", 80),
            target_app=target_app
        )


    if action == "app_open_ui_choice_and_observe":
        from tools.app_ui_tools import app_open_ui_choice_and_observe
        return app_open_ui_choice_and_observe(
            index=step.get("index", step.get("text", 1)),
            limit=step.get("limit", 80)
        )

    return {"status": "unknown_action", "step": step}


# ENGINE V3 STEP 3 - MEMORY LAYER

performance_memory = {}


def update_learning(step, result):
    try:
        Path("engine").mkdir(exist_ok=True)
        store = Path("engine/learning.json")

        data = {}
        if store.exists():
            data = json.loads(store.read_text())

        key = step.get("action")

        if key not in data:
            data[key] = {"success": 0, "fail": 0}

        if isinstance(result, dict) and result.get("status") in ["failed", "error"]:
            data[key]["fail"] += 1
        else:
            data[key]["success"] += 1

        store.write_text(json.dumps(data, indent=2))
    except:
        pass


def get_active_profile_page_type():
    try:
        from tools.task_state import get_browser_context
        from tools.desktop_context_tools import get_frontmost_app

        browser_context = get_browser_context()
        desktop_context = get_frontmost_app()

        browser_page_type = browser_context.get("page_type", "unknown")
        desktop_page_type = desktop_context.get("page_type", "unknown")

        if desktop_page_type and desktop_page_type not in ("unknown", "chrome"):
            return desktop_page_type

        return browser_page_type or "unknown"

    except Exception:
        try:
            from tools.task_state import get_browser_context
            ctx = get_browser_context()
            return ctx.get("page_type", "unknown") or "unknown"
        except Exception:
            return "unknown"


def log_step_result(step, result):

    key = step.get("action")

    if key not in performance_memory:
        performance_memory[key] = {
            "success": 0,
            "fail": 0
        }

    if isinstance(result, dict) and result.get("status") in ["failed", "error", "timeout", "blocked_by_simulation", "unknown_action"]:
        status = "failed"
        performance_memory[key]["fail"] += 1
    else:
        status = "success"
        performance_memory[key]["success"] += 1

    try:
        from tools.task_state import get_browser_context
        from tools.app_profile_tools import record_app_action

        chrome_actions = {
            "chrome_open_url",
            "chrome_get_active_title",
            "chrome_get_page_text",
            "chrome_click_text",
            "chrome_click_first_youtube_video",
            "chrome_click_first_google_result",
            "chrome_fill_chatgpt_input",
            "chrome_fill_active_or_first_input",
            "chrome_submit_chatgpt",
            "chrome_get_last_assistant_message",
            "observe_chrome",
            "press_enter_key"
        }

        if key in chrome_actions:
            ctx = get_browser_context()
            page_type = ctx.get("page_type", "unknown") or "unknown"
        else:
            page_type = get_active_profile_page_type()

        record_app_action(page_type, key, status)
    except Exception:
        pass


def score_step(step):
    """Score mémoire neutralisé.

    La mémoire success/fail ne doit plus influencer la méthode NOVA.
    Cette fonction reste présente pour compatibilité interne,
    mais elle ne pilote plus l'exécution.
    """
    return 1.0


def adaptive_planner(goal):

    base_steps = planner(goal)

    optimized = []

    for step in base_steps:

        score = score_step(step)

        step = dict(step)
        step["performance_score"] = score

        if score < 0.3:
            step["risk_hint"] = "low_historical_success"
            step["needs_observation_before_retry"] = True

        optimized.append(step)

    return optimized


# ENGINE V3 STEP 4 - PERSISTENT MEMORY

from pathlib import Path

MEMORY_FILE = Path(__file__).resolve().with_name("memory_store.json")

def load_memory():

    try:
        with open(MEMORY_FILE, "r") as f:
            return json.load(f)
    except:
        return {}


def save_memory():

    with open(MEMORY_FILE, "w") as f:
        json.dump(performance_memory, f, indent=2)


def sync_memory():

    global performance_memory

    stored = load_memory()

    for k,v in stored.items():
        if k not in performance_memory:
            performance_memory[k] = v


# ENGINE V3 STEP 5 - GLOBAL STRATEGY ENGINE

def global_analyzer(task_chain, results):

    score = 0
    total = len(results) if results else 1

    for r in results:
        if isinstance(r, dict) and r.get("status") == "failed":
            score -= 1
        else:
            score += 1

    return score / total


def optimize_strategy(goal, task_chain, results):

    score = global_analyzer(task_chain, results)

    if score < 0:
        enhanced = []

        for step in task_chain:
            item = dict(step)
            item["strategy_score"] = score
            item["risk_hint"] = "negative_global_score"
            item["needs_replanning"] = True
            enhanced.append(item)

        return enhanced

    # sinon on améliore le plan
    enhanced = []

    for step in task_chain:
        step["optimized"] = True
        enhanced.append(step)

    return enhanced


# ENGINE V3 STEP 6 - SIMULATION ENGINE

def simulate_step(step):
    """Simulation de sécurité stable.

    Rôle :
    - ne jamais utiliser action avant initialisation ;
    - déclarer sûres les actions proposées par NOVA ;
    - bloquer seulement les commandes clairement dangereuses.
    """
    if not isinstance(step, dict):
        return {
            "risk": "high",
            "safe": False,
            "reason": "invalid_step"
        }

    action = step.get("action")

    if not action:
        return {
            "risk": "unknown",
            "safe": False,
            "reason": "missing_action"
        }

    safe_low_actions = {
        "get_weather_forecast",

        # NOVA_PACKAGE_INVENTORY_SIMULATE_STEP_V1_9_6
        "list_nova_packages",
        "get_nova_package",
        "list_nova_package_tools",
        "create_project",
        "create_project_folder",
        "list_workspace",
        "read_file",
        "open_vscode",
        "open_file_in_vscode",
        "save_current_file_in_vscode",
        "open_app",
        "open_url",

        "chrome_open_url",
        "chrome_get_active_title",
        # NOVA_LEGACY_ENGINE_SIMULATE_RECONNECT_V1
        "chrome_get_active_url",
        "chrome_list_tabs",
        "focus_chrome_tab_containing",
        "chrome_get_page_text",
        "chrome_click_text",
        "chrome_click_first_youtube_video",
        "chrome_click_first_google_result",
        "chrome_click_youtube_best_result",
        "chrome_open_youtube_best_watch_url",
        "chrome_list_youtube_watch_candidates",
        "chrome_open_youtube_choice",
        "chrome_verify_youtube_video_started",
        "chrome_fill_chatgpt_input",
        "chrome_fill_active_or_first_input",
        "chrome_submit_chatgpt",
        "press_enter_key",
        "chrome_get_last_assistant_message",
        "observe_chrome",

        "chrome_list_ui_choices",
        "chrome_open_ui_choice",
        "chrome_open_ui_choice_and_observe",
        "chrome_focus_or_open_target_and_observe",
        "observe_active_context",
        "chrome_list_visible_ui_choices",
        "chrome_scroll_and_observe",
        "chrome_navigation_back",
        "chrome_navigation_home",
        "chrome_pause_media",
        "chrome_pause_youtube_video",
        "chrome_resume_media",
        "chrome_resume_media_and_observe",

        "app_list_visible_ui_choices",
        "app_open_ui_choice_and_observe",
    }

    if action in safe_low_actions:
        return {
            "risk": "low",
            "impact": "safe known action",
            "safe": True
        }

    if action == "write_file":
        if not step.get("path") or "content" not in step:
            return {
                "risk": "medium",
                "safe": False,
                "reason": "write_file_missing_path_or_content"
            }

        return {
            "risk": "low",
            "impact": "write file through controlled file tool",
            "safe": True
        }

    if action == "run_shell":
        command = str(step.get("command", "") or "").strip()
        lowered = command.lower()

        if not command:
            return {
                "risk": "medium",
                "safe": False,
                "reason": "empty_shell_command"
            }

        dangerous_markers = [
            "rm -rf /",
            "rm -rf /*",
            "mkfs",
            "diskutil erase",
            "dd if=",
            ":(){",
            "shutdown",
            "reboot",
            "halt",
            "chmod -r 777 /",
            "chown -r",
            "sudo rm",
            "sudo shutdown",
            "sudo reboot"
        ]

        if any(marker in lowered for marker in dangerous_markers):
            return {
                "risk": "high",
                "safe": False,
                "reason": "dangerous_shell_command"
            }

        return {
            "risk": "low",
            "impact": "controlled shell command",
            "safe": True
        }

    return {
        "risk": "unknown",
        "safe": False,
        "reason": "unknown_action"
    }


def evaluate_plan(task_chain):

    risky = 0

    for item in task_chain:

        step = item.get("step", {})

        sim = simulate_step(step)

        item["simulation"] = sim

        if not sim.get("safe", False):
            risky += 1

    return {
        "risk_score": risky,
        "approved": risky == 0
    }


def _nova_is_observation_first_action(action):
    """Actions qui doivent dépendre de l'observation réelle, pas du score mémoire."""
    return str(action or "").strip() in {
        "observe_active_context",
        "chrome_list_visible_ui_choices",
        "chrome_scroll_and_observe",
        "chrome_focus_or_open_target_and_observe",
        "chrome_navigation_back",
        "chrome_navigation_home",
        "chrome_open_ui_choice_and_observe",
    }


def annotate_steps_with_scores(steps):
    """Retourne les steps sans score ni mémoire visible.

    La méthode NOVA doit être pilotée par :
    - le contexte réel,
    - l'observation,
    - l'action demandée,
    jamais par un score historique.
    """
    annotated = []

    for step in steps:
        item = dict(step)
        action = item.get("action")

        if _nova_is_observation_first_action(action):
            item["execution_policy"] = "observation_first"

        annotated.append(item)

    return annotated


def safe_execute(step):

    sim = simulate_step(step)

    if not sim.get("safe", False):
        return {
            "status": "blocked_by_simulation",
            "step": step
        }

    result = execute_step(step)

    if validate_result(result):
        return result

    return retry_step(step)


# ENGINE V3 STEP 7 - MULTI GOAL SYSTEM

global_goals = []

def add_goal(goal, priority=1):

    global_goals.append({
        "goal": goal,
        "priority": priority
    })


def get_next_goal():

    if not global_goals:
        return None

    global_goals.sort(key=lambda x: x["priority"], reverse=True)

    return global_goals[0]


def rank_goals(goals):

    ranked = sorted(goals, key=lambda g: g.get("priority", 1), reverse=True)

    return ranked


def select_goal():

    ranked = rank_goals(global_goals)

    return ranked[0] if ranked else None


# ENGINE V3 STEP 8 - PERCEPTION LAYER

def perceive_system_state():

    state = {}

    # workspace
    try:
        state["workspace"] = str(list(Path("workspace").glob("*")))
    except:
        state["workspace"] = []

    # system info
    try:
        state["pwd"] = subprocess.check_output("pwd", shell=True).decode().strip()
    except:
        state["pwd"] = "unknown"

    return state


def build_context(goal):

    state = perceive_system_state()

    browser_state = {
        "status": "not_observed"
    }

    try:
        from tools.chrome_dom_tools import observe_chrome
        browser_state = observe_chrome()
    except Exception as e:
        browser_state = {
            "status": "browser_observation_failed",
            "error": str(e)
        }

    browser_context = {}
    desktop_context = {}
    app_profile = {}
    app_profile_summary = {}
    chrome_tab_profile = {}
    app_session_profile = {}

    try:
        from tools.task_state import get_browser_context
        from tools.desktop_context_tools import get_frontmost_app
        from tools.app_profile_tools import load_app_profile, summarize_app_profile, get_active_chrome_tab_profile, get_active_app_session_profile

        browser_context = get_browser_context()
        desktop_context = get_frontmost_app()

        browser_page_type = browser_context.get("page_type", "unknown")
        desktop_page_type = desktop_context.get("page_type", "unknown")

        if desktop_page_type and desktop_page_type not in ("unknown", "chrome"):
            page_type = desktop_page_type

            if isinstance(browser_state, dict):
                browser_state = {
                    "status": browser_state.get("status", "unknown"),
                    "title": browser_state.get("title", ""),
                    "url": browser_state.get("url", ""),
                    "summary": browser_state.get("summary", "")
                }
        else:
            page_type = browser_page_type

        app_profile = load_app_profile(page_type)
        app_profile_summary = summarize_app_profile(page_type)
        app_session_profile = get_active_app_session_profile()

        if desktop_page_type == "chrome" or browser_context.get("url"):
            chrome_tab_profile = get_active_chrome_tab_profile()
    except Exception as e:
        app_profile = {
            "status": "app_profile_load_failed",
            "error": str(e)
        }
        app_profile_summary = {
            "status": "app_profile_summary_failed",
            "error": str(e)
        }

    context = {
        "goal": goal,
        "system_state": state,
        "browser_state": browser_state,
        "browser_context": browser_context,
        "desktop_context": desktop_context,
        "app_profile": app_profile,
        "app_profile_summary": app_profile_summary,
        "chrome_tab_profile": chrome_tab_profile,
        "app_session_profile": app_session_profile
    }

    return context


# ENGINE V3 STEP 8 - REASONING CORE

from openai import OpenAI
import os



def llm_decide(context):

    import json
    import os
    from dotenv import load_dotenv
    from openai import OpenAI

    load_dotenv()

    prompt = """
Tu es un planificateur pour agent macOS.

IMPORTANT:
Répond UNIQUEMENT en JSON STRICT valide.
Aucun texte. Aucun markdown.

FORMAT EXACT:
{{
  "steps": [
    {{
      "action": "chrome_open_url",
      "url": "",
      "command": "",
      "text": ""
    }}
  ]
}}

ACTIONS AUTORISÉES:
chrome_open_url
chrome_get_active_title
chrome_list_tabs
focus_chrome_tab_containing
chrome_get_page_text
chrome_click_text
chrome_click_first_youtube_video
chrome_fill_chatgpt_input
chrome_fill_active_or_first_input
chrome_submit_chatgpt
press_enter_key
chrome_get_last_assistant_message
observe_chrome
run_shell
write_file
create_project
create_project_folder
open_vscode
open_file_in_vscode
save_current_file_in_vscode
read_file
list_workspace
open_app
open_url

RÈGLES DE PLANIFICATION:
  - GOAL GUARD: respecte strictement l'objectif utilisateur. Ne crée jamais d'étapes non demandées.
  - Si l'utilisateur demande une action unique, retourne une seule step.
  - N'ajoute jamais ouverture d'URL, recherche Google, changement d'onglet, navigation, observation ou lecture de page sauf demande explicite.
  - Le plan doit être minimal: le moins d'actions possible pour atteindre exactement l'objectif.
- Si l'utilisateur demande de basculer, retourner, aller, activer ou passer sur un onglet Chrome déjà ouvert, utilise focus_chrome_tab_containing avec le texte cible. Ne fais pas de recherche Google.
- Exemple: "bascule sur Resto IA" => focus_chrome_tab_containing avec text "Resto IA".
- Exemple: "retourne sur ChatGPT" => focus_chrome_tab_containing avec text "ChatGPT".
- Pour une recherche YouTube avec une cible à cliquer, inclus la cible dans la requête.
  Exemple: "cherche Eminem et clique sur 8 Mile" => ouvrir https://www.youtube.com/results?search_query=Eminem%208%20Mile puis chrome_click_text "8 Mile".
- Si l’utilisateur demande de cliquer sur la première vidéo ou le premier résultat vidéo sur YouTube, utilise chrome_click_first_youtube_video au lieu de chrome_click_text "Première vidéo".
- Utilise press_enter_key pour valider une recherche générique dans une page non-ChatGPT.
- Utilise chrome_submit_chatgpt uniquement pour envoyer un message dans ChatGPT.
- Si le profil applicatif indique qu'une action a beaucoup d'échecs, évite-la quand une action plus fiable suffit.
- Si une action apparaît dans discouraged_actions, ne l'utilise que si aucune alternative fiable n'existe.
- Si known_recoveries contient une correction utile, utilise directement le libellé recovered_text.
- Utilise observe_chrome, chrome_get_active_title et chrome_get_last_assistant_message uniquement si l'objectif demande explicitement d'analyser ChatGPT, Chrome, le navigateur, une page web ou une URL.
- Pour lister les fichiers du workspace, utilise obligatoirement list_workspace. N'utilise pas run_shell avec ls/find pour cette demande.
- Si le contexte bureau indique page_type "vscode", privilégie les actions développeur : list_workspace, read_file, write_file, run_shell.
- Si le contexte bureau indique page_type "finder", privilégie les actions d'exploration : list_workspace, open_app, open_url.
- Si le contexte bureau indique page_type "terminal", privilégie run_shell, list_workspace, read_file, open_vscode et les actions développeur.
- Si desktop_context.page_type est différent de "chrome", privilégie le contexte bureau avant le contexte navigateur, sauf si la demande mentionne explicitement Chrome, navigateur, page web, site web, URL, ChatGPT ou WordPress.
- Si le contexte navigateur indique page_type "wordpress", privilégie observe_chrome, chrome_click_text, chrome_get_page_text et les actions Chrome.
  - Si le contexte navigateur indique page_type "divi", privilégie les actions Chrome ciblées sur l'interface Divi : observe_chrome, chrome_click_text, chrome_fill_active_or_first_input.
  - Dans Divi, ne publie jamais sauf si l'utilisateur demande explicitement de publier.
  - Dans Divi, pour sauvegarder sans publier, utilise le libellé "Enregistrer le brouillon" si visible.
- Pour modifier du code, lis toujours le fichier avec read_file avant write_file.
- Après write_file sur un fichier Python, prévois une validation avec run_shell et python3 -m py_compile.
- Pour tout objectif de création de programme, script, application, outil ou calculatrice Python, tu dois obligatoirement produire au minimum 3 étapes:
  1. create_project avec un nom de dossier court, sans accents ni espaces.
  2. write_file vers "<nom_du_projet>/main.py" avec le code Python complet correspondant à l'objectif.
  3. run_shell avec "python3 -m py_compile <nom_du_projet>/main.py".
- Ne te contente jamais de create_project pour un objectif développeur.
- create_project crée seulement un squelette; le vrai code métier doit toujours être écrit par write_file.
- Une étape write_file est invalide si elle ne contient pas path ET content.
- Pour write_file, utilise obligatoirement ce format:
  {{"action": "write_file", "path": "<nom_du_projet>/main.py", "content": "<code complet du fichier>"}}
- Ne mets jamais le code Python dans text, command ou url pour write_file.
- Le champ content doit contenir le code complet exécutable, pas une chaîne vide.
- Pour une calculatrice Python simple, écris un vrai programme interactif en ligne de commande avec addition, soustraction, multiplication, division et gestion de division par zéro.
- Après py_compile sur un programme Python, ajoute obligatoirement un test runtime contrôlé avec run_shell.
- Pour un programme interactif en ligne de commande, le test runtime doit utiliser printf ou echo pour injecter les entrées.
- Pour une calculatrice interactive, ajoute par exemple:
  run_shell avec command: printf "*\\n4\\n2\\nq\\n" | python3 <nom_du_projet>/main.py
- Un plan Python n'est complet que s'il contient write_file, py_compile et runtime test.

Objectif:
{goal}

État système:
{system_state}

État navigateur réel:
{browser_state}

Contexte navigateur:
{browser_context}

Contexte bureau:
{desktop_context}

Profil applicatif courant:
{app_profile}

Résumé stratégique du profil applicatif:
{app_profile_summary}
""".format(
        goal=context.get("goal", ""),
        system_state=context.get("system_state", ""),
        browser_state=context.get("browser_state", ""),
        browser_context=context.get("browser_context", ""),
        desktop_context=context.get("desktop_context", ""),
        app_profile=context.get("app_profile", ""),
        app_profile_summary=context.get("app_profile_summary", "")
    )

    try:
        api_key = os.getenv("OPENAI_API_KEY")

        if not api_key:
            return {"status": "missing_openai_api_key"}

        client = OpenAI(api_key=api_key)

        response = client.responses.create(
            model=os.getenv("OPENAI_MODEL", "gpt-5.4-mini"),
            input=prompt
        )

        raw = response.output[0].content[0].text.strip()

        # CLEAN markdown if exists
        raw = raw.replace("```json", "").replace("```", "").strip()

        try:
            data = json.loads(raw)
        except Exception:
            return {
                "status": "invalid_json",
                "raw": raw
            }

        if "steps" not in data:
            return {
                "status": "missing_steps",
                "raw": data
            }

        for step in data.get("steps", []):
            action = step.get("action")

            goal_text = str(context.get("goal", "") or "").strip().lower()
            write_markers = ["écris", "ecris", "tape", "remplis", "fill"]
            file_markers = ["fichier", "file", ".py", ".txt", ".json", ".md", ".html", "write_file", "read_file", "python", "application", "script", "programme", "code", "calculatrice"]

            if action == "write_file" and any(marker in goal_text for marker in write_markers) and not any(marker in goal_text for marker in file_markers):
                value = goal_text

                for marker in write_markers:
                    if marker in value:
                        value = value.split(marker, 1)[1].strip()
                        break

                if value:
                    step["action"] = "chrome_fill_chatgpt_input"
                    step["text"] = value
                    step.pop("path", None)
                    step.pop("file", None)
                    step.pop("content", None)
                    action = step.get("action")

            if action == "focus_chrome_tab_containing" and not step.get("text"):
                focus_goal = str(context.get("goal", "") or "").strip()
                focus_lower = focus_goal.lower()

                focus_markers = [
                    "bascule sur",
                    "retourne sur",
                    "va sur",
                    "active",
                    "passe sur",
                    "onglet"
                ]

                focus_text = focus_goal

                for marker in focus_markers:
                    if marker in focus_lower:
                        index = focus_lower.find(marker)
                        focus_text = focus_goal[index + len(marker):].strip()
                        break

                focus_text = focus_text.replace("l'onglet", "").replace("l’onglet", "").replace("onglet", "").strip()
                focus_text = focus_text.strip(" .,:;")

                if focus_text:
                    step["text"] = focus_text

            if action in ["read_file"]:
                if not step.get("path") and step.get("file"):
                    step["path"] = step.get("file")

                if not step.get("path") and step.get("url") and not str(step.get("url")).startswith(("http://", "https://")):
                    step["path"] = step.get("url")

                if not step.get("path") and step.get("text"):
                    step["path"] = step.get("text")

            if action in ["write_file"]:
                if not step.get("path") and step.get("file"):
                    step["path"] = step.get("file")

                if not step.get("path") and step.get("url") and not str(step.get("url")).startswith(("http://", "https://")):
                    step["path"] = step.get("url")

                if not step.get("path") and step.get("text"):
                    lines = str(step.get("text", "")).splitlines()
                    if len(lines) >= 2:
                        candidate_path = lines[0].strip()
                        code_path_reject_markers = [
                            "import ",
                            "from ",
                            "def ",
                            "class ",
                            "print(",
                            "if ",
                            "for ",
                            "while ",
                            "<?php",
                            "<html",
                            "const ",
                            "let ",
                            "var ",
                            "function "
                        ]

                        if any(candidate_path.startswith(marker) for marker in code_path_reject_markers):
                            step["path_guard_error"] = "first_text_line_looks_like_code_not_path"
                        else:
                            step["path"] = candidate_path
                            step["content"] = "\n".join(lines[1:])

        return data

    except Exception as e:
        return {"status": "llm_error", "error": str(e)}


def emit_event(event_type, data):

    event_queue.append({
        "type": event_type,
        "data": data
    })


def get_events():

    events = list(event_queue)
    event_queue.clear()
    return events


# ENGINE V4 - MULTI AGENT DISPATCHER

def dispatch_event(event):

    t = event.get("type")

    if t == "shell":

        from tools.shell_tools import run_shell
        return run_shell(event["data"]["command"])

    if t == "file":

        from tools.file_tools import write_file
        return write_file(
            event["data"]["path"],
            event["data"]["content"]
        )

    if t == "project":

        from tools.project_tools import create_python_project
        return create_python_project(event["data"]["name"])

    return {"status": "unhandled_event"}


# ENGINE V4 - PARALLEL EXECUTION

def execute_parallel(events):

    results = []

    def worker(event):

        res = dispatch_event(event)
        results.append(res)

    threads = []

    for e in events:

        t = threading.Thread(target=worker, args=(e,))
        t.start()
        threads.append(t)

    for t in threads:
        t.join()

    return results


# ENGINE V5 - OS PERCEPTION LAYER

def os_state():

    state = {}

    try:
        state["pwd"] = subprocess.check_output("pwd", shell=True).decode().strip()
    except:
        state["pwd"] = "unknown"

    try:
        state["ls"] = subprocess.check_output("ls", shell=True).decode().splitlines()
    except:
        state["ls"] = []

    return state


def perceive_os():

    return {
        "system": os_state(),
        "apps": "macOS layer active",
        "browser": "controlled via tools",
        "status": "active"
    }


# ENGINE V5 - OS ACTION ROUTER

def os_execute(action):

    t = action.get("type")

    if t == "shell":

        from tools.shell_tools import run_shell
        return run_shell(action["command"])

    if t == "file":

        from tools.file_tools import write_file
        return write_file(action["path"], action["content"])

    if t == "project":

        from tools.project_tools import create_python_project
        return create_python_project(action["name"])

    if t == "browser":

        from tools.browser_tools import chrome_open_url
        return chrome_open_url(action["url"])

    return {"status": "unknown_os_action"}


# ENGINE V5 - INTENT FUSION

def fuse_intent(goal, os_context):

    goal = goal.lower()

    if "google" in goal or "recherche" in goal:

        return {
            "type": "browser",
            "url": "https://google.com"
        }

    if "ouvre terminal" in goal:

        return {
            "type": "shell",
            "command": "echo 'terminal opened'"
        }

    if "fichier" in goal:

        return {
            "type": "file",
            "path": "workspace/auto.txt",
            "content": "generated by nova v5"
        }

    return {
        "type": "shell",
        "command": "echo 'no intent matched'"
    }


# ENGINE V6 - SCREEN CAPTURE LAYER

import subprocess

def capture_screen(path="workspace/screen.png"):

    try:
        subprocess.run([
            "screencapture",
            "-x",
            path
        ], check=False)

        return {"status": "ok", "file": path}

    except Exception as e:
        return {"status": "error", "error": str(e)}


# ENGINE V6 - VISION PROCESSOR

try:
    import pytesseract
    from PIL import Image
except:
    pytesseract = None


def vision_read(image_path):

    if not pytesseract:
        return {"text": "OCR not available"}

    try:
        img = Image.open(image_path)
        text = pytesseract.image_to_string(img)
        return {"text": text}

    except Exception as e:
        return {"error": str(e)}


# ENGINE V6 - VISION INTENT FUSION

def vision_intent(image_text, goal):

    goal = goal.lower()
    content = image_text.lower()

    if "google" in content or "search" in goal:
        return {
            "type": "browser",
            "url": "https://google.com"
        }

    if "terminal" in goal:
        return {
            "type": "shell",
            "command": "echo 'vision triggered terminal'"
        }

    if "fichier" in goal:
        return {
            "type": "file",
            "path": "workspace/vision.txt",
            "content": content[:200]
        }

    return {
        "type": "shell",
        "command": "echo 'no vision match'"
    }


# ENGINE V7 - META MEMORY SYSTEM

meta_memory = {
    "success_patterns": [],
    "failure_patterns": []
}


def meta_evaluate(result):

    if isinstance(result, dict) and result.get("status") == "error":
        meta_memory["failure_patterns"].append(result)
    else:
        meta_memory["success_patterns"].append(result)


def meta_score():

    s = len(meta_memory["success_patterns"])
    f = len(meta_memory["failure_patterns"])

    if s + f == 0:
        return 1.0

    return s / (s + f)


# ENGINE V7 - META ANALYZER

def meta_analyzer():

    score = meta_score()

    if score < 0.3:

        return {
            "action": "needs_replanning_signal",
            "reason": "low performance"
        }

    if score < 0.7:

        return {
            "action": "optimize",
            "reason": "medium performance"
        }

    return {
        "action": "stable",
        "reason": "good performance"
    }


# ENGINE V7 - SAFE EVOLUTION ENGINE

def propose_improvement():

    analysis = meta_analyzer()

    if analysis["action"] == "needs_replanning_signal":

        return {
            "proposal": "observe_before_replanning",
            "risk": "low"
        }

    if analysis["action"] == "optimize":

        return {
            "proposal": "add_caching_layer",
            "risk": "low"
        }

    return {
        "proposal": None
    }


# ENGINE V8 - KERNEL MEMORY SYSTEM

KERNEL_STATE = {
    "snapshots": []
}


def save_snapshot(state):

    KERNEL_STATE["snapshots"].append(state)


def get_last_snapshot():

    if not KERNEL_STATE["snapshots"]:
        return None

    return KERNEL_STATE["snapshots"][-1]


# ENGINE V8 - SIMULATION KERNEL

def simulate_change(proposal):

    # simulation simplifiée (safe mode)

    if "delete" in str(proposal).lower():
        return {"safe": False, "reason": "destructive action"}

    if "rewrite" in str(proposal).lower():
        return {"safe": True, "risk": "medium"}

    return {"safe": True, "risk": "low"}


# ENGINE V8 - PATCH GENERATOR

def generate_patch(proposal):

    if not simulate_change(proposal)["safe"]:
        return {
            "status": "rejected",
            "reason": "unsafe proposal"
        }

    return {
        "status": "approved",
        "patch": f"# SAFE PATCH: {proposal}"
    }


# ENGINE V9 - LIVE PATCH ENGINE

LIVE_PATCH_HISTORY = []

def apply_live_patch(target_file, new_code):

    backup = target_file + ".bak"

    # backup avant modification
    shutil.copy(target_file, backup)

    try:
        with open(target_file, "w") as f:
            f.write(new_code)

        LIVE_PATCH_HISTORY.append({
            "file": target_file,
            "status": "applied",
            "timestamp": time.time()
        })

        return {"status": "success"}

    except Exception as e:

        # rollback automatique
        shutil.copy(backup, target_file)

        return {
            "status": "rollback",
            "error": str(e)
        }


# ENGINE V9 - RUNTIME VALIDATOR

def validate_runtime():

    try:
        # test minimal engine sanity
        state = perceive_os()
        if not state:
            return False

        return True

    except Exception:
        return False


# ENGINE V10 - WORKING MEMORY

working_memory = {
    "current_goal": None,
    "recent_actions": [],
    "resume_hint": ""
}


def update_working_memory(goal, action):

    if is_resume_command(goal):
        goal = working_memory.get("current_goal")

    working_memory["current_goal"] = goal
    working_memory["recent_actions"].append(action)

    if goal:
        working_memory["resume_hint"] = f"Continuer objectif: {goal} | dernière action: {action}"
    else:
        working_memory["resume_hint"] = f"Dernière action: {action}"

    if len(working_memory["recent_actions"]) > 20:
        working_memory["recent_actions"] = working_memory["recent_actions"][-20:]


# ENGINE V10 - SEMANTIC MEMORY GRAPH

semantic_memory = {
    "nodes": {},
    "relations": []
}


def store_memory(key, value):

    semantic_memory["nodes"][key] = value


def link_memory(a, b, relation):

    semantic_memory["relations"].append({
        "from": a,
        "to": b,
        "type": relation
    })


# ENGINE V10 - COGNITIVE ROUTER

def cognitive_router(goal, context):

    goal = goal.lower()

    # réflexe immédiat
    if "open" in goal or "ouvre" in goal:
        return {"layer": "reflex", "type": "browser", "url": "https://google.com"}

    # analyse tactique
    if "build" in goal or "create" in goal:
        return {"layer": "tactical", "type": "project", "name": "auto_project"}

    # stratégie
    return {
        "layer": "strategic",
        "type": "llm_reasoning"
    }


# ENGINE V11 - AGENT SWARM CORE

agents = {
    "perception": {},
    "reasoning": {},
    "execution": {},
    "planning": {},
    "safety": {}
}


def agent_perception(context):
    return {"view": context}


def agent_reasoning(context):
    return {"decision": "analyze", "context": context}


def agent_execution(action):
    return os_execute(action)


def agent_planning(goal):
    return build_task_chain({"goal": goal})


def agent_safety(action):

    if "rm" in str(action):
        return {"approved": False}

    return {"approved": True}


# ENGINE V11 - CONSENSUS ENGINE

def consensus_engine(perception, reasoning, planning):

    votes = []

    votes.append(perception)
    votes.append(reasoning)
    votes.append(planning)

    # décision simplifiée par priorité sécurité
    if not agent_safety(votes[-1]).get("approved", True):
        return {"final": "blocked"}

    return {
        "final": votes[-1],
        "status": "approved"
    }


# ENGINE V11 - DISTRIBUTED EVENT BUS

distributed_events = []

def emit(event):
    distributed_events.append(event)


def collect_events():
    ev = list(distributed_events)
    distributed_events.clear()
    return ev


# ENGINE V12 - COGNITIVE MESH NETWORK

mesh_nodes = {
    "node_perception": {},
    "node_reasoning": {},
    "node_execution": {},
    "node_planning": {},
    "node_safety": {}
}


def send_message(from_node, to_node, message):

    if to_node not in mesh_nodes:
        mesh_nodes[to_node] = {}

    mesh_nodes[to_node]["last_message"] = {
        "from": from_node,
        "content": message
    }


def read_message(node):

    return mesh_nodes.get(node, {}).get("last_message", None)


# ENGINE V12 - DISTRIBUTED MEMORY GRAPH

distributed_memory = {
    "facts": {},
    "events": [],
    "relations": []
}


def sync_node_memory(node, data):

    distributed_memory["facts"][node] = data


def broadcast_event(event):

    distributed_memory["events"].append(event)


def link_nodes(a, b):

    distributed_memory["relations"].append({
        "a": a,
        "b": b
    })


# ENGINE V12 - MESH CONSENSUS PROTOCOL

def mesh_consensus(votes):

    if not votes:
        return None

    score = {}

    for v in votes:
        key = v.get("decision","none")
        score[key] = score.get(key, 0) + 1

    best = max(score, key=score.get)

    return {
        "final_decision": best,
        "score": score
    }


# ENGINE V13 - NETWORK MESSAGE LAYER

import json
import socket

NODE_ID = "node_local"


def send_network_message(target, payload):

    # simulation réseau local (extensible VPS later)

    msg = json.dumps({
        "from": NODE_ID,
        "to": target,
        "payload": payload
    })

    return {"status": "sent", "message": msg}


def receive_network_message(raw):

    try:
        return json.loads(raw)
    except:
        return {"status": "invalid"}


# ENGINE V13 - NODE REGISTRY

nodes = {
    "node_local": "active",
    "node_planner": "unknown",
    "node_worker": "unknown",
    "node_browser": "unknown"
}


def register_node(node_id, status="active"):

    nodes[node_id] = status


def get_active_nodes():

    return [n for n,s in nodes.items() if s == "active"]


# ENGINE V13 - DISTRIBUTED TASK ROUTER

def route_task(task):

    goal = task.get("goal","")

    if "browser" in goal:
        return "node_browser"

    if "plan" in goal:
        return "node_planner"

    if "execute" in goal:
        return "node_worker"

    return "node_local"


# ENGINE V13 - DISTRIBUTED EXECUTION ENGINE

def execute_distributed(task):

    node = route_task(task)

    message = send_network_message(node, task)

    return {
        "node": node,
        "status": "routed",
        "message": message
    }


# ENGINE V14 - REAL SWARM NODE INFRASTRUCTURE

import uuid
import time

NODE_ID = str(uuid.uuid4())

NODE_ROLE = "local"


def register_with_coordinator(coordinator_url):

    return {
        "node_id": NODE_ID,
        "role": NODE_ROLE,
        "status": "active",
        "timestamp": time.time()
    }


def send_to_broker(broker, message):

    # abstraction réelle vers Redis / HTTP / MQ
    return {
        "broker": broker,
        "message": message,
        "status": "queued"
    }


# ENGINE V14 - MESSAGE BROKER LAYER

message_queue = []


def broker_send(topic, payload):

    message_queue.append({
        "topic": topic,
        "payload": payload
    })

    return {"status": "sent", "topic": topic}


def broker_receive(topic):

    return [m for m in message_queue if m["topic"] == topic]


# ENGINE V14 - GLOBAL COORDINATOR

def coordinator_dispatch(goal):

    nodes = {
        "reasoning": "node_vps_1",
        "execution": "node_vps_2",
        "vision": "node_local"
    }

    plan = build_task_chain({"goal": goal})

    distributed_tasks = []

    for step in plan:

        action = step.get("step", {}).get("action")

        if action == "run_shell":
            node = nodes["execution"]

        elif action == "write_file":
            node = nodes["execution"]

        else:
            node = nodes["reasoning"]

        distributed_tasks.append({
            "node": node,
            "step": step
        })

    return distributed_tasks


# ENGINE V15 - CONTROL PLANE

control_tasks = []


def submit_task(task):

    control_tasks.append({
        "task": task,
        "status": "queued"
    })

    return {"status": "accepted"}


def get_tasks():

    return control_tasks


# ENGINE V15 - NODE CLUSTER MODEL

node_cluster = {
    "ai_reasoning": 2,
    "execution": 2,
    "vision": 1,
    "browser": 1
}


def scale_node(role):

    node_cluster[role] = node_cluster.get(role, 0) + 1

    return {
        "role": role,
        "new_count": node_cluster[role]
    }


def get_cluster_status():

    return node_cluster


# ENGINE V15 - HEALTH CHECK SYSTEM

node_health = {}


def health_check(node):

    import random

    status = "healthy" if random.random() > 0.1 else "failed"

    node_health[node] = status

    return {
        "node": node,
        "status": status
    }


def recover_node(node):

    node_health[node] = "restarting"

    return {
        "node": node,
        "status": "recovered"
    }


# ENGINE V15 - AUTO SCALING ENGINE

def autoscale(load):

    if load > 0.8:
        return scale_node("ai_reasoning")

    if load < 0.2:
        return {"status": "scale_down"}

    return {"status": "stable"}


# ENGINE V17 - GLOBAL ORCHESTRATOR

global_regions = {
    "aws_eu": {"status": "active", "load": 0.3},
    "gcp_asia": {"status": "active", "load": 0.5},
    "azure_backup": {"status": "standby", "load": 0.1},
    "edge_nodes": {"status": "active", "load": 0.2}
}


def select_region(task):

    goal = task.get("goal","").lower()

    # routing intelligent simplifié

    if "latency" in goal:
        return "edge_nodes"

    if "backup" in goal:
        return "azure_backup"

    if "data" in goal:
        return "gcp_asia"

    return "aws_eu"


def route_global(task):

    region = select_region(task)

    return {
        "region": region,
        "status": "routed",
        "timestamp": time.time()
    }


# ENGINE V17 - GLOBAL LOAD BALANCER

def global_load_balance(task):

    region = route_global(task)["region"]

    load_map = {
        "aws_eu": 0.3,
        "gcp_asia": 0.5,
        "azure_backup": 0.1,
        "edge_nodes": 0.2
    }

    best_region = min(load_map, key=load_map.get)

    return {
        "selected": best_region,
        "original": region
    }


# ENGINE V17 - GLOBAL MEMORY CLOUD

global_memory_cloud = {
    "facts": {},
    "events": [],
    "region_sync": {}
}


def sync_global_memory(region, data):

    global_memory_cloud["region_sync"][region] = data


def broadcast_global_event(event):

    global_memory_cloud["events"].append(event)


def read_global_memory():

    return global_memory_cloud
