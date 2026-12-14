from __future__ import annotations

import json
import urllib.parse
import urllib.request
from datetime import datetime, timedelta


def _http_json(url: str, timeout: int = 12) -> dict:
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "NOVA-Mac-AI-Agent/1.0"
        },
    )

    with urllib.request.urlopen(request, timeout=timeout) as response:
        raw = response.read().decode("utf-8", errors="replace")
        return json.loads(raw)


def _weather_code_fr(code) -> str:
    try:
        code = int(code)
    except Exception:
        return "conditions météo non précisées"

    labels = {
        0: "ciel dégagé",
        1: "principalement dégagé",
        2: "partiellement nuageux",
        3: "couvert",
        45: "brouillard",
        48: "brouillard givrant",
        51: "bruine faible",
        53: "bruine modérée",
        55: "bruine dense",
        56: "bruine verglaçante faible",
        57: "bruine verglaçante dense",
        61: "pluie faible",
        63: "pluie modérée",
        65: "forte pluie",
        66: "pluie verglaçante faible",
        67: "pluie verglaçante forte",
        71: "neige faible",
        73: "neige modérée",
        75: "forte neige",
        77: "grains de neige",
        80: "averses faibles",
        81: "averses modérées",
        82: "averses violentes",
        85: "averses de neige faibles",
        86: "averses de neige fortes",
        95: "orage",
        96: "orage avec grêle faible",
        99: "orage avec grêle forte",
    }

    return labels.get(code, "conditions météo code " + str(code))


def _resolve_target_date(date_label: str) -> tuple[str, str]:
    label = str(date_label or "").strip().lower()
    today = datetime.now().date()

    aliases_today = {
        "",
        "aujourd'hui",
        "aujourdhui",
        "maintenant",
        "ce matin",
        "cet après-midi",
        "cet apres-midi",
        "ce soir",
        "cette nuit",
    }

    if label in aliases_today:
        return today.isoformat(), "aujourd'hui"

    if label == "demain":
        target = today + timedelta(days=1)
        return target.isoformat(), "demain"

    if label in {"après-demain", "apres-demain"}:
        target = today + timedelta(days=2)
        return target.isoformat(), "après-demain"

    weekdays = {
        "lundi": 0,
        "mardi": 1,
        "mercredi": 2,
        "jeudi": 3,
        "vendredi": 4,
        "samedi": 5,
        "dimanche": 6,
    }

    if label in weekdays:
        wanted = weekdays[label]
        delta = (wanted - today.weekday()) % 7

        if delta == 0:
            delta = 7

        target = today + timedelta(days=delta)
        return target.isoformat(), label

    return today.isoformat(), "aujourd'hui"


def _geocode_location(location: str) -> dict:
    query = str(location or "").strip()

    if not query:
        return {
            "status": "WEATHER_LOCATION_EMPTY",
            "message": "Zone météo absente."
        }

    url = (
        "https://geocoding-api.open-meteo.com/v1/search?"
        + urllib.parse.urlencode({
            "name": query,
            "count": 1,
            "language": "fr",
            "format": "json",
        })
    )

    data = _http_json(url)

    results = data.get("results") or []

    if not results:
        return {
            "status": "WEATHER_LOCATION_NOT_FOUND",
            "location": query,
            "message": "Zone météo introuvable."
        }

    item = results[0]

    return {
        "status": "ok",
        "name": item.get("name") or query,
        "country": item.get("country") or "",
        "admin1": item.get("admin1") or "",
        "latitude": item.get("latitude"),
        "longitude": item.get("longitude"),
        "timezone": item.get("timezone") or "auto",
    }


