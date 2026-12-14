from pathlib import Path
try:
    from playwright.sync_api import sync_playwright
except ModuleNotFoundError:
    sync_playwright = None

ROOT = Path(__file__).resolve().parents[1]
PROFILE_DIR = ROOT / "browser_profile" / "chatgpt"
PROJECT_NAME = "Création d'un agent mac avec une clef openAI"

def open_chatgpt_project():
    if sync_playwright is None:
        return "Playwright absent : installe-le avec python3 -m pip install playwright && python3 -m playwright install chromium"

    PROFILE_DIR.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR),
            headless=False,
            viewport={"width": 1440, "height": 1000}
        )

        page = browser.pages[0] if browser.pages else browser.new_page()
        page.goto("https://chatgpt.com/", wait_until="domcontentloaded")
        page.wait_for_timeout(3000)

        print(
            "ChatGPT ouvert. "
            "Connecte-toi si demandé, puis vérifie que le projet "
            f"'{PROJECT_NAME}' est visible."
        )

        input("Appuie sur Entrée ici quand tu as terminé la connexion... ")

        browser.close()

        return "Session ChatGPT conservée dans le profil persistant."