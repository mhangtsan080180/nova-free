"""Read public release metadata only. Never fetch or execute an installer."""
import http.client
import json
import os
from pathlib import Path
import re
import tempfile
import threading
import time

REPO = "mhangtsan080180/nova-free"
DAY = 86400
VERSIONS = {"Lite": "0.1.1-rc.9", "Original": "0.1.1-rc.8", "FreeLLMAPI": "0.1.1-rc.8"}
LOCK = threading.Lock()


def version(value):
    match = re.fullmatch(r"(\d{1,6})\.(\d{1,6})\.(\d{1,6})(?:-rc\.(\d{1,6}))?", value)
    if match:
        return tuple(map(int, match.groups(default="1000000")))


def fetch():
    conn = http.client.HTTPSConnection("api.github.com", timeout=6)
    try:
        conn.request("GET", f"/repos/{REPO}/releases?per_page=100",
                     headers={"User-Agent": "NOVA-Release-Check"})
        response = conn.getresponse()
        if response.status != 200:
            raise OSError()
        data = json.loads(response.read(4_000_000))
        if not isinstance(data, list):
            raise ValueError()
        return data
    finally:
        conn.close()


def latest(edition, releases):
    prefix = edition.lower() + "-v"
    found = []
    for item in releases:
        tag = item.get("tag_name", "")
        if item.get("draft") or not tag.startswith(prefix):
            continue
        number = tag[len(prefix):]
        if version(number) and any(a.get("name") == f"NOVA-{edition}-{number}.zip"
                                   and a.get("state") == "uploaded" and a.get("size", 0) > 0
                                   for a in item.get("assets", [])):
            found.append(number)
    return max(found, key=version, default="")


def check(edition, force=False):
    current = VERSIONS[edition]
    cache = Path.home() / "Library/Caches" / ("NOVA-" + edition) / "release.json"
    with LOCK:
        number, stamp = "", 0
        try:
            record = json.loads(cache.read_text())
            if isinstance(record["version"], str):
                stamp = float(record["time"])
                number = record["version"]
        except (OSError, ValueError, KeyError, TypeError):
            pass
        offline = False
        if force or not 0 <= time.time() - stamp < DAY:
            try:
                number = latest(edition, fetch())
            except (OSError, ValueError, TypeError, AttributeError, http.client.HTTPException):
                offline = True
            else:
                try:
                    cache.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
                    with tempfile.NamedTemporaryFile(dir=cache.parent, mode="w", delete=False) as f:
                        json.dump(dict(time=time.time(), version=number), f)
                    os.replace(f.name, cache)
                except OSError:
                    pass
        url = ""
        if version(number) and version(number) > version(current):
            url = f"https://github.com/{REPO}/releases/tag/{edition.lower()}-v{number}"
            text = "Disponible : " + number
            if offline:
                text += " (hors ligne · en cache)"
        elif offline:
            text = "Vérification indisponible"
        else:
            text = "À jour" if number == current else "Aucune mise à jour publiée"
        return dict(text=text, url=url, current=current)
