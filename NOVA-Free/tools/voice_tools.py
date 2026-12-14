

# DOM MIGRATION POLICY
DOM_FIRST = True

from pathlib import Path
from datetime import datetime
import subprocess
import os
import time
import urllib.parse

import sounddevice as sd
import soundfile as sf
from dotenv import load_dotenv
from openai import OpenAI

execute_tool = None
route_voice_intent = None
build_desktop_plan = None
execute_desktop_plan = None
retry_step = None


def load_legacy_voice_dependencies():
    global execute_tool
    global route_voice_intent
    global build_desktop_plan
    global execute_desktop_plan
    global retry_step

    if execute_tool is None:
        from tools.agent_tools import execute_tool as loaded_execute_tool
        execute_tool = loaded_execute_tool

    if route_voice_intent is None:
        from tools.voice_intent_router import route_voice_intent as loaded_route_voice_intent
        route_voice_intent = loaded_route_voice_intent

    if build_desktop_plan is None or execute_desktop_plan is None:
        from tools.desktop_agent import build_desktop_plan as loaded_build_desktop_plan
        from tools.desktop_agent import execute_desktop_plan as loaded_execute_desktop_plan
        build_desktop_plan = loaded_build_desktop_plan
        execute_desktop_plan = loaded_execute_desktop_plan

    if retry_step is None:
        from engine.nova_engine import retry_step as loaded_retry_step
        retry_step = loaded_retry_step

from tools.chrome_dom_tools import (
    chrome_get_dom_summary,
    chrome_click_text,
    chrome_search_google,
    chrome_fill_active_or_first_input
)

load_dotenv()

ROOT = Path(__file__).resolve().parents[1]
LOG_FILE = ROOT / "logs" / "voice_tools.log"

AGENT_NAME = os.getenv("VOICE_AGENT_NAME", "nova").lower()
STT_MODEL = os.getenv("VOICE_STT_MODEL", "gpt-4o-mini-transcribe")
TTS_MODEL = os.getenv("VOICE_TTS_MODEL", "gpt-4o-mini-tts")
TTS_VOICE = os.getenv("VOICE_TTS_VOICE", "nova")
VISION_SUMMARY_MODEL = os.getenv("VOICE_VISION_SUMMARY_MODEL", os.getenv("OPENAI_MODEL", "gpt-5.4-mini"))

SESSION_TIMEOUT = 120

conversation_mode = False
last_interaction_time = 0
google_search_mode = False

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

def log_voice(action: str, result: str):
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(f"[{datetime.now().isoformat()}] {action}\n{result}\n---\n")

def record_audio(seconds: int = 5, samplerate: int = 16000):
    audio_dir = ROOT / "workspace" / "voice"
    audio_dir.mkdir(parents=True, exist_ok=True)

    path = audio_dir / f"input_{datetime.now().strftime('%Y%m%d_%H%M%S')}.wav"

    print(f"Écoute {seconds}s...")
    recording = sd.rec(
        int(seconds * samplerate),
        samplerate=samplerate,
        channels=1,
        dtype="float32"
    )
    sd.wait()

    sf.write(str(path), recording, samplerate)
    log_voice("RECORD_AUDIO", str(path))

    return path

