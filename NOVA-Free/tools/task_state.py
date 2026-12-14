from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
MEMORY_DIR = ROOT / "memory"
BROWSER_CONTEXT_FILE = MEMORY_DIR / "browser_context.json"


LAST_CHROME_STATE = {
    "url": "",
    "title": "",
    "elements": []
}


def update_last_chrome_state(data):
    global LAST_CHROME_STATE

    if not isinstance(data, dict):
        return LAST_CHROME_STATE

    LAST_CHROME_STATE = {
        "url": data.get("url", ""),
        "title": data.get("title", ""),
        "elements": data.get("elements", [])
    }

    return LAST_CHROME_STATE


def get_last_chrome_state():
    return LAST_CHROME_STATE

LAST_BROWSER_CONTEXT = {
    "url": "",
    "title": "",
    "domain": "",
    "page_type": ""
}


def update_browser_context(data):
    from urllib.parse import urlparse

    global LAST_BROWSER_CONTEXT

    if not isinstance(data, dict):
        return LAST_BROWSER_CONTEXT

    url = str(data.get("url", "") or "")
    title = str(data.get("title", "") or "")

    domain = ""
    page_type = ""

    try:
        domain = urlparse(url).netloc.replace("www.", "")
    except Exception:
        domain = ""

    lower_url = url.lower()

    if "google.com/search" in lower_url:
        page_type = "google_search"
    elif "chatgpt.com" in lower_url:
        page_type = "chatgpt"
    elif "youtube.com" in lower_url or "youtu.be" in lower_url:
        page_type = "youtube"
    elif "github.com" in lower_url:
        page_type = "github"
    elif "platform.openai.com" in lower_url or "openai.com" in lower_url:
        page_type = "openai"
    elif "runpod.io" in lower_url:
        page_type = "runpod"
    elif "et_fb=1" in lower_url or "et_pb" in lower_url or "divi" in lower_url:
        page_type = "divi"
    elif "wp-admin" in lower_url or "wordpress" in lower_url:
        page_type = "wordpress"
    elif "ovh" in lower_url:
        page_type = "ovh"
    elif "hostinger" in lower_url:
        page_type = "hostinger"
    elif domain:
        page_type = domain

    LAST_BROWSER_CONTEXT = {
        "url": url,
        "title": title,
        "domain": domain,
        "page_type": page_type
    }

    MEMORY_DIR.mkdir(parents=True, exist_ok=True)
    BROWSER_CONTEXT_FILE.write_text(
        json.dumps(LAST_BROWSER_CONTEXT, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    return LAST_BROWSER_CONTEXT


def get_browser_context():
    global LAST_BROWSER_CONTEXT

    if BROWSER_CONTEXT_FILE.exists():
        try:
            data = json.loads(BROWSER_CONTEXT_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                LAST_BROWSER_CONTEXT = {
                    "url": data.get("url", ""),
                    "title": data.get("title", ""),
                    "domain": data.get("domain", ""),
                    "page_type": data.get("page_type", "")
                }
        except Exception:
            pass

    return LAST_BROWSER_CONTEXT
