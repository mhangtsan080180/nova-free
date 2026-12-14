from tools.mac_actions import open_terminal
from tools.shell_tools import run_shell
from tools.file_tools import write_file, read_file, list_workspace
from tools.vscode_tools import open_vscode, open_file_in_vscode, save_current_file_in_vscode
from tools.project_tools import create_python_project, create_react_project, create_project_folder
from tools.mac_control_tools import open_app, open_url, run_applescript, type_text, press_key, screenshot
from tools.browser_tools import (
    chrome_open_url,
    chrome_get_active_url,
    chrome_get_active_title,
    chrome_list_tabs,
    focus_chrome_tab_containing,
    chrome_execute_js,
    chrome_get_page_text,
    chrome_click_selector,
    chrome_fill_selector
)

from tools.mouse_tools import (
    get_mouse_position,
    move_mouse,
    left_click,
    double_click,
    drag_mouse
)

from tools.vision_tools import (
    take_desktop_screenshot,
    ocr_image,
    screenshot_and_ocr,
    open_image
)

from tools.vision_action_planner import (
    find_text_on_screen,
    click_text_on_screen
)

from tools.app_discovery_tools import (
    list_installed_apps,
    open_installed_app
)

from tools.chrome_dom_tools import (
    chrome_get_dom_summary,
    chrome_click_text,
    chrome_fill_active_or_first_input,
    chrome_search_google,
    chrome_google_search_and_click,
    chrome_wait_for_url_contains,
    chrome_wait_for_dom_ready,
    chrome_chatgpt_status,
    # NOVA_LEGACY_AGENT_IMPORTS_RECONNECT_V1
    chrome_open_youtube_best_watch_url,
    chrome_click_youtube_best_result,
    chrome_list_youtube_watch_candidates,
    chrome_open_youtube_choice,
    chrome_verify_youtube_video_started,
    chrome_pause_media,
    chrome_resume_media,
    chrome_resume_media_and_observe,
    chrome_pause_youtube_video,
    chrome_list_ui_choices,
    chrome_open_ui_choice,
    chrome_open_ui_choice_and_observe,
    chrome_focus_or_open_target_and_observe,
    chrome_list_visible_ui_choices,
    chrome_scroll_and_observe,
    chrome_navigation_back,
    chrome_navigation_home,
    observe_chrome
)

TOOLS = [
    {
        "type": "function",
        "name": "open_terminal",
        "description": "Ouvre une nouvelle fenêtre Terminal sur macOS.",
        "parameters": {"type": "object", "properties": {}, "required": []}
    },
    {
        "type": "function",
        "name": "run_shell",
        "description": "Exécute une commande shell dans le dossier workspace.",
        "parameters": {
            "type": "object",
            "properties": {"command": {"type": "string"}},
            "required": ["command"]
        }
    },
    {
        "type": "function",
        "name": "write_file",
        "description": "Écrit un fichier dans workspace.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "content": {"type": "string"}
            },
            "required": ["path", "content"]
        }
    },
    {
        "type": "function",
        "name": "read_file",
        "description": "Lit un fichier dans workspace.",
        "parameters": {
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": ["path"]
        }
    },
    {
        "type": "function",
        "name": "list_workspace",
        "description": "Liste tous les fichiers du workspace.",
        "parameters": {"type": "object", "properties": {}, "required": []}
    },
    {
        "type": "function",
        "name": "open_vscode",
        "description": "Ouvre VS Code sur un dossier du workspace.",
        "parameters": {
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": []
        }
    },
    {
        "type": "function",
        "name": "open_file_in_vscode",
        "description": "Ouvre un fichier précis dans VS Code via Quick Open.",
        "parameters": {
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": ["path"]
        }
    },
    {
        "type": "function",
        "name": "save_current_file_in_vscode",
        "description": "Sauvegarde le fichier courant dans VS Code.",
        "parameters": {"type": "object", "properties": {}, "required": []}
    },
    {
        "type": "function",
        "name": "create_python_project",
        "description": "Crée un projet Python simple dans workspace.",
        "parameters": {
            "type": "object",
            "properties": {"name": {"type": "string"}},
            "required": ["name"]
        }
    },
    {
        "type": "function",
        "name": "create_react_project",
        "description": "Crée un projet React/Vite dans workspace.",
        "parameters": {
            "type": "object",
            "properties": {"name": {"type": "string"}},
            "required": ["name"]
        }
    }
