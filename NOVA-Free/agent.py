import argparse


def print_agent(text):
    print("\nAgent >")
    print(text)



NOVA_SPEAK_MARKER = "\n---NOVA_SPEAK---\n"


def split_voice_display_spoken_reply(reply):
    text = str(reply or "")

    if NOVA_SPEAK_MARKER in text:
        display, spoken = text.split(NOVA_SPEAK_MARKER, 1)
        return display.strip(), spoken.strip()

    return text.strip(), text.strip()


def humanize_voice_action(action: str) -> str:
    """Transforme un nom d'action technique en libellé vocal compréhensible."""
    labels = {
        "list_workspace": "la liste du workspace",
        "open_url": "l'ouverture d'une URL",
        "chrome_click_text": "un clic dans Chrome",
        "chrome_open_url": "l'ouverture d'une page Chrome",
        "chrome_fill_active_or_first_input": "la saisie dans le champ actif",
        "press_enter_key": "l'appui sur Entrée",
        "chrome_get_page_text": "la lecture du texte de la page",
        "open_app": "l'ouverture de l'application",
        "run_shell": "l'exécution de la commande",
        "write_file": "l'écriture du fichier",
        "create_project": "la création du projet",
        "open_vscode": "l'ouverture de VS Code",
        "open_file_in_vscode": "l'ouverture du fichier dans VS Code",
        "save_current_file_in_vscode": "la sauvegarde du fichier dans VS Code",
        "read_file": "la lecture du fichier",
        "chrome_get_active_title": "la lecture du titre Chrome",
        "chrome_list_tabs": "la liste des onglets Chrome",
        "focus_chrome_tab_containing": "le changement d'onglet Chrome",
        "chrome_fill_chatgpt_input": "la saisie dans ChatGPT",
        "chrome_submit_chatgpt": "l'envoi dans ChatGPT",
        "chrome_get_last_assistant_message": "la lecture de la dernière réponse ChatGPT",
        "observe_chrome": "l'observation de Chrome",
    }

    key = str(action or "").strip()
    return labels.get(key, key.replace("_", " "))


def compact_voice_target(value: str, max_len: int = 80) -> str:
    """Nettoie une cible pour une réponse vocale courte."""
    target = str(value or "").strip()

    if not target:
        return ""

    target = target.replace("https://", "").replace("http://", "")
    target = target.strip().strip("/")

    aliases = {
        "google.com": "Google",
        "www.google.com": "Google",
        "chatgpt.com": "ChatGPT",
        "www.chatgpt.com": "ChatGPT",
    }

    lowered = target.lower()
    target = aliases.get(lowered, target)

    if len(target) > max_len:
        target = target[:max_len].rstrip() + "..."

    return target


def build_voice_sentence(prefix: str, target: str = "") -> str:
    """Construit une phrase vocale sans double ponctuation finale."""
    text = str(prefix or "").strip()
    target = str(target or "").strip()

    if target:
        text = (text + " " + target).strip()

    if not text.endswith((".", "!", "?")):
        text += "."

    return text


def extract_voice_page_excerpt(page_text: str, max_chars: int = 520) -> str:
    """Extrait un passage lisible d'une page pour la réponse vocale."""
    raw = str(page_text or "").replace("\r", "\n")

    if not raw.strip():
        return ""

    priority_markers = [
        " de son vrai nom ",
        " est un ",
        " est une ",
        " est reconnu ",
        " est reconnue ",
        " né le ",
        " née le ",
    ]

    for line in raw.split("\n"):
        line = " ".join(str(line or "").strip().split())

        if len(line) < 90:
            continue

        lowered = " " + line.lower() + " "

        if any(marker in lowered for marker in priority_markers):
            if len(line) > max_chars:
                return line[:max_chars].rsplit(" ", 1)[0].rstrip() + "..."
            return line

    noise_exact = {
        "aller au contenu",
        "menu principal",
        "rechercher",
        "faire un don",
        "créer un compte",
        "se connecter",
        "article",
        "discussion",
        "lire",
        "modifier",
        "modifier le code",
        "voir l’historique",
        "voir l'historique",
        "outils",
        "apparence masquer",
        "taille du texte",
        "petite",
        "standard",
        "grande",
        "largeur",
        "large",
        "couleur (bêta)",
        "automatique",
        "clair",
        "sombre",
        "sommaire masquer",
    }

    noise_contains = [
        "afficher",
        "masquer",
        "notes et références",
        "annexes",
        "modifier",
        "outils",
        "langues",
    ]

    useful = []
    seen = set()

    for line in raw.split("\n"):
        line = " ".join(str(line or "").strip().split())

        if not line:
            continue

        lowered = line.lower()

        if lowered in noise_exact:
            continue

        if any(token in lowered for token in noise_contains) and len(line) < 80:
            continue

        if len(line) < 35:
            continue

        if line in seen:
            continue

        seen.add(line)
        useful.append(line)

        if len(" ".join(useful)) >= max_chars:
            break

    if not useful:
        compact = " ".join(raw.split())
        return compact[:max_chars].rstrip() + ("..." if len(compact) > max_chars else "")

    excerpt = " ".join(useful)

    if len(excerpt) > max_chars:
        excerpt = excerpt[:max_chars].rsplit(" ", 1)[0].rstrip() + "..."

    return excerpt


def clean_weather_zone(value: str) -> str:
    """Nettoie une zone météo extraite dynamiquement."""
    import re

    zone = str(value or "").strip()
    zone = zone.strip(" \t\n\r\"'«».,;:!?")

    zone = re.sub(
        r"\s+(aujourd'hui|aujourdhui|demain|maintenant|ce matin|cet après-midi|cet apres-midi|ce soir|cette nuit).*$",
        "",
        zone,
        flags=re.IGNORECASE
    ).strip()

    zone = re.sub(r"\s+", " ", zone)

    if not zone:
        return ""

    bad_parts = [
        "météo",
        "meteo",
        "température",
        "temperature",
        "degré",
        "degres",
        "degrés",
        "page",
        "résultat",
        "resultat",
        "aujourd",
        "demain",
        "maintenant",
    ]

    lowered = zone.lower()

    if any(part in lowered for part in bad_parts):
        return ""

    if len(zone) < 2 or len(zone) > 80:
        return ""

    if zone.isupper():
        zone = zone.title()
        zone = zone.replace("-En-", "-en-")
        zone = zone.replace("-De-", "-de-")
        zone = zone.replace("-Du-", "-du-")
        zone = zone.replace("-Des-", "-des-")
        zone = zone.replace(" D'", " d'")

    else:
        zone = zone[0].upper() + zone[1:]

    return zone


def extract_weather_zone_from_goal_or_page(goal: str = "", page_text: str = "") -> str:
    """Extrait dynamiquement la zone météo depuis la demande ou la page."""
    import re

    goal_raw = str(goal or "").strip()

    # 1. Priorité au goal utilisateur.
    goal_patterns = [
        r"(?:météo|meteo|température|temperature|temps|prévision|prevision).*?\b(?:à|a|pour|sur|de|du|des|dans|en)\s+(.+?)(?:\s+(?:aujourd'hui|aujourdhui|demain|maintenant|ce matin|cet après-midi|cet apres-midi|ce soir|cette nuit)\b|[?.!,;]|$)",
        r"\b(?:à|a|pour|sur|de|du|des|dans|en)\s+(.+?)\s+(?:aujourd'hui|aujourdhui|demain|maintenant|ce matin|cet après-midi|cet apres-midi|ce soir|cette nuit)\b",
    ]

    for pattern in goal_patterns:
        match = re.search(pattern, goal_raw, flags=re.IGNORECASE)

        if match:
            zone = clean_weather_zone(match.group(1))

            if zone:
                return zone

    # 2. Ensuite, extraction depuis la page.
    lines = []

    for line in str(page_text or "").replace("\r", "\n").split("\n"):
        clean = " ".join(str(line or "").strip().split())

        if clean:
            lines.append(clean)

    # Cas Météo-France : METEO MARSEILLE par Météo-France / METEO PARIS (75000)
    for line in lines[:220]:
        match = re.search(
            r"^METEO\s+(.+?)(?:\s+par\s+Météo|\s+par\s+Meteo|\s*\(|$)",
            line,
            flags=re.IGNORECASE
        )

        if match:
            zone = clean_weather_zone(match.group(1))

            if zone:
                return zone

    # Cas Google météo : zone juste avant "Résultat météo"
    for index, line in enumerate(lines[:120]):
        normalized = line.lower()

        if "résultat météo" in normalized or "resultat météo" in normalized:
            for previous in reversed(lines[max(0, index - 8):index]):
                prev = previous.strip()

                if not prev:
                    continue

                prev_low = prev.lower()

                skip = [
                    "résultats de recherche",
                    "tous",
                    "actualités",
                    "images",
                    "vidéos",
                    "web",
                    "livres",
                    "plus",
                    "outils",
                    "choisir une zone",
                    "passer directement",
                    "aide sur l'accessibilité",
                ]

                if any(token in prev_low for token in skip):
                    continue

                if "∙" in prev:
                    prev = prev.split("∙", 1)[0].strip()

                zone = clean_weather_zone(prev)

                if zone:
                    return zone

    return ""


