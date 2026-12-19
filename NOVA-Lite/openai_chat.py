"""Direct, explicit text chat. No proxy, redirects, tools or fallback."""
import http.client
import json
import re

MODEL = "gpt-5.4-mini"
URL = "https://api.openai.com/v1"


def valid(key):
    return isinstance(key, str) and re.fullmatch(r"sk-[A-Za-z0-9_-]{16,509}", key)


def respond(key, messages, model=MODEL):
    if not valid(key):
        return 400, {"error": "Clé OpenAI absente ou format invalide."}
    if key in model or any(key in m["content"] for m in messages):
        return 400, {"error": "Retire la clé du message."}
    conn = http.client.HTTPSConnection("api.openai.com", timeout=40)
    try:
        body = json.dumps(dict(model=model, input=messages, store=False,
                               instructions="Tu es NOVA. Réponds en français. Aucune action sur le Mac."))
        conn.request("POST", "/v1/responses", body,
                     {"Authorization": "Bearer " + key, "Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            code = response.status
            hint = {401: "Clé refusée", 429: "Quota ou limite atteint"}.get(code, "Requête refusée")
            return (code if 400 <= code < 600 else 502), {"error": f"OpenAI · HTTP {code} · {hint}.",
                                                         "unavailable": code in (502,503,504)}
        data = json.loads(response.read(4_000_000))
        answer = "\n".join(c["text"] for item in data["output"] if item.get("type") == "message"
                           for c in item["content"] if c.get("type") == "output_text").strip()
        if not answer:
            raise ValueError()
        return 200, dict(answer=answer.replace(key, "[masqué]"), upstream="OpenAI",
                         servedModel=str(data.get("model") or model).replace(key, "[masqué]"),
                         truncated=data.get("status") == "incomplete")
    except (OSError, http.client.HTTPException) as exc:
        timeout = isinstance(exc, TimeoutError)
        return (504 if timeout else 502), {"error": "OpenAI · délai dépassé." if timeout else "OpenAI inaccessible.",
                                           "unavailable": True}
    except (ValueError, KeyError, TypeError, AttributeError):
        return 502, {"error": "OpenAI inaccessible ou réponse illisible. Aucun renvoi."}
    finally:
        conn.close()