def record_until_silence(
    samplerate: int = 16000,
    block_duration: float = 0.15,
    silence_limit: float = 1.8,
    max_duration: float = 30.0,
    threshold: float = 0.009
):
    import numpy as np
    import queue

    audio_dir = ROOT / "workspace" / "voice"
    audio_dir.mkdir(parents=True, exist_ok=True)

    path = audio_dir / f"input_{datetime.now().strftime('%Y%m%d_%H%M%S')}.wav"

    print("Micro ouvert en continu... parle naturellement.")

    q = queue.Queue()
    chunks = []
    silence_time = 0.0
    total_time = 0.0
    started = False

    block_size = int(samplerate * block_duration)

    def callback(indata, frames, time_info, status):
        q.put(indata.copy())

    with sd.InputStream(
        samplerate=samplerate,
        channels=1,
        dtype="float32",
        blocksize=block_size,
        callback=callback
    ):
        while total_time < max_duration:
            block = q.get()
            volume = float(np.sqrt(np.mean(block ** 2)))

            chunks.append(block)

            if volume >= threshold:
                started = True
                silence_time = 0.0
            elif started:
                silence_time += block_duration

            total_time += block_duration

            if started and silence_time >= silence_limit:
                break

    if not chunks:
        raise RuntimeError("Aucun audio enregistré.")

    recording = np.concatenate(chunks, axis=0)
    sf.write(str(path), recording, samplerate)

    log_voice("RECORD_UNTIL_SILENCE_STREAM", str(path))
    return path


def transcribe_audio(path: Path):
    with path.open("rb") as audio_file:
        transcript = client.audio.transcriptions.create(
            model=STT_MODEL,
            file=audio_file
        )

    text = transcript.text.strip()
    log_voice("TRANSCRIBE", text)

    return text

def speak(text: str):
    audio_dir = ROOT / "workspace" / "voice"
    audio_dir.mkdir(parents=True, exist_ok=True)

    output = audio_dir / f"reply_{datetime.now().strftime('%Y%m%d_%H%M%S')}.mp3"

    with client.audio.speech.with_streaming_response.create(
        model=TTS_MODEL,
        voice=TTS_VOICE,
        input=text[:4000],
        instructions="Voix masculine posée, claire, directe, style assistant technique francophone."
    ) as response:
        response.stream_to_file(output)

    subprocess.run(["afplay", str(output)], check=False)
    log_voice("SPEAK", text)

    return f"Réponse vocale jouée : {output}"

def extract_command_after_name(text: str):
    clean = text.strip()
    lowered = clean.lower()

    triggers = [
        AGENT_NAME,
        f"hey {AGENT_NAME}",
        f"ok {AGENT_NAME}",
        f"dis {AGENT_NAME}"
    ]

    for trigger in triggers:
        if lowered.startswith(trigger):
            return clean[len(trigger):].strip(" ,.:;!-")

    return None

def execute_via_nova_engine(command: str):
    try:
        from engine.nova_engine import llm_decide, run_engine_step
        from state.task_state import add_task

        decision = llm_decide({
            "goal": command,
            "system_state": "voice_tools structured bridge"
        })

        if isinstance(decision, dict) and "steps" in decision:
            plan = {
                "goal": command,
                "steps": decision["steps"]
            }
        else:
            return {
                "status": "llm_decide_failed",
                "decision": decision
            }

        add_task(command, plan)
        result = run_engine_step()

        return {
            "status": "nova_engine_executed",
            "decision": decision,
            "result": result
        }

    except Exception as e:
        return {
            "status": "nova_engine_error",
            "error": str(e)
        }


def try_chrome_dom_first(command: str):
    lowered = command.lower().strip()

    if lowered.startswith(("clique ", "clic ", "appuie sur ")):
        target = (
            lowered
            .replace("clique sur ", "", 1)
            .replace("clique ", "", 1)
            .replace("clic sur ", "", 1)
            .replace("clic ", "", 1)
            .replace("appuie sur ", "", 1)
            .strip()
        )
        if target:
            return chrome_click_text(target)

    if lowered.startswith(("cherche ", "recherche ")):
        query = (
            command
            .replace("cherche ", "", 1)
            .replace("recherche ", "", 1)
            .strip()
        )
        if query:
            return chrome_search_google(query)

    if lowered.startswith(("écris ", "ecris ", "tape ", "saisis ", "remplis ")):
        value = (
            command
            .replace("écris ", "", 1)
            .replace("ecris ", "", 1)
            .replace("tape ", "", 1)
            .replace("saisis ", "", 1)
            .replace("remplis ", "", 1)
            .strip()
        )
        if value:
            return chrome_fill_active_or_first_input(value)

    return None