def build_weather_current_sentence(zone: str, temperature: str) -> str:
    zone = str(zone or "").strip()
    temperature = str(temperature or "").strip()

    if zone:
        return "À " + zone + ", il fait actuellement " + temperature + " degrés."

    return "Sur la zone météo affichée, il fait actuellement " + temperature + " degrés."


def build_weather_indicated_sentence(zone: str, temperature: str) -> str:
    zone = str(zone or "").strip()
    temperature = str(temperature or "").strip()

    if zone:
        return "À " + zone + ", la température indiquée est de " + temperature + " degrés."

    return "Sur la zone météo affichée, la température indiquée est de " + temperature + " degrés."


def extract_weather_temperature_from_page_text(page_text: str, goal: str = "") -> str:
    """Extrait une réponse météo/température depuis le texte visible d'une page."""
    import re

    raw = str(page_text or "").replace("\r", "\n")
    goal_text = str(goal or "").lower()
    zone = extract_weather_zone_from_goal_or_page(goal, raw)

    weather_intent_terms = [
        "météo",
        "meteo",
        "température",
        "temperature",
        "degré",
        "degres",
        "degrés",
        "aujourd",
        "paris",
    ]

    if not any(term in goal_text for term in weather_intent_terms):
        return ""

    if not raw.strip():
        return ""

    lines = []

    for line in raw.split("\n"):
        clean = " ".join(str(line or "").strip().split())

        if clean:
            lines.append(clean)

    if not lines:
        return ""

    def find_degree_after(start_index, limit=20):
        for line in lines[start_index:start_index + limit]:
            match = re.search(r"(\d{1,2})\s*(?:°|degrés|degres)", line, flags=re.IGNORECASE)

            if match:
                return match.group(1)

        return ""

    def find_line_after(start_index, marker, limit=20):
        marker = marker.lower()

        for line in lines[start_index:start_index + limit]:
            if marker in line.lower():
                return line

        return ""

    # Cas Google météo : "Résultat météo" puis "27°C°F"
    for index, line in enumerate(lines):
        lowered = line.lower()

        if "résultat météo" in lowered or "resultat météo" in lowered:
            current = find_degree_after(index, 12)
            wind = find_line_after(index, "vent", 20)

            if current:
                answer = build_weather_current_sentence(zone, current)

                if wind:
                    answer += " " + wind + "."

                return answer

    # Cas Météo-France : AUJOURD'HUI / MAINTENANT / Matin / Après-midi / Soirée / Nuit
    today_index = -1

    for index, line in enumerate(lines):
        if line.lower() == "aujourd'hui":
            today_index = index
            break

    if today_index >= 0:
        now_temp = ""

        for index in range(today_index, min(len(lines), today_index + 80)):
            if lines[index].lower() == "maintenant":
                now_temp = find_degree_after(index, 12)
                break

        if not now_temp:
            now_temp = find_degree_after(today_index, 20)

        period_labels = [
            ("matin", "matin"),
            ("après-midi", "après-midi"),
            ("apres-midi", "après-midi"),
            ("soirée", "soirée"),
            ("soiree", "soirée"),
            ("nuit", "nuit"),
        ]

        periods = []
        used_labels = set()

        for index in range(today_index, min(len(lines), today_index + 120)):
            lowered = lines[index].lower()

            for marker, label in period_labels:
                if lowered == marker and label not in used_labels:
                    temp = find_degree_after(index, 8)

                    if temp:
                        periods.append(label + " " + temp + " degrés")
                        used_labels.add(label)

        if now_temp or periods:
            if now_temp:
                answer = build_weather_current_sentence(zone, now_temp)
            else:
                answer = "Voici la météo d'aujourd'hui."

            if periods:
                answer += " Aujourd'hui : " + ", ".join(periods[:4]) + "."

            return answer

    # Fallback Google / résultats web météo : certains pays n'affichent pas "Résultat météo".
    for index, line in enumerate(lines):
        lowered = line.lower()

        has_weather_context = (
            "météo" in lowered
            or "meteo" in lowered
            or "weather" in lowered
            or "aujourd" in lowered
            or "today" in lowered
            or "actuellement" in lowered
            or "maintenant" in lowered
            or "température" in lowered
            or "temperature" in lowered
            or "ressenti" in lowered
            or (zone and zone.lower() in lowered)
        )

        if not has_weather_context:
            continue

        current = ""

        match_celsius = re.search(r"(\d{1,2})\s*°\s*C", line, flags=re.IGNORECASE)

        if match_celsius:
            current = match_celsius.group(1)

        if not current:
            current = find_degree_after(index, 10)

        if current:
            wind = find_line_after(index, "vent", 14)

            answer = build_weather_current_sentence(zone, current)

            if wind:
                answer += " " + wind + "."

            return answer

    # Fallback générique : première température proche de la météo.
    for index, line in enumerate(lines):
        lowered = line.lower()

        if "paris" in lowered or "météo" in lowered or "meteo" in lowered:
            temp = find_degree_after(index, 10)

            if temp:
                return build_weather_indicated_sentence(zone, temp)

    return ""



def is_missing_file_result(value: str) -> bool:
    """Détecte les retours de lecture fichier introuvable."""
    lowered = str(value or "").strip().lower()

    missing_markers = [
        "fichier introuvable",
        "file not found",
        "no such file or directory",
        "aucun fichier",
        "chemin introuvable",
        "not found",
    ]

    return any(marker in lowered for marker in missing_markers)


def extract_voice_file_excerpt(file_text: str, max_lines: int = 45, max_chars: int = 1800) -> str:
    """Prépare un extrait lisible d'un fichier pour la voix."""
    raw = str(file_text or "").strip()

    if not raw:
        return ""

    lines = raw.splitlines()
    excerpt = "\n".join(lines[:max_lines]).strip()

    if len(lines) > max_lines:
        excerpt += "\n..."

    if len(excerpt) > max_chars:
        excerpt = excerpt[:max_chars].rsplit("\n", 1)[0].rstrip() + "\n..."

    return excerpt


def extract_voice_command_output(command_output: str, max_chars: int = 1200) -> str:
    """Prépare une sortie de commande lisible pour la voix."""
    output = str(command_output or "").strip()

    if not output:
        return ""

    if len(output) > max_chars:
        output = output[:max_chars].rsplit("\n", 1)[0].rstrip() + "\n..."

    return output



def nova_observation_has_loop_prompt(text: str) -> bool:
    """Vérifie si une observation propose déjà une suite d'actions."""
    value = str(text or "").lower()

    markers = [
        "tu peux dire",
        "actions possibles",
        "choisis",
        "choix 1",
        "nova choix",
        "nova retour",
        "nova accueil",
        "nova observe",
    ]

    return any(marker in value for marker in markers)


def nova_append_observation_loop_prompt(display_text: str) -> str:
    """Force la boucle observer → proposer → agir → réobserver.

    Règle :
    une observation ne doit jamais se terminer sans proposition d'action.
    """
    display = str(display_text or "").strip()

    if not display:
        return ""

    if nova_observation_has_loop_prompt(display):
        return display

    lowered = display.lower()

    # Terminal : pas de faux choix numérotés si les choix ne sont pas câblés.
    if "application active : terminal" in lowered or "contexte observé : terminal" in lowered:
        return (
            display
            + "\n\nActions possibles :"
            + "\n- Nova liste le workspace"
            + "\n- Nova exécute pwd"
            + "\n- Nova lis un fichier"
            + "\n- Nova lance un test"
            + "\n- Nova observe"
        )

    # Finder : tant que les choix Finder complets ne sont pas câblés,
    # on propose uniquement des actions réellement existantes.
    if "application active : finder" in lowered or "contexte observé : finder" in lowered:
        return (
            display
            + "\n\nActions possibles :"
            + "\n- Nova observe"
            + "\n- Nova retour"
            + "\n- Nova accueil"
            + "\n- Nova ouvre Finder"
            + "\n- Nova liste le workspace"
        )

    # Web / Chrome / session de navigation : les choix UI doivent être utilisables.
    if (
        "voici ce que je vois" in lowered
        or "navigation / liens" in lowered
        or "contenu :" in lowered
        or "vidéos / médias" in lowered
        or "recherche :" in lowered
    ):
        return (
            display
            + "\nTu peux dire : Nova choix 1, Nova retour, Nova accueil, Nova observe, ou Nova descends."
        )

    # Fallback universel : on ne laisse jamais une observation finir sèchement.
    return (
        display
        + "\n\nActions possibles :"
        + "\n- Nova observe"
        + "\n- Nova retour"
        + "\n- Nova accueil"
        + "\n- Nova descends"
    )