,
    {
        "type": "function",
        "name": "open_app",
        "description": "Ouvre une application macOS par son nom.",
        "parameters": {
            "type": "object",
            "properties": {"app_name": {"type": "string"}},
            "required": ["app_name"]
        }
    },
    {
        "type": "function",
        "name": "open_url",
        "description": "Ouvre une URL http/https dans le navigateur par défaut du Mac.",
        "parameters": {
            "type": "object",
            "properties": {"url": {"type": "string"}},
            "required": ["url"]
        }
    },
    {
        "type": "function",
        "name": "run_applescript",
        "description": "Exécute un AppleScript macOS contrôlé.",
        "parameters": {
            "type": "object",
            "properties": {"script": {"type": "string"}},
            "required": ["script"]
        }
    },
    {
        "type": "function",
        "name": "type_text",
        "description": "Tape du texte dans l'application macOS active.",
        "parameters": {
            "type": "object",
            "properties": {"text": {"type": "string"}},
            "required": ["text"]
        }
    },
    {
        "type": "function",
        "name": "press_key",
        "description": "Appuie sur une touche autorisée du clavier.",
        "parameters": {
            "type": "object",
            "properties": {"key": {"type": "string"}},
            "required": ["key"]
        }
    },
    {
        "type": "function",
        "name": "screenshot",
        "description": "Prend une capture écran du Mac dans workspace/screenshots.",
        "parameters": {
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": []
        }
    }