def generate_voice_reply(command: str):
    try:
        response = client.responses.create(
            model=VISION_SUMMARY_MODEL,
            instructions=(
                "Tu es Nova, un assistant vocal macOS personnel. "
                "Tu réponds en français, naturellement, brièvement, sans lancer d'action système. "
                "Si l'utilisateur discute, réponds comme une présence vocale utile. "
                "Ne dis pas que tu ne peux pas agir, sauf si c'est nécessaire."
            ),
            input=command
        )

        return response.output[0].content[0].text.strip()

    except Exception as e:
        return f"Erreur conversation vocale : {e}"


def execute_voice_command(command: str):
    global google_search_mode

    load_legacy_voice_dependencies()

    route = route_voice_intent(command)

    tool = route.get("tool", "none")
    arguments = route.get("arguments", {})
    spoken_reply = route.get("spoken_reply", "Action traitée.")
    confidence = float(route.get("confidence", 0))

    agent = route.get("agent", "unknown")
    requires_verification = bool(
        route.get("requires_verification", False)
    )
    risk = route.get("risk", "low")

    lowered_command = command.lower().strip()

    conversational_prefixes = (
        "réponds", "reponds", "dis", "parle", "explique",
        "discute", "raconte", "résume", "resume"
    )

    if lowered_command.startswith(conversational_prefixes):
        speak(spoken_reply)
        return {
            "route": route,
            "result": "Réponse vocale conversationnelle.",
            "verification": {
                "required": False,
                "agent": agent,
                "risk": risk
            }
        }

    complex_browser_words = [
        "youtube", "chatgpt", "cherche", "recherche", "sélectionne",
        "selectionne", "ouvre", "lis", "titre", "page"
    ]

    should_use_nova_engine = (
        agent == "browser"
        and sum(1 for word in complex_browser_words if word in lowered_command) >= 2
    )

    if should_use_nova_engine:
        nova_result = execute_via_nova_engine(command)

        if nova_result.get("status") == "nova_engine_executed":
            speak("Commande exécutée par Nova.")
            return {
                "route": {
                    "tool": "nova_engine",
                    "arguments": {"command": command}
                },
                "result": nova_result,
                "verification": {
                    "required": requires_verification,
                    "agent": agent,
                    "risk": risk
                }
            }

    if google_search_mode and lowered_command and not any(w in lowered_command for w in [
        "ouvre", "clique", "regarde", "trouve", "cherche", "va", "écris", "tape", "saisis"
    ]):
        query = urllib.parse.quote_plus(command.strip())
        result = execute_tool("chrome_search_google", {"query": command.strip()})
        google_search_mode = False
        speak(f"Je recherche {command}.")
        return {
            "route": {"tool": "chrome_search_google", "arguments": {"query": command.strip()}},
            "result": result,
            "verification": {
                "required": requires_verification,
                "agent": agent,
                "risk": risk
            }
        }

    if tool == "none" and agent == "conversation":
        speak(spoken_reply)
        return {
            "route": route,
            "result": spoken_reply,
            "verification": {
                "required": False,
                "agent": agent,
                "risk": risk
            }
        }

    if tool == "none":
        dom_result = try_chrome_dom_first(command)

        if dom_result and not str(dom_result).startswith(("ELEMENT_NOT_FOUND", "INPUT_NOT_FOUND")):

            verification = {}

            if str(dom_result).startswith("NAVIGATING:"):
                target_url = str(dom_result).replace("NAVIGATING:", "", 1).strip()

                try:
                    from urllib.parse import urlparse
                    domain = urlparse(target_url).netloc.replace("www.", "")

                    if domain:
                        verification["navigation_wait"] = execute_tool(
                            "chrome_wait_for_url_contains",
                            {"fragment": domain, "timeout": 10}
                        )

                    verification["dom_wait"] = execute_tool(
                        "chrome_wait_for_dom_ready",
                        {"timeout": 10}
                    )
                except Exception as e:
                    verification["wait_error"] = str(e)

                verification["url"] = execute_tool("chrome_get_active_url", {})
                verification["title"] = execute_tool("chrome_get_active_title", {})

            verification["required"] = requires_verification
            verification["agent"] = agent
            verification["risk"] = risk

            speak("Action Chrome effectuée.")

            return {
                "route": route,
                "fallback": "chrome_dom_first",
                "result": dom_result,
                "verification": verification
            }

        vision = execute_tool("screenshot_and_ocr", {})
        screen_text = ""

        if isinstance(vision, dict):
            screen_text = vision.get("text", "")

        plan = build_desktop_plan(command, screen_text)
        desktop_results = execute_desktop_plan(plan)

        spoken_reply = "Action tentée."
        speak(spoken_reply)

        return {
            "route": route,
            "fallback": "desktop_agent",
            "plan": plan,
            "result": desktop_results,
            "verification": {
                "required": requires_verification,
                "agent": agent,
                "risk": risk
            }
        }

    if confidence < 0.5:
        speak(spoken_reply)
        return {
            "route": route,
            "result": "Confiance insuffisante."
        }

    if tool in ["click_text_on_screen", "find_text_on_screen", "chrome_click_text", "chrome_search_google"]:
        dom_result = try_chrome_dom_first(command)

        if dom_result and not str(dom_result).startswith(("ELEMENT_NOT_FOUND", "INPUT_NOT_FOUND")):

            verification = {}

            if str(dom_result).startswith("NAVIGATING:"):
                target_url = str(dom_result).replace("NAVIGATING:", "", 1).strip()

                try:
                    from urllib.parse import urlparse
                    domain = urlparse(target_url).netloc.replace("www.", "")

                    if domain:
                        verification["navigation_wait"] = execute_tool(
                            "chrome_wait_for_url_contains",
                            {"fragment": domain, "timeout": 10}
                        )

                    verification["dom_wait"] = execute_tool(
                        "chrome_wait_for_dom_ready",
                        {"timeout": 10}
                    )
                except Exception as e:
                    verification["wait_error"] = str(e)

                verification["url"] = execute_tool("chrome_get_active_url", {})
                verification["title"] = execute_tool("chrome_get_active_title", {})

            verification["required"] = requires_verification
            verification["agent"] = agent
            verification["risk"] = risk

            speak("Action Chrome effectuée.")

            return {
                "route": route,
                "fallback": "chrome_dom_first_before_router_tool",
                "result": dom_result,
                "verification": verification
            }

    result = execute_tool(tool, arguments)

    verification = {}

    if requires_verification:
        verification["required"] = True
        verification["agent"] = agent
        verification["risk"] = risk
    else:
        verification["required"] = False

    if tool == "chrome_click_text" and str(result).upper() == "ELEMENT_NOT_FOUND":
        recovery_step = {
            "action": "chrome_click_text",
            "text": arguments.get("text", "")
        }
        recovery_result = retry_step(recovery_step)

        verification["recovery_step"] = recovery_step
        verification["recovery_result"] = recovery_result

        if isinstance(recovery_result, dict) and recovery_result.get("status") in ["recovered", "recovered_from_memory"]:
            result = recovery_result
            spoken_reply = "Action Chrome récupérée automatiquement."

    if tool in ["chrome_search_google", "open_installed_app"]:
        raw = str(arguments).lower()
        if "google" in raw:
            google_search_mode = True

    if tool == "screenshot_and_ocr" and isinstance(result, dict):
        visible_text = result.get("text", "").strip()

        if visible_text:
            summary_prompt = (
                "Résume en français, en 2 phrases courtes, ce qui est visible à l'écran. "
                "Sois concret, ne mentionne pas les erreurs OCR. Texte OCR :\n"
                + visible_text[:4000]
            )

            summary_response = client.responses.create(
                model=VISION_SUMMARY_MODEL,
                instructions="Tu es l'œil d'un agent vocal macOS. Tu décris sobrement ce qui est visible.",
                input=summary_prompt
            )

            spoken_reply = summary_response.output[0].content[0].text.strip()
        else:
            spoken_reply = "Je vois l'écran, mais je n'arrive pas à lire de texte exploitable."

    if isinstance(result, str) and (
        result.startswith("Erreur")
        or result.startswith("Outil inconnu")
        or "Unable to find application" in result
    ):
        spoken_reply = result

    speak(spoken_reply)

    return {
        "route": route,
        "result": result,
        "verification": verification
    }