def nova_parse_json_like(value):
    """Parse un résultat dict ou JSON string."""
    if isinstance(value, dict):
        return value

    try:
        import json
        return json.loads(str(value or ""))
    except Exception:
        return None


def nova_format_choices_display_from_data(data, header="Voici ce que je vois maintenant."):
    """Convertit un payload UI_CHOICES_READY en affichage avec proposition."""
    if not isinstance(data, dict):
        return ""

    choices = data.get("choices", [])

    if not isinstance(choices, list) or not choices:
        return ""

    if "format_ui_choices_grouped" in globals():
        formatted = format_ui_choices_grouped(choices, limit=80)
    else:
        lines = []
        for item in choices[:80]:
            if not isinstance(item, dict):
                continue
            index = item.get("index", "")
            label = str(item.get("display_label") or item.get("label") or item.get("text") or "").strip()
            kind = str(item.get("type") or "").strip()
            if label:
                lines.append(f"{index}. {label}" + (f" — {kind}" if kind else ""))
        formatted = "\n".join(lines)

    page_title = str(data.get("page_title", "") or "").strip()
    header = str(header or "Voici ce que je vois maintenant.").strip()

    if page_title and "Page :" not in header:
        header += "\nPage : " + page_title

    return nova_append_observation_loop_prompt(header + "\n" + formatted)


def nova_render_observation_result(action, step=None, step_result=None, goal=""):
    """Rendu universel : toute observation retourne affichage + proposition."""
    step = step if isinstance(step, dict) else {}
    action = str(action or "").strip()

    data = nova_parse_json_like(step_result)

    if not isinstance(data, dict):
        return ""

    status = str(data.get("status", "") or "")

    if status == "ACTIVE_CONTEXT_OBSERVED":
        display_text = str(data.get("display_text", "") or "").strip()

        if display_text:
            display = nova_append_observation_loop_prompt(display_text)
            spoken = "Observation affichée. Choisis une action dans le terminal."
            return display + NOVA_SPEAK_MARKER + spoken

        list_data = data.get("list_data", {})

        if isinstance(list_data, dict):
            display = nova_format_choices_display_from_data(list_data)

            if display:
                spoken = "Liste affichée. Choisis un numéro ou dis retour."
                return display + NOVA_SPEAK_MARKER + spoken

    if status == "UI_CHOICES_READY":
        display = nova_format_choices_display_from_data(data)

        if display:
            spoken = "Liste affichée. Choisis un numéro ou dis retour."
            return display + NOVA_SPEAK_MARKER + spoken

    list_data = data.get("list_data", {})

    if isinstance(list_data, dict) and list_data.get("status") == "UI_CHOICES_READY":
        if action == "chrome_scroll_and_observe":
            header = "J'ai fait défiler la page.\nVoici ce que je vois maintenant."
        elif action == "chrome_navigation_back":
            header = "Je suis revenu en arrière.\nVoici ce que je vois maintenant."
        elif action == "chrome_navigation_home":
            header = "Je suis revenu à l'accueil.\nVoici ce que je vois maintenant."
        elif action == "chrome_open_ui_choice_and_observe":
            header = "J'ai ouvert le choix sélectionné.\nVoici ce que je vois maintenant."
        elif action == "app_open_ui_choice_and_observe":
            header = "J'ai ouvert le choix sélectionné.\nVoici ce que je vois maintenant."
        elif action == "chrome_resume_media_and_observe":
            header = "J'ai relancé la lecture.\nVoici ce que je vois maintenant."
        elif action == "chrome_focus_or_open_target_and_observe":
            target = str(data.get("target", "") or step.get("target") or step.get("text") or "la cible demandée").strip()
            header = "J'ai observé : " + target + ".\nVoici ce que je vois maintenant."
        else:
            header = "Voici ce que je vois maintenant."

        display = nova_format_choices_display_from_data(list_data, header=header)

        if display:
            spoken = "Nouvelle observation affichée. Choisis un numéro ou dis retour."
            return display + NOVA_SPEAK_MARKER + spoken

    if status == "TARGET_TAB_OBSERVED":
        target = str(data.get("target", "") or step.get("target") or step.get("text") or "la cible demandée").strip()
        list_data = data.get("list_data", {})

        if isinstance(list_data, dict):
            display = nova_format_choices_display_from_data(
                list_data,
                header="J'ai observé : " + target + ".\nVoici ce que je vois maintenant."
            )

            if display:
                spoken = "Cible observée. Choisis un numéro ou dis retour."
                return display + NOVA_SPEAK_MARKER + spoken

    if action == "observe_chrome" and status == "ok":
        title = str(data.get("title", "") or "").strip()
        url = str(data.get("url", "") or "").strip()
        elements = data.get("elements", [])

        lines = []

        if title:
            lines.append("Page : " + title)

        if url:
            lines.append("URL : " + url)

        if isinstance(elements, list) and elements:
            lines.append("")
            lines.append("Éléments visibles :")

            for index, el in enumerate(elements[:40], start=1):
                if not isinstance(el, dict):
                    continue

                label = str(
                    el.get("text", "")
                    or el.get("label", "")
                    or el.get("href", "")
                    or ""
                ).strip()

                kind = str(el.get("tag", "") or el.get("role", "") or "element").strip()

                if label:
                    lines.append(str(index) + ". " + label + " — " + kind)

        if lines:
            display = nova_append_observation_loop_prompt(
                "Voici ce que je vois maintenant.\n" + "\n".join(lines)
            )
            spoken = "Observation Chrome affichée. Choisis une action dans le terminal."
            return display + NOVA_SPEAK_MARKER + spoken

    return ""

def nova_render_latest_app_ui_choices_reply(action, step=None):
    """Rendu de secours : si le résultat app_ui n'arrive pas au vocal, relire memory/app_ui_choices.json."""
    action = str(action or "").strip()
    step = step if isinstance(step, dict) else {}

    if action not in ("app_list_visible_ui_choices", "app_open_ui_choice_and_observe"):
        return ""

    try:
        import json
        from pathlib import Path

        root = Path(__file__).resolve().parent
        path = root / "memory" / "app_ui_choices.json"

        if not path.exists():
            return ""

        data = json.loads(path.read_text(encoding="utf-8"))

    except Exception:
        return ""

    if not isinstance(data, dict):
        return ""

    if data.get("status") != "UI_CHOICES_READY":
        return ""

    choices = data.get("choices", [])

    if not isinstance(choices, list) or not choices:
        return ""

    requested = str(
        step.get("target_app")
        or step.get("app_name")
        or step.get("text")
        or ""
    ).strip()

    observed = str(
        data.get("app_name")
        or data.get("page_title")
        or ""
    ).strip()

    header = "Voici ce que je vois maintenant."

    if observed:
        header += "\nPage : " + observed

    display = nova_format_choices_display_from_data(data, header=header)

    if not display:
        return ""

    if requested and observed and requested.lower() not in observed.lower() and observed.lower() not in requested.lower():
        display = (
            "Attention : l'application demandée était "
            + requested
            + ", mais l'application observée est "
            + observed
            + ".\n"
            + display
        )

    if observed:
        spoken = "J'ai affiché l'interface de " + observed + ". Choisis un numéro ou dis retour."
    else:
        spoken = "J'ai affiché l'interface de l'application. Choisis un numéro ou dis retour."

    return display + NOVA_SPEAK_MARKER + spoken

