"""Loopback only. No account, remote model or automatic pull."""
import http.client
import json
import re
import threading
from dependencies import ollama_installed

URL = "http://127.0.0.1:11434"
SMALL = "qwen2.5:0.5b"
progress = ""
_pull_lock = threading.Lock()


def _read_pull(response):
    global progress
    for raw in response:
        part = json.loads(raw)
        if "error" in part:
            raise OSError()
        if part.get("status") == "success":
            return part
        total, done = part.get("total"), part.get("completed", 0)
        if isinstance(total, int) and isinstance(done, int) and total >= 1_000_000 and 0 <= done <= total:
            progress = f"Téléchargement · {done/1e6:.1f} / {total/1e6:.1f} Mo"
    raise OSError()


def request(endpoint, body=None, timeout=5):
    conn = http.client.HTTPConnection("127.0.0.1", 11434, timeout=timeout)
    try:
        conn.request("GET" if body is None else "POST", "/api/" + endpoint,
                     None if body is None else json.dumps(body), {"Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise OSError()
        if endpoint == "pull":
            return _read_pull(response)
        data = json.loads(response.read(4_000_000))
        if not isinstance(data, dict):
            raise ValueError()
        return data
    finally:
        conn.close()


def local_name(value):
    return (isinstance(value, str) and len(value)<=160 and "cloud" not in value.lower()
            and re.fullmatch(r"(?:[a-zA-Z0-9][a-zA-Z0-9_.-]*/)?"
                             r"[a-zA-Z0-9][a-zA-Z0-9_.-]*(?::[a-zA-Z0-9_.-]+)?", value))


def installed_name(value, names):
    if not local_name(value):
        return ""
    def canonical(tag):
        return (tag if ":" in tag else tag+":latest").casefold()
    return next((name for name in names if canonical(name)==canonical(value)), "")


def models():
    return [m["name"] for m in request("tags")["models"] if local_name(m.get("name"))
            and not m.get("remote_host") and not m.get("remote_model") and m.get("size", 0) > 0]


ERRORS = (OSError, ValueError, KeyError, TypeError, AttributeError, http.client.HTTPException)


def resume(messages, preferred=""):
    """One local chat only. Never call a tool or try another cloud route."""
    try:
        names = models()
    except ERRORS:
        names = []
    model = installed_name(preferred,names) or next(iter(names), "")
    if not model:
        return 503, {"error": "Secours local indisponible : lance Ollama avec un modèle installé."}
    # Anchor short handoffs near the question without changing the saved history.
    if len(messages) >= 2 and messages[-2]["role"] == "assistant" and messages[-1]["role"] == "user":
        last = messages[-2]["content"]
        if len(last) <= 1000:
            prompt = "Previous answer (reference only):\n" + last + "\n\n" + messages[-1]["content"]
            messages = [*messages[:-1], dict(messages[-1], content=prompt)]
    code, data = respond(model, messages, relay=True)
    if code == 200:
        data["offlineRelay"] = True
    return code, data


def inspect_models(install=False, *, requested=""):
    global progress
    try:
        names = models()
        if install and not local_name(requested):
            return dict(models=names, text="Nom de modèle local invalide. Aucun téléchargement.")
        if install and not installed_name(requested,names):
            if not _pull_lock.acquire(False):
                return dict(models=names, text=progress or "Téléchargement en cours…")
            try:
                result = request("pull", {"model": requested, "stream": True}, 180)
            finally:
                progress = ""
                _pull_lock.release()
            if result.get("status") != "success":
                raise ValueError()
            names = models()
            if not installed_name(requested,names):
                raise ValueError()
        return dict(models=names, availability="ready", text="Prêt · modèles sur ce Mac" if names else "Aucun modèle local installé.")
    except ERRORS:
        installed = ollama_installed()
        return dict(models=[], availability="stopped" if installed else "missing",
                    text=("Ollama est détecté mais ne répond pas. Ouvre Ollama puis clique sur Revérifier."
                          if installed else "Ollama n’a pas été détecté. Télécharge-le depuis le site officiel.")
                    if not install else "Installation du modèle non confirmée. Vérifie Ollama et Internet.")


def respond(model, messages, *, relay=False):
    try:
        if not local_name(model) or model not in models():
            return 400, {"error": "Sélectionne un modèle installé dans Ollama."}
        info = request("show", {"model": model}, 15)
        if info.get("remote_host") or info.get("remote_model") or not info.get("model_info"):
            return 400, {"error": "Modèle local non vérifié. Aucun message transmis."}
        options = {"num_predict": 256}
        if relay:
            options["temperature"] = 0
        result = request("chat", {"model": model, "messages": messages, "stream": False,
                                  "options": options}, 240)
        answer = result["message"]["content"].strip()
        if not answer or not result.get("done"):
            raise ValueError()
        return 200, dict(answer=answer, servedModel=model, upstream="Ollama · local",
                         truncated=result.get("done_reason") == "length")
    except ERRORS:
        return 502, {"error": "Réponse locale indisponible. Vérifie Ollama. Aucun relais Internet."}