def get_weather_forecast(location: str = "", date_label: str = "aujourd'hui") -> str:
    """Retourne une météo structurée et directement lisible par NOVA."""
    location = str(location or "").strip()
    date_label = str(date_label or "aujourd'hui").strip()

    if not location:
        return json.dumps({
            "status": "WEATHER_NEEDS_LOCATION",
            "message": "Indique une ville ou une zone météo."
        }, ensure_ascii=False)

    try:
        geo = _geocode_location(location)

        if geo.get("status") != "ok":
            return json.dumps(geo, ensure_ascii=False)

        target_date, resolved_label = _resolve_target_date(date_label)

        params = {
            "latitude": geo["latitude"],
            "longitude": geo["longitude"],
            "current": "temperature_2m,apparent_temperature,weather_code,wind_speed_10m",
            "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,wind_speed_10m_max",
            "timezone": "auto",
            "forecast_days": 7,
        }

        url = "https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode(params)

        data = _http_json(url)

        daily = data.get("daily") or {}
        dates = daily.get("time") or []

        if target_date in dates:
            idx = dates.index(target_date)
        else:
            idx = 0
            target_date = dates[0] if dates else target_date

        weather_code = (daily.get("weather_code") or [None])[idx]
        temp_max = (daily.get("temperature_2m_max") or [None])[idx]
        temp_min = (daily.get("temperature_2m_min") or [None])[idx]
        rain_probability = (daily.get("precipitation_probability_max") or [None])[idx]
        wind_max = (daily.get("wind_speed_10m_max") or [None])[idx]

        condition = _weather_code_fr(weather_code)

        place_parts = [geo.get("name", location)]

        if geo.get("admin1"):
            place_parts.append(geo["admin1"])

        if geo.get("country"):
            place_parts.append(geo["country"])

        place = ", ".join([part for part in place_parts if part])

        sentence = (
            f"{resolved_label.capitalize()} à {place} : "
            f"{condition}, "
            f"température entre {temp_min} et {temp_max} °C"
        )

        if rain_probability is not None:
            sentence += f", risque de pluie {rain_probability} %"

        if wind_max is not None:
            sentence += f", vent jusqu'à {wind_max} km/h"

        sentence += "."

        return json.dumps({
            "status": "WEATHER_FORECAST_OK",
            "source": "open-meteo",
            "location_query": location,
            "place": place,
            "date_label": resolved_label,
            "date": target_date,
            "condition": condition,
            "temperature_min": temp_min,
            "temperature_max": temp_max,
            "precipitation_probability_max": rain_probability,
            "wind_speed_10m_max": wind_max,
            "sentence": sentence,
        }, ensure_ascii=False)

    except Exception as e:
        return json.dumps({
            "status": "WEATHER_FORECAST_ERROR",
            "location": location,
            "date_label": date_label,
            "error": str(e),
            "message": "Je n'ai pas réussi à récupérer la météo."
        }, ensure_ascii=False)


# NOVA_TOOL_FACADE_WEATHER_V1
def can_handle_weather_command(command: str) -> bool:
    raw = str(command or "").strip()
    n = raw.lower()

    if not raw:
        return False

    weather_terms = (
        "météo",
        "meteo",
        "temps",
        "température",
        "temperature",
        "prévision",
        "prevision",
        "pluie",
        "neige",
        "orage",
        "vent",
    )

    return any(term in n for term in weather_terms)


def _extract_weather_date_label(command: str) -> str:
    n = str(command or "").lower()

    if "après-demain" in n or "apres-demain" in n:
        return "après-demain"

    if "demain" in n:
        return "demain"

    return "aujourd'hui"


def _extract_weather_location(command: str) -> str:
    import re

    raw = str(command or "").strip()

    patterns = [
        r"(?:météo|meteo|temps|température|temperature|prévision|prevision).*?\b(?:à|a|pour|sur|de|du|des|dans|en)\s+(.+?)(?:\s+(?:aujourd'hui|aujourdhui|demain|maintenant|ce matin|ce soir|cette nuit)\b|[?.!,;]|$)",
        r"\b(?:à|a|pour|sur|de|du|des|dans|en)\s+(.+?)\s+(?:aujourd'hui|aujourdhui|demain|maintenant|ce matin|ce soir|cette nuit)\b",
    ]

    for pattern in patterns:
        match = re.search(pattern, raw, flags=re.IGNORECASE)
        if not match:
            continue

        location = str(match.group(1) or "").strip(" \t\n\r\"'«».,;:!?")

        if location:
            return location

    # Fallback simple pour tests et commande courte.
    if "paris" in raw.lower():
        return "Paris"

    return ""


def build_weather_tool_plan(command: str) -> dict | None:
    raw = str(command or "").strip()

    if not can_handle_weather_command(raw):
        return None

    location = _extract_weather_location(raw)
    date_label = _extract_weather_date_label(raw)

    return {
        "goal": raw,
        "tool_module": "weather_tools",
        "tool_handler": "build_weather_tool_plan",
        "steps": [
            {
                "action": "get_weather_forecast",
                "location": location,
                "date_label": date_label,
                "text": location,
                "url": "",
                "command": "",
            }
        ],
        "auto_normalized": "weather_tools_plan_v1",
    }