def build_voice_action_sentence(action: str, step=None, step_result=None, goal: str = "") -> str:
    """Construit une réponse vocale/terminal sans phrase technique sèche."""
    step = step if isinstance(step, dict) else {}
    action = str(action or "").strip()

    observation_reply = nova_render_observation_result(action, step, step_result, goal)

    if observation_reply:
        return observation_reply

    app_ui_memory_reply = nova_render_latest_app_ui_choices_reply(action, step)

    if app_ui_memory_reply:
        return app_ui_memory_reply


    def finish(display_text, spoken_text=None):
        display = nova_append_observation_loop_prompt(str(display_text or "").strip())

        if not display:
            display = nova_append_observation_loop_prompt("Action exécutée.")

        spoken = str(spoken_text or "Action exécutée. Choisis une action dans le terminal.").strip()

        return display + NOVA_SPEAK_MARKER + spoken

    if action == "get_weather_forecast":
        data = nova_parse_json_like(step_result)

        if isinstance(data, dict):
            status = data.get("status", "")

            if status == "WEATHER_FORECAST_OK":
                return finish(str(data.get("sentence", "") or "Voici la météo demandée."), "Météo affichée.")

            if status == "WEATHER_NEEDS_LOCATION":
                return finish("Indique la ville ou la zone météo à analyser.", "Indique la zone météo.")

            if status == "WEATHER_LOCATION_NOT_FOUND":
                return finish("Je n'ai pas trouvé cette zone météo.", "Zone météo introuvable.")

            if status == "WEATHER_FORECAST_ERROR":
                return finish("Je n'ai pas réussi à récupérer la météo.", "Erreur météo.")

        return finish("Je n'ai pas réussi à lire le résultat météo.", "Erreur lecture météo.")

    if action == "list_workspace":
        return finish("J'ai listé le workspace.", "Workspace listé.")

    if action == "open_app":
        target = compact_voice_target(
            step.get("app_name")
            or step.get("text")
            or step.get("command")
        )

        if target:
            return finish("J'ai ouvert l'application : " + target + ".", "Application ouverte.")

        return finish("J'ai ouvert l'application demandée.", "Application ouverte.")

    if action in ("chrome_open_url", "open_url"):
        target = compact_voice_target(
            step.get("url")
            or step.get("text")
            or step.get("command")
        )

        if target:
            return finish("J'ai ouvert la page : " + target + ".", "Page ouverte.")

        return finish("J'ai ouvert la page demandée.", "Page ouverte.")

    if action == "observe_active_context":
        return finish("Observation demandée, mais le résultat est incomplet.", "Observation incomplète.")

    if action in (
        "chrome_list_visible_ui_choices",
        "chrome_list_ui_choices",
        "chrome_scroll_and_observe",
        "chrome_focus_or_open_target_and_observe",
        "chrome_open_ui_choice_and_observe",
        "chrome_navigation_back",
        "chrome_navigation_home",
        "observe_chrome",
    ):
        return finish("Action exécutée, mais l'observation exploitable n'a pas été retournée.", "Observation incomplète.")

    if action == "chrome_open_ui_choice":
        return finish("J'ai tenté d'ouvrir le choix sélectionné.", "Choix traité.")

    if action == "chrome_resume_media":
        return finish("J'ai traité la demande de reprise du média.", "Média relancé.")

    if action == "chrome_resume_media_and_observe":
        return finish("J'ai relancé la lecture et observé la page.", "Lecture relancée.")

    if action == "chrome_pause_media":
        return finish("J'ai traité la demande d'arrêt du média.", "Média traité.")

    if action == "chrome_pause_youtube_video":
        return finish("J'ai traité la demande d'arrêt de la vidéo YouTube.", "Vidéo traitée.")

    if action == "chrome_open_youtube_choice":
        return finish("J'ai traité le choix YouTube sélectionné.", "Choix YouTube traité.")

    if action == "chrome_verify_youtube_video_started":
        return finish("J'ai vérifié l'état de la vidéo YouTube.", "Vérification effectuée.")

    if action == "chrome_click_youtube_best_result":
        return finish("J'ai traité le meilleur résultat YouTube détecté.", "Résultat YouTube traité.")

    if action == "chrome_click_text":
        target = compact_voice_target(step.get("text"))

        if target:
            return finish("J'ai cliqué sur : " + target + ".", "Clic effectué.")

        return finish("J'ai cliqué dans Chrome.", "Clic effectué.")

    if action == "chrome_fill_active_or_first_input":
        target = compact_voice_target(step.get("text"))

        if target:
            return finish("J'ai saisi : " + target + ".", "Saisie effectuée.")

        return finish("J'ai saisi le texte demandé.", "Saisie effectuée.")

    if action == "press_enter_key":
        return finish("J'ai validé avec Entrée.", "Entrée validée.")

    if action == "chrome_get_page_text":
        weather_answer = extract_weather_temperature_from_page_text(step_result, goal)

        if weather_answer:
            return finish(weather_answer, "Information lue.")

        excerpt = extract_voice_page_excerpt(step_result)

        if excerpt:
            return finish("Voici ce que je lis :\n" + excerpt, "Texte lu.")

        return finish("Je n'ai pas trouvé de texte lisible sur la page.", "Aucun texte lisible.")

    if action == "chrome_get_active_title":
        return finish("J'ai lu le titre de l'onglet.", "Titre lu.")

    if action == "chrome_list_tabs":
        return finish("J'ai listé les onglets Chrome.", "Onglets listés.")

    if action == "focus_chrome_tab_containing":
        target = compact_voice_target(step.get("text") or step.get("command"))

        if target:
            return finish("J'ai basculé sur l'onglet : " + target + ".", "Onglet activé.")

        return finish("J'ai changé d'onglet Chrome.", "Onglet activé.")

    if action == "chrome_fill_chatgpt_input":
        return finish("J'ai écrit dans ChatGPT.", "Message écrit.")

    if action == "chrome_submit_chatgpt":
        return finish("J'ai envoyé le message dans ChatGPT.", "Message envoyé.")

    if action == "chrome_get_last_assistant_message":
        return finish("J'ai lu la dernière réponse ChatGPT.", "Réponse lue.")

    if action == "run_shell":
        if step.get("voice_direct") or step.get("voice_result"):
            output = extract_voice_command_output(step_result)

            if output:
                return finish(output, "Résultat affiché.")

            return finish("Commande exécutée, mais aucun résultat lisible n'a été retourné.", "Commande exécutée.")

        return finish("J'ai exécuté la commande.", "Commande exécutée.")

    if action == "write_file":
        target = compact_voice_target(step.get("path") or step.get("file"))

        if target:
            return finish("J'ai écrit le fichier : " + target + ".", "Fichier écrit.")

        return finish("J'ai écrit le fichier.", "Fichier écrit.")

    if action == "create_project":
        target = compact_voice_target(step.get("name") or step.get("text"))

        if target:
            return finish("J'ai créé le projet : " + target + ".", "Projet créé.")

        return finish("J'ai créé le projet.", "Projet créé.")

    if action == "open_vscode":
        return finish("J'ai ouvert VS Code.", "VS Code ouvert.")

    if action == "open_file_in_vscode":
        target = compact_voice_target(step.get("path") or step.get("file"))

        if target:
            return finish("J'ai ouvert " + target + " dans VS Code.", "Fichier ouvert dans VS Code.")

        return finish("J'ai ouvert le fichier dans VS Code.", "Fichier ouvert.")

    if action == "save_current_file_in_vscode":
        return finish("J'ai sauvegardé le fichier dans VS Code.", "Fichier sauvegardé.")

    if action == "read_file":
        target = compact_voice_target(step.get("path") or step.get("file"))

        if is_missing_file_result(step_result):
            if target:
                return finish("Je n'ai pas trouvé le fichier : " + target + ".", "Fichier introuvable.")

            return finish("Je n'ai pas trouvé le fichier demandé.", "Fichier introuvable.")

        excerpt = extract_voice_file_excerpt(step_result)

        if excerpt:
            if target:
                return finish("Voici le contenu de " + target + " :\n" + excerpt, "Fichier lu.")

            return finish("Voici le contenu du fichier :\n" + excerpt, "Fichier lu.")

        if target:
            return finish("J'ai lu le fichier : " + target + ".", "Fichier lu.")

        return finish("J'ai lu le fichier.", "Fichier lu.")

    action_label = humanize_voice_action(action) if action else "action inconnue"

    return finish("Action exécutée : " + action_label + ".", "Action exécutée.")



def format_ui_choices_grouped(choices, limit=80):
    order = [
        "Vidéos / médias",
        "Contenu",
        "Recherche",
        "Actions",
        "Affichage / page",
        "Navigation / liens",
        "Services / annonces",
        "Autres"
    ]

    grouped = {}

    for item in choices[:int(limit or 80)]:
        if not isinstance(item, dict):
            continue

        category = str(item.get("category", "") or "Autres")
        grouped.setdefault(category, []).append(item)

    lines = []

    for category in order:
        items = grouped.get(category, [])

        if not items:
            continue

        lines.append("")
        lines.append(category + " :")

        for item in items:
            index = item.get("index", "")
            label = str(
                item.get("display_label")
                or item.get("label")
                or ""
            ).strip()
            item_type = str(item.get("type", "") or "").strip()

            if item_type:
                lines.append(f"{index}. {label} — {item_type}")
            else:
                lines.append(f"{index}. {label}")

    for category, items in grouped.items():
        if category in order:
            continue

        if not items:
            continue

        lines.append("")
        lines.append(category + " :")

        for item in items:
            index = item.get("index", "")
            label = str(
                item.get("display_label")
                or item.get("label")
                or ""
            ).strip()
            item_type = str(item.get("type", "") or "").strip()

            if item_type:
                lines.append(f"{index}. {label} — {item_type}")
            else:
                lines.append(f"{index}. {label}")

    return "\n".join(lines).strip()