,
    {
        "type": "function",
        "name": "chrome_open_url",
        "description": "Ouvre une URL dans Google Chrome.",
        "parameters": {
            "type": "object",
            "properties": {"url": {"type": "string"}},
            "required": ["url"]
        }
    },
    {
        "type": "function",
        "name": "chrome_get_active_url",
        "description": "Retourne l'URL active de Chrome.",
        "parameters": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    {
        "type": "function",
        "name": "chrome_get_active_title",
        "description": "Retourne le titre actif de Chrome.",
        "parameters": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    {
        "type": "function",
        "name": "chrome_list_tabs",
        "description": "Liste les fenêtres et onglets Chrome avec index, titre et URL.",
        "parameters": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    {
        "type": "function",
        "name": "focus_chrome_tab_containing",
        "description": "Active l'onglet Chrome dont le titre ou l'URL contient le texte donné.",
        "parameters": {
            "type": "object",
            "properties": {
                "text": {"type": "string"}
            },
            "required": ["text"]
        }
    },
    {
        "type": "function",
        "name": "observe_chrome",
        "description": "Observe et résume l'état actuel de Chrome avec DOM réel.",
        "parameters": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },

    {
        "type": "function",
        "name": "chrome_get_dom_summary",
        "description": "Retourne un résumé DOM interactif de la page Chrome active.",
        "parameters": {"type": "object", "properties": {}, "required": []}
    },
    {
        "type": "function",
        "name": "chrome_click_text",
        "description": "Clique dans Chrome sur un lien ou bouton dont le texte contient la valeur donnée.",
        "parameters": {
            "type": "object",
            "properties": {"text": {"type": "string"}},
            "required": ["text"]
        }
    },
    {
        "type": "function",
        "name": "chrome_fill_active_or_first_input",
        "description": "Remplit le champ actif ou le premier champ texte disponible dans Chrome.",
        "parameters": {
            "type": "object",
            "properties": {"text": {"type": "string"}},
            "required": ["text"]
        }
    },
    {
        "type": "function",
        "name": "chrome_search_google",
        "description": "Lance une recherche Google dans Chrome via DOM JavaScript.",
        "parameters": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"]
        }
    },
    {
        "type": "function",
        "name": "chrome_wait_for_url_contains",
        "description": "Attend que l'URL Chrome contienne un fragment donné.",
        "parameters": {
            "type": "object",
            "properties": {
                "fragment": {"type": "string"},
                "timeout": {"type": "number"}
            },
            "required": ["fragment"]
        }
    },
    {
        "type": "function",
        "name": "chrome_wait_for_dom_ready",
        "description": "Attend que le DOM de l'onglet Chrome actif soit prêt.",
        "parameters": {
            "type": "object",
            "properties": {
                "timeout": {"type": "number"}
            },
            "required": []
        }
    },
    {
        "type": "function",
        "name": "chrome_google_search_and_click",
        "description": "Recherche Google puis clique sur un résultat contenant le texte demandé.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "text": {"type": "string"}
            },
            "required": ["query", "text"]
        }
    },
    {
        "type": "function",
        "name": "chrome_get_page_text",
        "description": "Lit le texte visible de la page active.",
        "parameters": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    {
        "type": "function",
        "name": "chrome_click_selector",
        "description": "Clique un élément CSS dans Chrome.",
        "parameters": {
            "type": "object",
            "properties": {"selector": {"type": "string"}},
            "required": ["selector"]
        }
    },
    {
        "type": "function",
        "name": "chrome_fill_selector",
        "description": "Remplit un champ CSS dans Chrome.",
        "parameters": {
            "type": "object",
            "properties": {
                "selector": {"type": "string"},
                "value": {"type": "string"}
            },
            "required": ["selector", "value"]
        }
    },
    {
        "type": "function",
        "name": "get_mouse_position",
        "description": "Retourne la position actuelle de la souris.",
        "parameters": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    {
        "type": "function",
        "name": "move_mouse",
        "description": "Déplace la souris vers des coordonnées x,y.",
        "parameters": {
            "type": "object",
            "properties": {
                "x": {"type": "integer"},
                "y": {"type": "integer"}
            },
            "required": ["x", "y"]
        }
    },
    {
        "type": "function",
        "name": "left_click",
        "description": "Effectue un clic gauche.",
        "parameters": {
            "type": "object",
            "properties": {
                "x": {"type": "integer"},
                "y": {"type": "integer"}
            },
            "required": []
        }
    },
    {
        "type": "function",
        "name": "double_click",
        "description": "Effectue un double clic.",
        "parameters": {
            "type": "object",
            "properties": {
                "x": {"type": "integer"},
                "y": {"type": "integer"}
            },
            "required": []
        }
    },
    {
        "type": "function",
        "name": "drag_mouse",
        "description": "Glisse la souris entre deux positions.",
        "parameters": {
            "type": "object",
            "properties": {
                "x1": {"type": "integer"},
                "y1": {"type": "integer"},
                "x2": {"type": "integer"},
                "y2": {"type": "integer"}
            },
            "required": ["x1", "y1", "x2", "y2"]
        }
    },
    {
        "type": "function",
        "name": "take_desktop_screenshot",
        "description": "Capture l'écran complet du Mac.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string"}
            },
            "required": []
        }
    },
    {
        "type": "function",
        "name": "ocr_image",
        "description": "Extrait le texte OCR d'une image.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string"}
            },
            "required": ["path"]
        }
    },
    {
        "type": "function",
        "name": "screenshot_and_ocr",
        "description": "Capture l'écran puis extrait le texte OCR.",
        "parameters": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    {
        "type": "function",
        "name": "open_image",
        "description": "Ouvre une image sur macOS.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string"}
            },
            "required": ["path"]
        }
    },
    {
        "type": "function",
        "name": "find_text_on_screen",
        "description": "Recherche un texte visible à l'écran et retourne ses coordonnées.",
        "parameters": {
            "type": "object",
            "properties": {
                "target_text": {"type": "string"}
            },
            "required": ["target_text"]
        }
    },
    {
        "type": "function",
        "name": "click_text_on_screen",
        "description": "Recherche un texte visible puis clique dessus.",
        "parameters": {
            "type": "object",
            "properties": {
                "target_text": {"type": "string"}
            },
            "required": ["target_text"]
        }
    },
    {
        "type": "function",
        "name": "list_installed_apps",
        "description": "Liste les applications macOS installées dans /Applications.",
        "parameters": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    {
        "type": "function",
        "name": "open_installed_app",
        "description": "Ouvre une application installée avec correspondance approximative.",
        "parameters": {
            "type": "object",
            "properties": {
                "app_name": {"type": "string"}
            },
            "required": ["app_name"]
        }
    }
]