def listen_once(seconds: int = 5):
    global conversation_mode
    global last_interaction_time

    audio_path = record_audio(seconds=seconds)
    text = transcribe_audio(audio_path)

    now = time.time()

    if conversation_mode:
        if now - last_interaction_time > SESSION_TIMEOUT:
            conversation_mode = False
            log_voice("SESSION_TIMEOUT", "Conversation mode désactivé.")

    clean = text.strip()

    if clean.lower() == AGENT_NAME:
        conversation_mode = True
        last_interaction_time = now

        speak("Oui ?")

        return {
            "heard": text,
            "conversation_mode": True,
            "result": "Wake word détecté."
        }

    command = extract_command_after_name(text)

    if not command and conversation_mode and clean:
        command = clean

    if not command:
        if conversation_mode:
            message = "Conversation active : aucune commande entendue."
            log_voice("NO_COMMAND_IN_SESSION", message)
            return message

        message = f"Nom d'activation non détecté. Entendu : {text}"
        log_voice("NO_WAKE_WORD", message)
        return message

    conversation_mode = True
    last_interaction_time = now

    result = execute_voice_command(command)

    return {
        "heard": text,
        "command": command,
        "conversation_mode": conversation_mode,
        "result": result
    }

def jarvis_loop():
    print(f"Mode Jarvis actif. Nom d'activation : {AGENT_NAME}")
    print("Parle naturellement. Dis stop, arrête ou quitte pour arrêter.")

    speak("Mode Jarvis activé.")

    while True:
        try:
            audio_path = record_until_silence()
            text = transcribe_audio(audio_path).strip()

            if not text:
                continue

            print(f"Entendu : {text}")
            lowered = text.lower().strip()

            if lowered in ("stop", "arrête", "arrete", "quitte", "ferme", "fin"):
                speak("Mode Jarvis arrêté.")
                print("Mode Jarvis arrêté.")
                break

            command = extract_command_after_name(text)

            if not command:
                command = text

            result = execute_voice_command(command)
            print(result)

        except KeyboardInterrupt:
            speak("Mode Jarvis arrêté.")
            print("Mode Jarvis arrêté.")
            break

        except Exception as exc:
            error = f"Erreur jarvis_loop : {exc}"
            log_voice("ERROR", error)
            print(error)
            speak("Erreur dans le mode Jarvis.")


def voice_loop(seconds: int = 5):
    print(f"Mode vocal actif. Nom d'activation : {AGENT_NAME}")
    print("CTRL+C pour arrêter.")

    while True:
        try:
            result = listen_once(seconds=seconds)
            print(result)
        except KeyboardInterrupt:
            print("Mode vocal arrêté.")
            break
        except Exception as exc:
            error = f"Erreur voice_loop : {exc}"
            log_voice("ERROR", error)
            print(error)

if __name__ == "__main__":
    pass

# LEGACY AUTO START DISABLED
# jarvis_loop()


def normalize_voice_command(text: str):
    text = text.strip().lower()

    if text in ["google", "ouvre google", "google."]:
        return "search_google"

    if text in ["chatgpt", "ouvre chatgpt", "ouvre chat gpt"]:
        return "open_chatgpt"

    if text in ["valide", "ok", "go"]:
        return "confirm"

    if text.startswith("tape"):
        return "type_text"

    return "agent"