def extract_weather_sentence_from_nova_result(result):
    """Extrait récursivement la phrase météo réelle depuis un résultat NOVA."""
    import json

    def parse_json_string(value):
        if not isinstance(value, str):
            return None

        raw = value.strip()

        if not raw:
            return None

        if not (
            raw.startswith("{")
            or raw.startswith("[")
        ):
            return None

        try:
            return json.loads(raw)
        except Exception:
            return None

    def walk(value):
        parsed = parse_json_string(value)

        if parsed is not None:
            found = walk(parsed)
            if found:
                return found

        if isinstance(value, dict):
            if value.get("status") == "WEATHER_FORECAST_OK":
                sentence = str(value.get("sentence", "") or "").strip()

                if sentence:
                    return sentence

            for child in value.values():
                found = walk(child)

                if found:
                    return found

        if isinstance(value, list):
            for child in value:
                found = walk(child)

                if found:
                    return found

        return ""

    return walk(result)


def _nova_get_structured_plan_payload_for_voice(result):
    if not isinstance(result, dict):
        return None

    if result.get("status") == "structured_plan_executed":
        return result

    payload = result.get("result")

    if isinstance(payload, dict) and payload.get("status") == "structured_plan_executed":
        return payload

    if isinstance(payload, dict):
        nested = payload.get("result")
        if isinstance(nested, dict) and nested.get("status") == "structured_plan_executed":
            return nested

    return None


def _nova_voice_summary_for_structured_plan(result):
    payload = _nova_get_structured_plan_payload_for_voice(result)

    if not isinstance(payload, dict):
        return None

    results = payload.get("results", [])

    if not isinstance(results, list) or not results:
        return None

    actions = []
    lines = []

    project_name = ""
    written_file = ""
    compile_ok = False
    runtime_ok = False
    vscode_opened = False

    mail_ok = False
    mail_error = ""

    for entry in results:
        if not isinstance(entry, dict):
            continue

        step = entry.get("step", {})
        raw_result = str(entry.get("result", "") or "")

        if not isinstance(step, dict):
            continue

        action = str(step.get("action", "") or "")
        actions.append(action)

        if action == "create_project":
            project_name = str(step.get("name") or step.get("text") or "").strip()
            lines.append("Projet créé : " + (project_name or "projet"))

        elif action == "write_file":
            written_file = str(step.get("path") or step.get("file") or "").strip()
            lines.append("Fichier écrit : " + (written_file or "fichier"))

        elif action == "run_shell":
            command = str(step.get("command") or "")

            # MAIL_SEND_OK doit être détecté avant les tests génériques contenant printf/python3.
            if "MAIL_SEND_OK" in raw_result:
                mail_ok = True
                lines.append("Mail envoyé : OK")

            elif "MAIL_SEND_ERROR" in raw_result or "MAIL_SEND_BLOCKED" in raw_result:
                mail_error = raw_result[:500]
                lines.append("Mail non envoyé : " + mail_error)

            elif "py_compile" in command:
                if "Traceback" not in raw_result and "SyntaxError" not in raw_result and "Error" not in raw_result:
                    compile_ok = True
                    lines.append("Compilation Python : OK")
                else:
                    lines.append("Compilation Python : erreur")

            elif "printf" in command or "python3 " in command or "pytest" in command:
                if "Traceback" not in raw_result and "SyntaxError" not in raw_result and "Error" not in raw_result:
                    runtime_ok = True
                    lines.append("Test runtime : OK")
                else:
                    lines.append("Test runtime : erreur")

            elif "MAIL_SEND_OK" in raw_result:
                mail_ok = True
                lines.append("Mail envoyé : OK")

            elif "MAIL_SEND_ERROR" in raw_result or "MAIL_SEND_BLOCKED" in raw_result:
                mail_error = raw_result[:500]
                lines.append("Mail non envoyé : " + mail_error)

        elif action == "open_vscode":
            vscode_opened = True
            target = str(step.get("path") or step.get("text") or "").strip()
            lines.append("VS Code ouvert" + ((" sur : " + target) if target else "."))

        elif action == "open_app":
            app_name = str(step.get("app_name") or step.get("text") or "").strip()
            if app_name:
                lines.append("Application ouverte : " + app_name)

    is_dev_plan = (
        "create_project" in actions
        or "write_file" in actions
        or ("open_vscode" in actions and "run_shell" in actions)
    )

    is_mail_plan = (
        "open_app" in actions
        and "run_shell" in actions
        and (mail_ok or mail_error)
    )

    if is_dev_plan:
        display = "Action développeur terminée.\n" + "\n".join("- " + line for line in lines)

        spoken = "Projet créé"

        if project_name:
            spoken = "Projet " + project_name + " créé"

        if written_file:
            spoken += ", fichier écrit"

        if compile_ok:
            spoken += ", compilation validée"

        if runtime_ok:
            spoken += ", test runtime validé"

        if vscode_opened:
            spoken += ", VS Code ouvert"

        return display + NOVA_SPEAK_MARKER + spoken + "."

    if is_mail_plan:
        display = "Action Mail terminée.\n" + "\n".join("- " + line for line in lines)

        if mail_ok:
            spoken = "Mail envoyé."
        else:
            spoken = "Mail non envoyé. Une erreur est affichée."

        return display + NOVA_SPEAK_MARKER + spoken

    return None

def build_voice_reply(result):
    structured_plan_reply = _nova_voice_summary_for_structured_plan(result)
    if structured_plan_reply:
        return structured_plan_reply

    """Construit la réponse vocale : priorité à la dernière observation exploitable."""
    try:
        # WEATHER_SPOKEN_SENTENCE_FIX_V1
        weather_sentence = extract_weather_sentence_from_nova_result(result)

        if weather_sentence:
            display = (
                weather_sentence
                + "\n\nActions possibles :"
                + "\n- Nova observe"
                + "\n- Nova retour"
                + "\n- Nova accueil"
                + "\n- Nova descends"
            )

            return display + NOVA_SPEAK_MARKER + weather_sentence

        if not isinstance(result, dict):
            return nova_append_observation_loop_prompt("Commande traitée.") + NOVA_SPEAK_MARKER + "Commande traitée."

        status = result.get("status")
        goal_text = str(result.get("goal", "") or "")

        if status == "empty_input":
            return ""

        if status == "exit_requested":
            return "Arrêt du mode vocal."

        payload = result.get("result", result)

        if isinstance(payload, dict) and isinstance(payload.get("result"), dict):
            payload = payload.get("result")

        action_records = []

        if isinstance(payload, dict):
            results = payload.get("results", [])

            if isinstance(results, list):
                for item in results:
                    if not isinstance(item, dict):
                        continue

                    step = item.get("step", {})

                    if isinstance(step, dict) and step.get("action"):
                        action_records.append({
                            "action": str(step.get("action")),
                            "step": step,
                            "result": item.get("result")
                        })

            if not action_records:
                steps_analysis = payload.get("steps_analysis", [])

                if isinstance(steps_analysis, list):
                    for step in steps_analysis:
                        if isinstance(step, dict) and step.get("action"):
                            action_records.append({
                                "action": str(step.get("action")),
                                "step": step,
                                "result": None
                            })

        if action_records:
            rendered = []

            for record in action_records:
                reply = build_voice_action_sentence(
                    record.get("action"),
                    record.get("step"),
                    record.get("result"),
                    goal_text
                )

                if reply:
                    rendered.append(reply)

            if rendered:
                observation_markers = (
                    "Voici ce que je vois maintenant",
                    "Actions possibles",
                    "Tu peux dire",
                    "Navigation / liens",
                    "Vidéos / médias",
                    "Recherche :",
                    "Contenu :",
                )

                for reply in reversed(rendered):
                    display, spoken = split_voice_display_spoken_reply(reply)

                    if any(marker in display for marker in observation_markers):
                        return reply

                return rendered[-1]

        if status:
            display = nova_append_observation_loop_prompt("Commande exécutée par Nova.")
            return display + NOVA_SPEAK_MARKER + "Commande exécutée."

        display = nova_append_observation_loop_prompt("Commande vocale traitée.")
        return display + NOVA_SPEAK_MARKER + "Commande traitée."

    except Exception as e:
        display = nova_append_observation_loop_prompt("Erreur de rendu vocal NOVA : " + str(e))
        return display + NOVA_SPEAK_MARKER + "Erreur de rendu vocal."