# NOVA_TOOLS_PACKAGE_MANIFEST_V1_9_1
# Tools déclarés dans le registry V1.9.1 mais exposés aussi à l'ancien
# système TOOLS pour conserver la compatibilité agent / voix / function calls.
TOOLS.extend([
    {
        "type": "function",
        "name": "get_weather_forecast",
        "description": "Retourne une météo structurée pour une ville ou zone donnée.",
        "parameters": {
            "type": "object",
            "properties": {
                "location": {"type": "string"},
                "date_label": {"type": "string"}
            },
            "required": ["location"]
        }
    },
    {
        "type": "function",
        "name": "chrome_open_youtube_best_watch_url",
        "description": "Ouvre le meilleur vrai résultat vidéo YouTube /watch correspondant au texte donné.",
        "parameters": {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "allow_shorts": {"type": "boolean"},
                "prefer_long": {"type": "boolean"},
                "exclude_previous": {"type": "boolean"}
            },
            "required": ["text"]
        }
    },
    {
        "type": "function",
        "name": "chrome_click_youtube_best_result",
        "description": "Sélectionne le meilleur résultat YouTube correspondant au texte donné.",
        "parameters": {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "allow_shorts": {"type": "boolean"},
                "prefer_long": {"type": "boolean"},
                "exclude_previous": {"type": "boolean"}
            },
            "required": ["text"]
        }
    },
    {
        "type": "function",
        "name": "chrome_list_youtube_watch_candidates",
        "description": "Liste les meilleurs candidats vidéo YouTube et les mémorise comme choix.",
        "parameters": {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "allow_shorts": {"type": "boolean"},
                "prefer_long": {"type": "boolean"},
                "limit": {"type": "integer"}
            },
            "required": []
        }
    },
    {
        "type": "function",
        "name": "chrome_open_youtube_choice",
        "description": "Ouvre un choix YouTube mémorisé par numéro.",
        "parameters": {
            "type": "object",
            "properties": {
                "index": {"type": "integer"}
            },
            "required": ["index"]
        }
    },
    {
        "type": "function",
        "name": "chrome_verify_youtube_video_started",
        "description": "Vérifie qu'une vraie vidéo YouTube est lancée.",
        "parameters": {"type": "object", "properties": {}, "required": []}
    },
    {
        "type": "function",
        "name": "chrome_pause_media",
        "description": "Met en pause le média actif.",
        "parameters": {"type": "object", "properties": {}, "required": []}
    },
    {
        "type": "function",
        "name": "chrome_resume_media",
        "description": "Relance le média actif.",
        "parameters": {"type": "object", "properties": {}, "required": []}
    },
    {
        "type": "function",
        "name": "chrome_resume_media_and_observe",
        "description": "Relance le média actif puis observe le contexte.",
        "parameters": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer"}
            },
            "required": []
        }
    },
    {
        "type": "function",
        "name": "chrome_click_first_youtube_video",
        "description": "Clique le premier vrai résultat vidéo YouTube visible.",
        "parameters": {"type": "object", "properties": {}, "required": []}
    }
])


# NOVA_PACKAGE_INVENTORY_TOOLS_EXPOSURE_V1_9_5
TOOLS.extend([
    {
        "name": "list_nova_packages",
        "description": "Liste les packages NOVA internes et locaux connus.",
        "parameters": {
            "type": "object",
            "properties": {
                "include_errors": {
                    "type": "boolean",
                    "description": "Inclure les packages invalides ou cassés.",
                    "default": True
                },
                "source": {
                    "type": "string",
                    "description": "Filtre optionnel : core_registry ou local_package."
                },
                "status": {
                    "type": "string",
                    "description": "Filtre optionnel : free ou pro."
                }
            },
            "required": []
        }
    },
    {
        "name": "get_nova_package",
        "description": "Affiche le détail d'un package NOVA.",
        "parameters": {
            "type": "object",
            "properties": {
                "package": {
                    "type": "string",
                    "description": "Nom du package NOVA, par exemple nova_youtube_basic."
                }
            },
            "required": ["package"]
        }
    },
    {
        "name": "list_nova_package_tools",
        "description": "Liste les tools déclarés dans un package NOVA.",
        "parameters": {
            "type": "object",
            "properties": {
                "package": {
                    "type": "string",
                    "description": "Nom du package NOVA, par exemple nova_youtube_basic."
                }
            },
            "required": ["package"]
        }
    }
])


# NOVA_LEGACY_AGENT_TOOLS_RECONNECT_V1
_nova_existing_tool_names = {
    item.get("name")
    for item in TOOLS
    if isinstance(item, dict)
}

for _nova_legacy_tool in [
    {
        "type": "function",
        "name": "chrome_focus_or_open_target_and_observe",
        "description": "Focalise ou ouvre un onglet cible Chrome puis observe ses choix visibles.",
        "parameters": {
            "type": "object",
            "properties": {
                "target": {"type": "string"},
                "text": {"type": "string"},
                "limit": {"type": "integer"}
            },
            "required": []
        }
    },
    {
        "type": "function",
        "name": "chrome_list_ui_choices",
        "description": "Liste des choix UI visibles correspondant à une cible dans Chrome.",
        "parameters": {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "context": {"type": "string"},
                "timeout": {"type": "number"},
                "limit": {"type": "integer"}
            },
            "required": []
        }
    },
    {
        "type": "function",
        "name": "chrome_list_visible_ui_choices",
        "description": "Liste tous les éléments visibles utiles de la page Chrome active.",
        "parameters": {
            "type": "object",
            "properties": {
                "context": {"type": "string"},
                "timeout": {"type": "number"},
                "limit": {"type": "integer"},
                "session_guard": {"type": "boolean"}
            },
            "required": []
        }
    },
    {
        "type": "function",
        "name": "chrome_open_ui_choice",
        "description": "Ouvre un choix UI Chrome mémorisé par numéro.",
        "parameters": {
            "type": "object",
            "properties": {
                "index": {"type": "integer"}
            },
            "required": ["index"]
        }
    },
    {
        "type": "function",
        "name": "chrome_open_ui_choice_and_observe",
        "description": "Ouvre un choix UI Chrome mémorisé puis observe la page.",
        "parameters": {
            "type": "object",
            "properties": {
                "index": {"type": "integer"},
                "limit": {"type": "integer"}
            },
            "required": ["index"]
        }
    },
    {
        "type": "function",
        "name": "chrome_scroll_and_observe",
        "description": "Défile dans la page Chrome puis observe les éléments visibles.",
        "parameters": {
            "type": "object",
            "properties": {
                "direction": {"type": "string"},
                "amount": {"type": "integer"},
                "limit": {"type": "integer"}
            },
            "required": []
        }
    },
    {
        "type": "function",
        "name": "chrome_navigation_back",
        "description": "Revient en arrière dans Chrome puis observe.",
        "parameters": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer"}
            },
            "required": []
        }
    },
    {
        "type": "function",
        "name": "chrome_navigation_home",
        "description": "Retourne à l'accueil ou à la page cible dans Chrome puis observe.",
        "parameters": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer"}
            },
            "required": []
        }
    },
    {
        "type": "function",
        "name": "chrome_pause_youtube_video",
        "description": "Met en pause la vidéo YouTube active.",
        "parameters": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    {
        "type": "function",
        "name": "create_project",
        "description": "Alias legacy : crée un projet Python simple dans workspace.",
        "parameters": {
            "type": "object",
            "properties": {
                "name": {"type": "string"}
            },
            "required": ["name"]
        }
    },
    {
        "type": "function",
        "name": "create_project_folder",
        "description": "Alias legacy : crée un dossier projet neutre dans workspace.",
        "parameters": {
            "type": "object",
            "properties": {
                "name": {"type": "string"}
            },
            "required": ["name"]
        }
    }
]:
    if _nova_legacy_tool["name"] not in _nova_existing_tool_names:
        TOOLS.append(_nova_legacy_tool)
        _nova_existing_tool_names.add(_nova_legacy_tool["name"])