def execute_user_command(user_input: str, system_state: str):
    from engine.nova_engine import execute_nova_command

    return execute_nova_command(user_input, system_state)


def execute_web_user_command(user_input: str, system_state: str):
    """Exécute une commande strictement web : aucune route application."""
    from engine.nova_engine import execute_nova_web_command

    return execute_nova_web_command(user_input, system_state)


def execute_app_user_command(user_input: str, system_state: str):
    """Exécute une commande strictement applications : aucune route web."""
    from engine.nova_engine import execute_nova_app_command

    return execute_nova_app_command(user_input, system_state)


def is_global_weather_voice_command(user_input: str) -> bool:
    """Détecte la météo comme exception globale avant le split des modes."""
    try:
        from engine.nova_engine import normalize_weather_question_goal_plan
        return bool(normalize_weather_question_goal_plan(user_input))
    except Exception:
        return False



def is_voice_stop_request(user_input: str) -> bool:
    """Détecte un arrêt vocal même dans une phrase naturelle."""
    import re

    raw = str(user_input or "").strip()
    lowered = raw.lower().strip(" .,!?:;")

    voice_media_stop_terms_v1 = [
        "vidéo",
        "video",
        "clip",
        "titre",
        "musique",
        "chanson",
        "son",
        "lecture",
        "youtube",
    ]

    if any(term in lowered for term in voice_media_stop_terms_v1):
        return False


    exact_stops = {
        "stop",
        "arrêt",
        "arrete",
        "arrête",
        "quitte",
        "quit",
        "exit",
        "kit",
        "allj",
        "állj",
    }

    if lowered in exact_stops:
        return True

    stop_patterns = [
        r"\barrête\b",
        r"\barrêtes\b",
        r"\btu\s+arrêtes\b",
        r"\ballj\b",
        r"\bállj\b",
        r"\barrete\b",
        r"\bstop\b",
        r"\bquitte\b",
        r"\btermine\b",
        r"\bcoupe\b.*\b(vocal|voix|nova)\b",
        r"\barrête\b.*\b(vocal|voix|nova)\b",
        r"\barrete\b.*\b(vocal|voix|nova)\b",
    ]

    return any(re.search(pattern, lowered, flags=re.IGNORECASE) for pattern in stop_patterns)



def is_likely_voice_noise(user_input: str) -> bool:
    """Filtre quelques transcriptions vocales manifestement parasites."""
    import re

    raw = str(user_input or "").strip()
    lowered = raw.lower().strip(" .,!?:;")

    if not lowered:
        return True

    known_noise_patterns = [
        r"^sve\s+je\s+tu",
        r"^sve\s+.*\bno\b",
        r"^cve\s+je",
        r"^ajt$",
        r"^aj t$",
        r"^yo,?\s*jimmy",
        r"^[\uac00-\ud7af\s,!?.]+$",
        r"^[\u0400-\u04FF\s,!?.]+$",
        r"^арайт$",
        r"^arait$",
        r"^all right$",
        r"^alright$",
    ]

    if any(re.search(pattern, lowered) for pattern in known_noise_patterns):
        return True

    return False


def is_actionable_voice_command(voice_command=None, *args, **kwargs):
    """Détermine si une commande vocale doit être exécutée par NOVA."""
    import re
    import unicodedata

    if voice_command is None:
        voice_command = kwargs.get("command", kwargs.get("text", ""))

    raw = str(voice_command or "").strip()

    if not raw:
        return False

    lowered = raw.lower().strip()

    normalized = unicodedata.normalize("NFKD", lowered)
    plain = normalized.encode("ascii", "ignore").decode("ascii")
    plain = plain.replace("’", "'")
    plain = re.sub(r"\s+", " ", plain).strip(" \t\n\r,;:.!?")

    if not plain:
        return False

    only_noise = {
        "nova",
        "nouva",
        "nava",
        "ok nova",
        "hey nova",
        "allo nova",
    }

    if plain in only_noise:
        return False

    if re.search(r"\b(arrete|arret|stop|quitte|quit|sort|termine|annule|cancel)\b", plain):
        return True

    if re.search(r"\b(observe|regarde|analyse|analyser|affich\w*|liste|montre|vois|voir)\b", plain):
        return True

    if re.search(r"\b(liens?|choix|actions?|elements?|boutons?|videos?|medias?)\b", plain):
        return True

    if re.search(r"\b(ouvre|ouvrir|lance|demarre|demarrer|va sur|vas sur|accede|acceder|active|bascule|passe sur)\b", plain):
        return True

    if re.search(r"\b(recherche|chercher|cherche|google|youtube|yt)\b", plain):
        return True

    if re.search(r"\b(clique|clic|click|choisis|choisir|choix|selectionne|selectionner|valide|ouvre le choix)\b", plain):
        return True

    number_words = (
        "zero|un|une|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|"
        "premier|premiere|deuxieme|second|seconde|troisieme|quatrieme|cinquieme"
    )

    if re.fullmatch(r"(?:le |la |choix )?(?:" + number_words + r"|\d+)", plain):
        return True

    if re.search(r"\b(?:choix|le|la)\s+(?:" + number_words + r"|\d+)\b", plain):
        return True

    if re.search(r"\b(descend|descends|defile|scroll|bas|monte|remonte|haut)\b", plain):
        return True

    if re.search(r"\b(retour|arriere|precedent|accueil|home)\b", plain):
        return True

    if re.search(r"\b(ecris|ecrit|tape|saisis|saisie|envoie|entre|entree|corrige|modifie)\b", plain):
        return True

    if re.search(r"\b(lis|lire|cree|creer|creation|supprime|efface|teste|test|execute|execution|workspace|fichier|dossier|terminal|finder|vscode|code)\b", plain):
        return True

    if re.search(r"\b(meteo|temps|temperature|pluie|soleil|neige)\b", plain):
        return True

    if re.search(r"https?://|(?:[a-z0-9-]+\.)+[a-z]{2,}", plain):
        return True

    return False


def extract_nova_wake_command(text):
    """Extrait la commande après le mot de réveil vocal Nova/Nouva/Nava/No va."""
    import re

    raw = str(text or "").strip()

    if not raw:
        return None

    wake_pattern = r"(?i)(^|[\s,;:.!?])(?:nova|nouva|nava|no\s+va)(?=$|[\s,;:.!?])"

    match = re.search(wake_pattern, raw)

    if not match:
        return None

    command = raw[match.end():].strip(" \t\n\r,;:.!?")

    command = re.sub(
        wake_pattern,
        " ",
        command,
        flags=re.IGNORECASE
    )

    command = re.sub(r"\s*,\s*,+\s*", ", ", command)
    command = re.sub(r",\s*,", ",", command)
    command = re.sub(r"\s+([,;:.!?])", r"\1", command)
    command = re.sub(r"([,;:.!?])\s*([,;:.!?])+", r"\1 ", command)
    command = re.sub(r"\s+", " ", command).strip(" \t\n\r,;:.!?")

    if not command:
        return None

    return command



def handle_voice_mode_command(user_input: str) -> str:
    """Gère les commandes vocales de changement/lecture de mode NOVA."""
    try:
        from tools.voice_mode_tools import (
            detect_voice_mode_command,
            get_voice_mode,
            set_voice_mode,
            voice_mode_label,
        )

        detected = detect_voice_mode_command(user_input)

        if not detected:
            return ""

        action = detected.get("action", "")

        if action == "set":
            mode = detected.get("mode", "")
            set_voice_mode(mode, source="agent.py voice_loop")
            label = voice_mode_label(mode)
            spoken = "Mode " + label + " activé."
            display = (
                spoken
                + "\n\nMode actif : "
                + label
                + "\n- chat : conversation libre sans action système."
                + "\n- applications : observation et contrôle des applications macOS."
                + "\n- web : navigation Chrome et profils web."
            )
            return display + NOVA_SPEAK_MARKER + spoken

        if action == "get":
            mode = get_voice_mode()
            label = voice_mode_label(mode)
            spoken = "Tu es actuellement en mode " + label + "."
            return spoken + NOVA_SPEAK_MARKER + spoken

    except Exception as e:
        spoken = "Erreur pendant la lecture du mode vocal."
        display = spoken + " " + str(e)
        return display + NOVA_SPEAK_MARKER + spoken

    return ""


def get_current_voice_mode() -> str:
    """Retourne le mode vocal courant, avec fallback web."""
    try:
        from tools.voice_mode_tools import get_voice_mode
        return get_voice_mode()
    except Exception:
        return "web"


def execute_voice_chat_mode_command(user_input: str) -> str:
    """Mode chat : réponse conversationnelle sans action système."""
    try:
        from tools.voice_tools import generate_voice_reply
        reply = str(generate_voice_reply(user_input) or "").strip()
    except Exception as e:
        reply = "Erreur conversation vocale : " + str(e)

    if not reply:
        reply = "Je n'ai pas généré de réponse."

    return reply + NOVA_SPEAK_MARKER + reply


def _nova_compact_text(value: str, max_chars: int = 1200) -> str:
    text = str(value or "").strip()

    if len(text) <= max_chars:
        return text

    return text[:max_chars].rsplit("\n", 1)[0].rstrip() + "\n..."


def _nova_mode_applications_is_observation(command: str) -> bool:
    lowered = str(command or "").lower()
    markers = [
        "observe",
        "regarde",
        "analyse",
        "analyser",
        "qu'est-ce que tu vois",
        "qu est ce que tu vois",
        "que vois-tu",
        "que vois tu",
        "écran",
        "ecran",
        "application active",
    ]
    return any(marker in lowered for marker in markers)


def execute_voice_applications_mode_command(user_input: str) -> str:
    """Mode applications : observe/agit sur l'application macOS active, hors route web directe."""
    try:
        from tools.desktop_context_tools import get_frontmost_app
        from tools.vision_tools import screenshot_and_ocr

        desktop_context = get_frontmost_app()
        app_name = desktop_context.get("app_name", "application active") if isinstance(desktop_context, dict) else "application active"
        screen = screenshot_and_ocr()
        screen_text = screen.get("text", "") if isinstance(screen, dict) else ""

        if _nova_mode_applications_is_observation(user_input):
            excerpt = _nova_compact_text(screen_text, max_chars=1600)
            if not excerpt:
                excerpt = "Aucun texte OCR exploitable détecté."

            display = (
                "Mode applications.\n"
                + "Application active : " + str(app_name) + "\n\n"
                + "Texte visible :\n" + excerpt + "\n\n"
                + "Actions possibles :\n"
                + "- Nova observe\n"
                + "- Nova clique sur le texte visible\n"
                + "- Nova écris un texte\n"
                + "- Nova mode web"
            )
            spoken = "Mode applications. J'observe " + str(app_name) + "."
            return display + NOVA_SPEAK_MARKER + spoken

        from tools.desktop_agent import build_desktop_plan, execute_desktop_plan

        plan = build_desktop_plan(user_input, screen_text)
        results = execute_desktop_plan(plan)

        display = (
            "Mode applications.\n"
            + "Application active : " + str(app_name) + "\n\n"
            + "Plan desktop :\n"
            + _nova_compact_text(str(plan), max_chars=900)
            + "\n\nRésultat :\n"
            + _nova_compact_text(str(results), max_chars=1400)
        )
        spoken = "Mode applications : action traitée."
        return display + NOVA_SPEAK_MARKER + spoken

    except Exception as e:
        spoken = "Erreur en mode applications."
        display = spoken + " " + str(e)
        return display + NOVA_SPEAK_MARKER + spoken


def _nova_is_voice_web_observe_fast_command(command: str) -> bool:
    text = str(command or "").strip().lower()
    text = text.replace("’", "'")

    exact = {
        "analyse l'onglet actif",
        "analyse onglet actif",
        "observe l'onglet actif",
        "observe onglet actif",
        "analyse la page active",
        "observe la page active",
        "liste les choix visibles",
        "liste les éléments visibles",
        "liste les elements visibles",
    }

    return text in exact


def _nova_execute_voice_web_observe_fast(command: str, source: str = "") -> dict:
    from tools.chrome_dom_tools import chrome_list_visible_ui_choices

    step = {
        "action": "chrome_list_visible_ui_choices",
        "context": command,
        "url": "",
        "command": "",
        "limit": 80,
        "session_guard": False,
        "execution_policy": "voice_web_observe_fast_path_v1",
    }

    raw_result = chrome_list_visible_ui_choices(
        context=command,
        timeout=8,
        limit=80,
        session_guard=False,
    )

    return {
        "status": "done",
        "goal": command,
        "source": source,
        "fast_path": "voice_web_observe_fast_path_v1",
        "result": {
            "status": "structured_plan_executed",
            "steps_analysis": [step],
            "results": [
                {
                    "step": step,
                    "result": raw_result,
                }
            ],
        },
    }


def process_voice_transcription(user_input: str, source: str = "agent.py voice loop") -> dict:
    """Traite une transcription vocale exactement comme agent.py --voice.

    Règles :
    - wake word Nova obligatoire ;
    - la commande envoyée au moteur est nettoyée du wake word ;
    - le routage respecte le mode vocal actif : chat / web / applications ;
    - retourne toujours display_reply + spoken_reply pour UI et terminal.
    """
    raw_text = str(user_input or "").strip()

    if not raw_text:
        return {
            "status": "empty_input",
            "raw_text": raw_text,
            "command": "",
            "display_reply": "",
            "spoken_reply": "",
            "result": None,
        }

    wake_command = extract_nova_wake_command(raw_text)

    if wake_command is None:
        return {
            "status": "ignored_no_wake_word",
            "raw_text": raw_text,
            "command": "",
            "display_reply": "Commande ignorée : mot de réveil Nova absent.",
            "spoken_reply": "",
            "result": None,
        }

    command = wake_command.strip()

    if not command:
        result = execute_user_command(
            "observe",
            source + " empty command fallback"
        )
        voice_reply = build_voice_reply(result)
        display_reply, spoken_reply = split_voice_display_spoken_reply(
            voice_reply or "Commande vocale traitée."
        )

        return {
            "status": "done",
            "raw_text": raw_text,
            "command": "observe",
            "display_reply": display_reply,
            "spoken_reply": spoken_reply,
            "result": result,
        }

    if is_voice_stop_request(command):
        return {
            "status": "exit_requested",
            "raw_text": raw_text,
            "command": command,
            "display_reply": "Arrêt du mode vocal.",
            "spoken_reply": "Arrêt du mode vocal.",
            "result": None,
        }

    mode_reply = handle_voice_mode_command(command)

    if mode_reply:
        voice_reply = mode_reply
        result = {
            "status": "done",
            "goal": command,
            "result": "voice_mode_command"
        }
    elif is_global_weather_voice_command(command):
        result = execute_user_command(
            command,
            source + " global weather route"
        )
        voice_reply = build_voice_reply(result)
    else:
        current_voice_mode = get_current_voice_mode()
        actionable = is_actionable_voice_command(command)

        if current_voice_mode == "chat":
            voice_reply = execute_voice_chat_mode_command(command)
            result = {
                "status": "done",
                "goal": command,
                "result": "voice_chat_mode"
            }
        elif current_voice_mode == "applications":
            if is_likely_voice_noise(command) and not actionable:
                result = execute_app_user_command(
                    "observe l'application active",
                    source + " applications noise fallback observe"
                )
            elif not actionable:
                result = execute_app_user_command(
                    "observe l'application active",
                    source + " applications non actionable fallback observe"
                )
            else:
                result = execute_app_user_command(
                    command,
                    source + " applications mode"
                )

            voice_reply = build_voice_reply(result)
        else:
            if _nova_is_voice_web_observe_fast_command(command):
                result = _nova_execute_voice_web_observe_fast(
                    command,
                    source + " web observe fast path"
                )
            elif is_likely_voice_noise(command) and not actionable:
                result = execute_web_user_command(
                    "observe l'onglet actif",
                    source + " web noise fallback observe"
                )
            elif not actionable:
                result = execute_web_user_command(
                    "observe l'onglet actif",
                    source + " web non actionable fallback observe"
                )
            else:
                result = execute_web_user_command(
                    command,
                    source + " web mode"
                )

            voice_reply = build_voice_reply(result)

    display_reply, spoken_reply = split_voice_display_spoken_reply(
        voice_reply or "Commande vocale traitée."
    )

    return {
        "status": "done",
        "raw_text": raw_text,
        "command": command,
        "display_reply": display_reply,
        "spoken_reply": spoken_reply,
        "result": result,
    }