def execute_tool(name, arguments):
    arguments = arguments or {}

    # NOVA_TOOLS_PACKAGE_REGISTRY_BRIDGE_V1_9_1
    # Essaie d'abord le registry tools-package.
    # Si le tool n'est pas migré ou si un tool legacy échoue côté registry,
    # l'ancien dispatcher ci-dessous reste le fallback.
    try:
        from nova_core.tool_registry import try_execute_registered_tool

        registry_result = try_execute_registered_tool(name, arguments)

        if isinstance(registry_result, dict) and registry_result.get("handled"):
            return registry_result.get("result")
    except Exception:
        pass

    if name == "open_terminal":
        return open_terminal()

    if name == "run_shell":
        return run_shell(arguments["command"])

    if name == "write_file":
        return write_file(arguments["path"], arguments["content"])

    if name == "read_file":
        return read_file(arguments["path"])

    if name == "list_workspace":
        return list_workspace()

    if name == "open_vscode":
        return open_vscode(arguments.get("path", "."))

    if name == "open_file_in_vscode":
        return open_file_in_vscode(arguments["path"])

    if name == "save_current_file_in_vscode":
        return save_current_file_in_vscode()

    if name == "create_python_project":
        return create_python_project(arguments["name"])

    if name == "create_react_project":
        return create_react_project(arguments["name"])

    # NOVA_LEGACY_AGENT_EXECUTE_TOOL_RECONNECT_V1
    if name == "create_project":
        return create_python_project(arguments["name"])

    if name == "create_project_folder":
        return create_project_folder(arguments["name"])

    if name == "open_app":
        return open_app(arguments["app_name"])

    if name == "open_url":
        return open_url(arguments["url"])

    if name == "run_applescript":
        return run_applescript(arguments["script"])

    if name == "type_text":
        return type_text(arguments["text"])

    if name == "press_key":
        return press_key(arguments["key"])

    if name == "screenshot":
        return screenshot(arguments.get("path", "screenshot.png"))

    if name == "chrome_open_url":
        return chrome_open_url(arguments["url"])

    if name == "chrome_get_active_url":
        return chrome_get_active_url()

    if name == "chrome_get_active_title":
        return chrome_get_active_title()

    if name == "chrome_list_tabs":
        return chrome_list_tabs()

    if name == "focus_chrome_tab_containing":
        return focus_chrome_tab_containing(arguments["text"])

    if name == "chrome_get_page_text":
        return chrome_get_page_text()


    if name == "chrome_chatgpt_status":
        return chrome_chatgpt_status()

    if name == "observe_chrome":
        return observe_chrome()

    if name == "chrome_get_dom_summary":
        return chrome_get_dom_summary()

    if name == "chrome_click_text":
        return chrome_click_text(arguments["text"])

    if name == "chrome_fill_active_or_first_input":
        return chrome_fill_active_or_first_input(arguments["text"])

    if name == "chrome_search_google":
        return chrome_search_google(arguments["query"])


    if name == "chrome_wait_for_url_contains":
        return chrome_wait_for_url_contains(
            arguments["fragment"],
            arguments.get("timeout", 10)
        )

    if name == "chrome_wait_for_dom_ready":
        return chrome_wait_for_dom_ready(
            arguments.get("timeout", 10)
        )


    if name == "chrome_google_search_and_click":
        return chrome_google_search_and_click(
            arguments["query"],
            arguments["text"]
        )


    if name == "chrome_click_selector":
        return chrome_click_selector(arguments["selector"])

    if name == "chrome_fill_selector":
        return chrome_fill_selector(
            arguments["selector"],
            arguments["value"]
        )

    if name == "chrome_open_youtube_best_watch_url":
        return chrome_open_youtube_best_watch_url(
            text=arguments.get("text", ""),
            allow_shorts=arguments.get("allow_shorts", False),
            prefer_long=arguments.get("prefer_long", True),
            timeout=arguments.get("timeout", 10),
            exclude_previous=arguments.get("exclude_previous", False)
        )

    if name == "chrome_click_youtube_best_result":
        return chrome_click_youtube_best_result(
            text=arguments.get("text", ""),
            allow_shorts=arguments.get("allow_shorts", False),
            prefer_long=arguments.get("prefer_long", True),
            timeout=arguments.get("timeout", 10),
            exclude_previous=arguments.get("exclude_previous", False)
        )

    if name == "chrome_list_youtube_watch_candidates":
        return chrome_list_youtube_watch_candidates(
            text=arguments.get("text", ""),
            allow_shorts=arguments.get("allow_shorts", False),
            prefer_long=arguments.get("prefer_long", True),
            timeout=arguments.get("timeout", 10),
            limit=arguments.get("limit", 6)
        )

    if name == "chrome_open_youtube_choice":
        return chrome_open_youtube_choice(arguments.get("index", arguments.get("text", 1)))

    if name == "chrome_verify_youtube_video_started":
        return chrome_verify_youtube_video_started()

    if name == "chrome_pause_media":
        return chrome_pause_media()

    if name == "chrome_resume_media":
        return chrome_resume_media()

    if name == "chrome_resume_media_and_observe":
        return chrome_resume_media_and_observe(limit=arguments.get("limit", 40))

    if name == "chrome_pause_youtube_video":
        return chrome_pause_youtube_video()

    if name == "chrome_list_ui_choices":
        return chrome_list_ui_choices(
            text=arguments.get("text", ""),
            context=arguments.get("context", ""),
            timeout=arguments.get("timeout", 8),
            limit=arguments.get("limit", 8)
        )

    if name == "chrome_open_ui_choice":
        return chrome_open_ui_choice(arguments.get("index", arguments.get("text", 1)))

    if name == "chrome_open_ui_choice_and_observe":
        return chrome_open_ui_choice_and_observe(
            index=arguments.get("index", arguments.get("text", 1)),
            limit=arguments.get("limit", 24)
        )

    if name == "chrome_focus_or_open_target_and_observe":
        return chrome_focus_or_open_target_and_observe(
            target=arguments.get("target", arguments.get("text", "")),
            limit=arguments.get("limit", 80)
        )

    if name == "chrome_list_visible_ui_choices":
        return chrome_list_visible_ui_choices(
            context=arguments.get("context", arguments.get("text", "")),
            timeout=arguments.get("timeout", 8),
            limit=arguments.get("limit", 24),
            session_guard=arguments.get("session_guard", False)
        )

    if name == "chrome_scroll_and_observe":
        return chrome_scroll_and_observe(
            direction=arguments.get("direction", "down"),
            amount=arguments.get("amount", 1),
            limit=arguments.get("limit", 24)
        )

    if name == "chrome_navigation_back":
        return chrome_navigation_back(limit=arguments.get("limit", 24))

    if name == "chrome_navigation_home":
        return chrome_navigation_home(limit=arguments.get("limit", 24))

    if name == "get_mouse_position":
        return get_mouse_position()

    if name == "move_mouse":
        return move_mouse(arguments["x"], arguments["y"])

    if name == "left_click":
        return left_click(arguments.get("x"), arguments.get("y"))

    if name == "double_click":
        return double_click(arguments.get("x"), arguments.get("y"))

    if name == "drag_mouse":
        return drag_mouse(
            arguments["x1"],
            arguments["y1"],
            arguments["x2"],
            arguments["y2"]
        )

    if name == "find_text_on_screen":
        return find_text_on_screen(arguments["target_text"])

    if name == "click_text_on_screen":
        return click_text_on_screen(arguments["target_text"])

    if name == "take_desktop_screenshot":
        return take_desktop_screenshot(arguments.get("path"))

    if name == "ocr_image":
        return ocr_image(arguments["path"])

    if name == "screenshot_and_ocr":
        return screenshot_and_ocr()

    if name == "open_image":
        return open_image(arguments["path"])

    if name == "find_text_on_screen":
        return find_text_on_screen(arguments["target_text"])

    if name == "click_text_on_screen":
        return click_text_on_screen(arguments["target_text"])

    if name == "list_installed_apps":
        return list_installed_apps()

    if name == "open_installed_app":
        return open_installed_app(arguments["app_name"])

    return f"Outil inconnu : {name}"