def voice_loop():
    from tools.voice_tools import record_until_silence, transcribe_audio, speak

    print_agent("Mode vocal Nova actif. Commence tes commandes par Nova. Dis Nova arrête pour sortir.")

    while True:
        try:
            audio_path = record_until_silence()
            user_input = transcribe_audio(audio_path).strip()
        except KeyboardInterrupt:
            print_agent("Arrêt vocal demandé.")
            break
        except Exception as e:
            print_agent(f"Erreur vocale : {e}")
            continue

        if not user_input:
            continue

        print("\nToi voix >")
        print(user_input)

        outcome = process_voice_transcription(
            user_input,
            "agent.py voice loop"
        )

        command = str(outcome.get("command", "") or "").strip()

        if command:
            print("\nCommande Nova >")
            print(command)

        display_reply = str(outcome.get("display_reply", "") or "").strip()
        spoken_reply = str(outcome.get("spoken_reply", "") or "").strip()

        if outcome.get("status") == "exit_requested":
            print_agent(display_reply or "Arrêt du mode vocal.")
            if spoken_reply:
                speak(spoken_reply)
            break

        print_agent(display_reply or spoken_reply or "Commande vocale traitée.")

        if spoken_reply:
            try:
                speak(spoken_reply)
            except KeyboardInterrupt:
                print_agent("Arrêt vocal demandé.")
                break
            except Exception as e:
                print_agent(f"Erreur synthèse vocale : {e}")



def _nova_try_json_loads(value):
    import json

    if isinstance(value, dict):
        return value

    if not isinstance(value, str):
        return None

    stripped = value.strip()

    if not stripped.startswith("{") and not stripped.startswith("["):
        return None

    try:
        return json.loads(stripped)
    except Exception:
        return None


def _nova_format_choices_fallback(choices, limit=80):
    lines = []

    for item in choices[:int(limit or 80)]:
        if not isinstance(item, dict):
            continue

        index = item.get("index", "")
        label = (
            item.get("display_label")
            or item.get("label")
            or item.get("raw_label")
            or "Choix"
        )
        category = item.get("category", "Actions")
        choice_type = item.get("type", "")

        lines.append(
            str(index)
            + ". "
            + str(label)
            + (" — " + str(choice_type) if choice_type else "")
            + (" [" + str(category) + "]" if category else "")
        )

    return "\n".join(lines)


def format_agent_result_for_terminal(result):
    """Transforme les résultats structurés NOVA en sortie lisible.

    Objectif :
    - éviter l'affichage brut de gros JSON ;
    - afficher les propositions de navigation/listes UI ;
    - signaler clairement les actions planifiées mais non exécutables.
    """
    try:
        if not isinstance(result, dict):
            return result

        payload = result.get("result")

        if not isinstance(payload, dict):
            return str(result)

        results = payload.get("results", [])

        if not isinstance(results, list):
            return str(result)

        for item in results:
            if not isinstance(item, dict):
                continue

            if item.get("status") == "ignored_non_executable_step":
                step = item.get("step", {})
                action = ""

                if isinstance(step, dict):
                    action = str(step.get("action", "") or "")

                return (
                    "Action planifiée mais non exécutable par le moteur : "
                    + action
                    + "\nIl faut l'ajouter dans execute_structured_plan avant safe_execute."
                )

        # Formatage court des actions simples qui ne retournent pas de liste UI.
        if len(results) == 1 and isinstance(results[0], dict):
            first = results[0]
            step = first.get("step", {})
            raw_result = first.get("result", "")

            if isinstance(step, dict):
                action = str(step.get("action", "") or "")
                target = str(
                    step.get("url")
                    or step.get("app_name")
                    or step.get("path")
                    or step.get("text")
                    or step.get("command")
                    or ""
                ).strip()

                if action in ("open_url", "chrome_open_url"):
                    if target:
                        return "J'ai ouvert la page : " + target
                    return "J'ai ouvert la page demandée."

                if action == "open_app":
                    if target:
                        return "J'ai ouvert l'application : " + target
                    return "J'ai ouvert l'application demandée."

                if action == "chrome_get_active_title":
                    return "Titre de la page active : " + str(raw_result)

        # Formatage court des plans simples multi-étapes.
        # Exemple : open_app + chrome_open_url pour une recherche ou ouverture de page.
        if results:
            simple_actions = []
            last_url = ""
            last_text = ""

            for entry in results:
                if not isinstance(entry, dict):
                    continue

                step = entry.get("step", {})
                if not isinstance(step, dict):
                    continue

                action_name = str(step.get("action", "") or "")
                simple_actions.append(action_name)

                if step.get("url"):
                    last_url = str(step.get("url") or "")

                if step.get("text"):
                    last_text = str(step.get("text") or "")

            allowed_simple_actions = {
                "open_app",
                "open_url",
                "chrome_open_url",
            }

            # Ne pas court-circuiter les plans qui contiennent une observation.
            # Exemple : recherche YouTube explicite = ouverture YouTube + observation des choix.
            if "chrome_list_visible_ui_choices" not in simple_actions and simple_actions and all(action in allowed_simple_actions for action in simple_actions):
                if "google.com/search" in last_url and last_text:
                    return "J'ai lancé la recherche : " + last_text

                if "youtube.com/results" in last_url and last_text:
                    return "J'ai lancé la recherche YouTube : " + last_text

                if last_url:
                    return "J'ai ouvert la page : " + last_url

                return "J'ai exécuté la demande."

        for item in results:
            if not isinstance(item, dict):
                continue

            step = item.get("step", {})
            action = ""

            if isinstance(step, dict):
                action = str(step.get("action", "") or "")

            raw = item.get("result")
            data = _nova_try_json_loads(raw)

            if not isinstance(data, dict):
                continue

            if data.get("status") == "ACTIVE_CONTEXT_OBSERVED":
                display_text = str(data.get("display_text", "") or "").strip()
                if display_text:
                    return nova_append_observation_loop_prompt(display_text)
                return str(data)

            list_data = data.get("list_data")

            if not isinstance(list_data, dict):
                if data.get("status") == "UI_CHOICES_READY":
                    list_data = data

            if not isinstance(list_data, dict):
                continue

            choices = list_data.get("choices", [])

            if not isinstance(choices, list) or not choices:
                continue

            if action == "chrome_focus_or_open_target_and_observe":
                header = "J'ai observé l'onglet demandé.\nVoici ce que je vois maintenant."
            elif action == "chrome_scroll_and_observe":
                header = "J'ai fait défiler la page.\nVoici ce que je vois maintenant."
            elif action == "chrome_navigation_back":
                header = "Je suis revenu en arrière.\nVoici ce que je vois maintenant."
            elif action == "chrome_navigation_home":
                header = "Je suis revenu à l'accueil.\nVoici ce que je vois maintenant."
            elif action == "chrome_open_ui_choice_and_observe":
                open_result = str(data.get("open_result", "") or data.get("status", "") or "")

                if "NOT_CONFIRMED" in open_result or "CLICK_NOT_CONFIRMED" in open_result:
                    header = "J'ai tenté d'ouvrir le choix, mais le changement n'est pas confirmé.\nVoici ce que je vois maintenant."
                else:
                    header = "J'ai ouvert le choix sélectionné.\nVoici ce que je vois maintenant."
            elif action == "chrome_list_visible_ui_choices" and "youtube_search:" in str(step.get("context", "")):
                header = "J'ai lancé la recherche YouTube.\nVoici les choix visibles."
            else:
                header = "Voici ce que je vois maintenant."

            if "format_ui_choices_grouped" in globals():
                formatted = format_ui_choices_grouped(choices, limit=80)
            else:
                formatted = _nova_format_choices_fallback(choices, limit=80)

            return (
                header
                + "\n"
                + formatted
                + "\nTu peux dire : choix 1, retour, accueil, observe, descends."
            )

        return str(result)

    except Exception as e:
        return str(result) + "\nErreur formatage résultat NOVA : " + str(e)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--voice", action="store_true")
    args = parser.parse_args()

    if args.voice:
        voice_loop()
        return

    print_agent("Nova prête. Tape une commande ou quit pour sortir.")

    while True:
        try:
            user_input = input("\nToi > ").strip()
        except KeyboardInterrupt:
            print_agent("Arrêt demandé.")
            break

        if not user_input:
            continue

        if user_input.lower() in ("quit", "exit", "q"):
            print_agent("Arrêt.")
            break

        if user_input.lower() in ("step", "run", "execute"):
            from engine.nova_engine import run_engine_step
            result = run_engine_step()
            print_agent(format_agent_result_for_terminal(result))
            continue

        result = execute_user_command(user_input, "agent.py interactive loop")

        print_agent(format_agent_result_for_terminal(result))


if __name__ == "__main__":
    main()
