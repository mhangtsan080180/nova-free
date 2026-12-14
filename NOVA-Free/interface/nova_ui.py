#!/usr/bin/env python3
"""NOVA Command Center V2.

Interface volontairement simple :
- micro actif automatiquement au lancement ;
- aucun bouton micro ;
- animation NOVA au centre ;
- écran résultats à droite ;
- input texte unique en bas ;
- comportement vocal aligné sur agent.py --voice via process_voice_transcription().
"""

from __future__ import annotations

import argparse
import json
import math
import queue
import sys
import threading
import time
import traceback
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

MAX_OUTPUT_CHARS = 12000


class Theme:
    bg = "#02060d"
    panel = "#06111f"
    panel_2 = "#081827"
    panel_3 = "#0d2538"
    border = "#1f5f87"
    border_soft = "#16364f"
    cyan = "#31d9ff"
    cyan_2 = "#159cff"
    green = "#39e58c"
    amber = "#f7b955"
    red = "#ff4f68"
    violet = "#9b6bff"
    text = "#e8f7ff"
    muted = "#8fa9bd"
    dim = "#5f768a"
    input_bg = "#01040a"


def compact(value: Any, max_len: int = 5000) -> str:
    if value is None:
        text = ""
    elif isinstance(value, (dict, list)):
        text = json.dumps(value, ensure_ascii=False, indent=2)
    else:
        text = str(value)

    text = text.strip()
    return text if len(text) <= max_len else text[: max_len - 1] + "…"


# NOVA_INTERFACE_TEXT_USES_VOICE_PIPELINE_V1
def normalize_text_command_for_voice_pipeline(command: str) -> str:
    """Transforme l'input texte UI en commande compatible agent.py --voice.

    L'interface graphique ne doit pas router différemment de agent.py --voice.
    Pour le texte manuel, on ajoute seulement le wake word Nova si absent,
    afin de passer dans process_voice_transcription().
    """
    raw = str(command or "").strip()

    if not raw:
        return raw

    lowered = raw.lower().strip()

    wake_prefixes = (
        "nova",
        "nova,",
        "nova.",
        "nova:",
        "hey nova",
        "ok nova",
    )

    if lowered.startswith(wake_prefixes):
        return raw

    return "Nova, " + raw


def smoke_test() -> None:
    import tkinter  # noqa: F401

    print("NOVA_COMMAND_CENTER_V2_SMOKE_TEST_OK")
    print("ROOT", ROOT)


try:
    import tkinter as tk
except Exception as import_error:  # pragma: no cover
    tk = None
    TK_IMPORT_ERROR = import_error
else:
    TK_IMPORT_ERROR = None


class NovaUI:
    def __init__(self, root: "tk.Tk") -> None:
        self.root = root
        self.events: "queue.Queue[tuple[str, Any]]" = queue.Queue()

        self.status_var = tk.StringVar(value="NOVA en veille active")
        self.voice_status_var = tk.StringVar(value="Micro actif par défaut")
        self.goal_var = tk.StringVar(value='Dis "Nova" puis ta commande')
        self.input_var = tk.StringVar()

        self.mode = "idle"
        self.animation_tick = 0
        self.text_worker_busy = False
        self.voice_enabled = True
        self.voice_thread: threading.Thread | None = None
        self.last_voice_error = ""
        self.openai_key_notice_shown = False

        self.root.title("NOVA Command Center V2")
        self.root.configure(bg=Theme.bg)
        self.root.geometry("1280x780")
        self.root.minsize(980, 620)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self._build_layout()
        self._animate_orb()
        self._poll_events()

        self.root.after(500, self.start_voice_or_configure_openai)

    def _build_layout(self) -> None:
        self.root.rowconfigure(0, weight=1)
        self.root.rowconfigure(1, weight=0)
        self.root.columnconfigure(0, weight=1)

        main = tk.Frame(self.root, bg=Theme.bg)
        main.grid(row=0, column=0, sticky="nsew", padx=18, pady=(18, 10))
        main.rowconfigure(0, weight=1)
        main.columnconfigure(0, weight=3)
        main.columnconfigure(1, weight=2)

        self._build_nova_core(main)
        self._build_result_screen(main)
        self._build_text_input(self.root)

    def _build_nova_core(self, parent: "tk.Frame") -> None:
        core = tk.Frame(
            parent,
            bg=Theme.panel,
            highlightbackground=Theme.border,
            highlightthickness=1,
        )
        core.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        core.rowconfigure(0, weight=1)
        core.rowconfigure(1, weight=0)
        core.columnconfigure(0, weight=1)

        orb_shell = tk.Frame(core, bg=Theme.panel)
        orb_shell.grid(row=0, column=0, sticky="nsew")
        orb_shell.rowconfigure(0, weight=1)
        orb_shell.columnconfigure(0, weight=1)

        self.orb_canvas = tk.Canvas(
            orb_shell,
            width=560,
            height=560,
            bg=Theme.panel,
            highlightthickness=0,
        )
        self.orb_canvas.grid(row=0, column=0, sticky="nsew", padx=20, pady=20)

        status = tk.Frame(core, bg=Theme.panel)
        status.grid(row=1, column=0, sticky="ew", padx=22, pady=(0, 22))
        status.columnconfigure(0, weight=1)

        tk.Label(
            status,
            text="NOVA",
            bg=Theme.panel,
            fg=Theme.text,
            font=("Helvetica", 34, "bold"),
        ).grid(row=0, column=0, sticky="w")

        tk.Label(
            status,
            textvariable=self.status_var,
            bg=Theme.panel,
            fg=Theme.cyan,
            font=("Helvetica", 15, "bold"),
        ).grid(row=1, column=0, sticky="w", pady=(4, 0))

        tk.Label(
            status,
            textvariable=self.goal_var,
            bg=Theme.panel,
            fg=Theme.muted,
            font=("Helvetica", 12),
        ).grid(row=2, column=0, sticky="w", pady=(6, 0))

        tk.Label(
            status,
            textvariable=self.voice_status_var,
            bg=Theme.panel,
            fg=Theme.green,
            font=("Helvetica", 11, "bold"),
        ).grid(row=3, column=0, sticky="w", pady=(6, 0))

    def _build_result_screen(self, parent: "tk.Frame") -> None:
        screen = tk.Frame(
            parent,
            bg=Theme.panel_2,
            highlightbackground=Theme.border,
            highlightthickness=1,
        )
        screen.grid(row=0, column=1, sticky="nsew")
        screen.rowconfigure(1, weight=1)
        screen.columnconfigure(0, weight=1)

        header = tk.Frame(screen, bg=Theme.panel_2)
        header.grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 8))
        header.columnconfigure(0, weight=1)

        tk.Label(
            header,
            text="Écran résultats",
            bg=Theme.panel_2,
            fg=Theme.text,
            font=("Helvetica", 16, "bold"),
        ).grid(row=0, column=0, sticky="w")

        tk.Label(
            header,
            text='Micro toujours actif · Wake word obligatoire : "Nova"',
            bg=Theme.panel_2,
            fg=Theme.muted,
            font=("Helvetica", 10),
        ).grid(row=1, column=0, sticky="w", pady=(3, 0))

        shell = tk.Frame(screen, bg=Theme.panel_2)
        shell.grid(row=1, column=0, sticky="nsew", padx=14, pady=(0, 14))
        shell.rowconfigure(0, weight=1)
        shell.columnconfigure(0, weight=1)

        self.result_output = tk.Text(
            shell,
            bg=Theme.input_bg,
            fg=Theme.text,
            insertbackground=Theme.cyan,
            relief="flat",
            wrap="word",
            font=("Menlo", 11),
            padx=14,
            pady=14,
        )
        self.result_output.grid(row=0, column=0, sticky="nsew")

        scroll = tk.Scrollbar(shell, orient="vertical", command=self.result_output.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.result_output.configure(yscrollcommand=scroll.set)

        self._append_result(
            'NOVA > Interface prête.\n'
            'NOVA > Le micro est actif automatiquement.\n'
            'NOVA > Dis : Nova analyse l’onglet actif.\n'
            'NOVA > Ou écris une commande en bas et appuie sur Entrée.\n'
        )

    def _build_text_input(self, parent: "tk.Tk") -> None:
        bar = tk.Frame(
            parent,
            bg=Theme.panel,
            highlightbackground=Theme.border,
            highlightthickness=1,
        )
        bar.grid(row=1, column=0, sticky="ew", padx=18, pady=(0, 18))
        bar.columnconfigure(0, weight=1)

        self.entry = tk.Entry(
            bar,
            textvariable=self.input_var,
            bg=Theme.input_bg,
            fg=Theme.text,
            insertbackground=Theme.cyan,
            relief="flat",
            font=("Helvetica", 17),
        )
        self.entry.grid(row=0, column=0, sticky="ew", ipady=16, padx=14, pady=12)
        self.entry.bind("<Return>", lambda _event: self.run_text_command())
        self.entry.focus_set()

        hint = tk.Label(
            bar,
            text='Entrée = envoyer · Vocal actif en continu · Dis "Nova stop" pour arrêter la boucle vocale',
            bg=Theme.panel,
            fg=Theme.dim,
            font=("Helvetica", 10),
        )
        hint.grid(row=1, column=0, sticky="w", padx=14, pady=(0, 10))

    def _append_result(self, text: str) -> None:
        self.result_output.configure(state="normal")
        self.result_output.insert("end", text)
        self.result_output.see("end")
        self.result_output.configure(state="disabled")

    def _set_mode(self, mode: str, status: str | None = None) -> None:
        self.mode = mode
        if status:
            self.status_var.set(status)

    def _animate_orb(self) -> None:
        if not hasattr(self, "orb_canvas"):
            self.root.after(55, self._animate_orb)
            return

        self.animation_tick += 1
        t = self.animation_tick
        c = self.orb_canvas
        c.delete("all")

        width = max(420, c.winfo_width())
        height = max(420, c.winfo_height())
        cx = width // 2
        cy = height // 2

        mode_colors = {
            "idle": Theme.cyan,
            "listening": Theme.green,
            "thinking": Theme.violet,
            "speaking": Theme.cyan_2,
            "success": Theme.green,
            "error": Theme.red,
        }
        color = mode_colors.get(self.mode, Theme.cyan)

        base_radius = min(width, height) * 0.24
        pulse = 1.0 + 0.07 * math.sin(t / 5)
        speed = 3.1 if self.mode == "listening" else 2.0 if self.mode == "thinking" else 1.2
        base_angle = (t * speed * 4) % 360

        for i, radius_factor in enumerate([1.55, 1.25, 0.95, 0.7]):
            r = base_radius * radius_factor + 7 * math.sin((t + i * 13) / 10)
            c.create_oval(
                cx - r,
                cy - r,
                cx + r,
                cy + r,
                outline=Theme.border_soft if i else Theme.border,
                width=1 if i else 2,
            )

        for i, radius_factor in enumerate([1.45, 1.15, 0.85]):
            r = base_radius * radius_factor
            start = base_angle * (1 if i % 2 == 0 else -1) + i * 83
            extent = 85 + 32 * math.sin((t + i * 11) / 8)
            c.create_arc(cx - r, cy - r, cx + r, cy + r, start=start, extent=extent, outline=color, width=4, style="arc")
            c.create_arc(cx - r, cy - r, cx + r, cy + r, start=start + 180, extent=extent / 2, outline=Theme.cyan_2, width=2, style="arc")

        inner = base_radius * 0.36 * pulse
        c.create_oval(cx - inner, cy - inner, cx + inner, cy + inner, fill=Theme.panel_3, outline=color, width=3)
        c.create_oval(cx - inner * 0.45, cy - inner * 0.45, cx + inner * 0.45, cy + inner * 0.45, fill=color, outline="")
        c.create_oval(cx - inner * 0.16, cy - inner * 0.16, cx + inner * 0.16, cy + inner * 0.16, fill=Theme.text, outline="")

        for i in range(18):
            angle = math.radians(base_angle + i * 20)
            r = base_radius * 1.42 + 10 * math.sin((t + i * 5) / 9)
            x = cx + math.cos(angle) * r
            y = cy + math.sin(angle) * r
            dot = 2.5 + 1.5 * abs(math.sin((t + i) / 5))
            c.create_oval(x - dot, y - dot, x + dot, y + dot, fill=color, outline="")

        bars = 38
        bar_width = min(9, max(4, width // 80))
        total_width = bars * bar_width * 1.8
        start_x = cx - total_width / 2
        y_mid = cy + base_radius * 1.75

        for i in range(bars):
            x = start_x + i * bar_width * 1.8
            amp = 10 + 22 * abs(math.sin((t + i * 2) / 7))
            if self.mode == "listening":
                amp += 20 * abs(math.sin((t + i) / 3))
            elif self.mode == "thinking":
                amp += 12 * abs(math.cos((t + i) / 4))
            c.create_line(x, y_mid - amp / 2, x, y_mid + amp / 2, fill=color, width=2)

        status_text = {
            "idle": "ÉCOUTE PASSIVE",
            "listening": "MICRO ACTIF",
            "thinking": "ANALYSE",
            "speaking": "RÉPONSE",
            "success": "OK",
            "error": "ERREUR",
        }.get(self.mode, "NOVA")

        c.create_text(cx, cy - base_radius * 1.9, text=status_text, fill=color, font=("Helvetica", 16, "bold"))
        c.create_text(cx, cy + base_radius * 1.25, text=self.voice_status_var.get(), fill=Theme.muted, font=("Helvetica", 11))

        self.root.after(55, self._animate_orb)


    # NOVA_INTERFACE_OPENAI_KEY_SETUP_V1
    def _openai_key_status(self) -> dict[str, Any]:
        from tools.openai_config_tools import get_openai_key_status

        return get_openai_key_status()

    def _openai_key_ready(self) -> bool:
        try:
            status = self._openai_key_status()
        except Exception:
            return False

        return bool(status.get("openai_api_key_present"))

    def _mask_sensitive_text(self, text: str) -> str:
        try:
            from tools.openai_config_tools import mask_openai_secret_in_text

            return mask_openai_secret_in_text(text)
        except Exception:
            return str(text or "")

    def _show_openai_key_missing(self) -> None:
        self.voice_enabled = False
        self._set_mode("error", "Clé OpenAI manquante")
        self.voice_status_var.set("Clé OpenAI non configurée")
        self.goal_var.set("Colle ta clé OpenAI dans le champ texte")

        if self.openai_key_notice_shown:
            return

        self.openai_key_notice_shown = True
        self._append_result(
            "\n"
            "NOVA CONFIG > Aucune clé OpenAI enregistrée.\n"
            "NOVA CONFIG > Colle ta clé OpenAI dans le champ texte en bas, puis appuie sur Entrée.\n"
            "NOVA CONFIG > La clé sera enregistrée localement dans le fichier .env.\n"
            "NOVA CONFIG > Elle ne sera pas affichée en clair et ne doit jamais être commitée.\n"
        )

    def start_voice_or_configure_openai(self) -> None:
        if not self._openai_key_ready():
            self._show_openai_key_missing()
            return

        self.start_voice_always_on()

    def _handle_openai_key_setup_command(self, command: str) -> bool:
        try:
            from tools.openai_config_tools import (
                is_openai_key_setup_input,
                save_openai_key_from_ui,
            )

            if not is_openai_key_setup_input(command):
                return False

            status = save_openai_key_from_ui(command)
        except Exception as exc:
            self._append_result(
                "NOVA CONFIG > Impossible d'enregistrer la clé OpenAI : "
                + compact(str(exc), 800)
                + "\n"
            )
            self._set_mode("error", "Configuration OpenAI échouée")
            self.voice_status_var.set("Clé OpenAI non enregistrée")
            return True

        self.openai_key_notice_shown = False
        self._append_result(
            "NOVA CONFIG > Clé OpenAI enregistrée localement.\n"
            "NOVA CONFIG > Clé détectée : "
            + str(status.get("openai_api_key_masked", ""))
            + "\n"
            "NOVA CONFIG > Le mode vocal peut maintenant démarrer.\n"
        )

        if not status.get("env_git_ignored"):
            self._append_result(
                "NOVA CONFIG ATTENTION > Le fichier .env ne semble pas ignoré par Git. "
                "Ne fais jamais git add .env.\n"
            )

        self._set_mode("success", "Clé OpenAI enregistrée")
        self.voice_status_var.set("Clé OpenAI active")
        self.root.after(500, self.start_voice_always_on)
        return True

    def start_voice_always_on(self) -> None:
        if not self._openai_key_ready():
            self._show_openai_key_missing()
            return

        if self.voice_thread and self.voice_thread.is_alive():
            return

        self.voice_enabled = True
        self.last_voice_error = ""
        self.voice_thread = threading.Thread(target=self._voice_loop_worker, daemon=True)
        self.voice_thread.start()
        self._set_mode("listening", "Micro actif")
        self.voice_status_var.set("En attente du mot Nova")

    def _normalize_local_ui_command(self, command: str) -> str:
        text = str(command or "").lower().strip(" .,!?:;")
        text = " ".join(text.split())

        replacements = {
            "é": "e",
            "è": "e",
            "ê": "e",
            "à": "a",
            "â": "a",
            "ù": "u",
            "û": "u",
            "î": "i",
            "ï": "i",
            "ô": "o",
            "ç": "c",
        }

        for src, dst in replacements.items():
            text = text.replace(src, dst)

        return text

    def _is_voice_restart_command(self, command: str) -> bool:
        normalized = self._normalize_local_ui_command(command)

        restart_commands = {
            "mode vocal",
            "relance vocal",
            "relance le vocal",
            "relance mode vocal",
            "relance le mode vocal",
            "redemarre vocal",
            "redemarre le vocal",
            "redemarre mode vocal",
            "redemarre le mode vocal",
            "demarre vocal",
            "demarre le vocal",
            "demarre mode vocal",
            "demarre le mode vocal",
            "reactive vocal",
            "reactive le vocal",
            "reactive le mode vocal",
            "active vocal",
            "active le vocal",
            "active le mode vocal",
            "micro",
            "relance micro",
            "relance le micro",
            "demarre micro",
            "demarre le micro",
            "reactive micro",
            "reactive le micro",
            "python3 agent.py --voice",
            "agent.py --voice",
        }

        return normalized in restart_commands

    def _is_voice_stop_command(self, command: str) -> bool:
        normalized = self._normalize_local_ui_command(command)

        stop_commands = {
            "stop vocal",
            "stop le vocal",
            "arrete vocal",
            "arrete le vocal",
            "arrete mode vocal",
            "arrete le mode vocal",
            "coupe vocal",
            "coupe le vocal",
            "coupe mode vocal",
            "coupe le mode vocal",
            "stop micro",
            "arrete micro",
            "arrete le micro",
            "coupe micro",
            "coupe le micro",
        }

        return normalized in stop_commands

    def stop_voice_from_ui(self) -> None:
        self.voice_enabled = False
        self.voice_status_var.set("Boucle vocale arrêtée")
        self._set_mode("idle", "Vocal arrêté")
        self._append_result("NOVA > Arrêt du mode vocal demandé depuis l'interface.\n")

    def restart_voice_from_ui(self) -> None:
        if self.voice_thread and self.voice_thread.is_alive():
            if self.voice_enabled:
                self._set_mode("listening", "Micro actif")
                self.voice_status_var.set("En attente du mot Nova")
                self._append_result("NOVA > Le mode vocal est déjà actif.\n")
                return

            self._append_result("NOVA > Ancienne boucle vocale en cours d'arrêt. Relance en attente.\n")
            self.voice_status_var.set("Relance du mode vocal")
            self._set_mode("thinking", "Relance vocal")
            self.root.after(300, lambda: self._restart_voice_after_stop(0))
            return

        self.voice_thread = None
        self.voice_enabled = True
        self.start_voice_always_on()
        self._append_result("NOVA > Mode vocal relancé.\n")
        self._append_result("NOVA voix > Mode vocal relancé.\n")

    def _restart_voice_after_stop(self, attempt: int = 0) -> None:
        if self.voice_thread and self.voice_thread.is_alive():
            if attempt < 20:
                self.root.after(300, lambda: self._restart_voice_after_stop(attempt + 1))
                return

            self._append_result(
                "NOVA > Impossible de relancer maintenant : l'ancienne boucle vocale est encore active.\n"
            )
            self.voice_status_var.set("Ancienne boucle vocale encore active")
            self._set_mode("error", "Vocal non relancé")
            return

        self.voice_thread = None
        self.voice_enabled = True
        self.start_voice_always_on()
        self._append_result("NOVA > Mode vocal relancé.\n")
        self._append_result("NOVA voix > Mode vocal relancé.\n")

    def _voice_loop_worker(self) -> None:
        while self.voice_enabled:
            try:
                from tools.voice_tools import record_until_silence, transcribe_audio, speak
                from agent import process_voice_transcription

                self.events.put(("voice_state", {"mode": "listening", "status": "Micro actif · dis Nova"}))

                audio_path = record_until_silence()
                if not self.voice_enabled:
                    break

                self.events.put(("voice_state", {"mode": "thinking", "status": "Transcription"}))
                text = transcribe_audio(audio_path).strip()

                if not text:
                    self.events.put(("system", "NOVA > Transcription vide. Je reste en écoute.\n"))
                    time.sleep(0.4)
                    continue

                outcome = process_voice_transcription(
                    text,
                    "nova_command_center_v2 always_on_voice"
                )

                display_reply = str(outcome.get("display_reply", "") or "").strip()
                spoken_reply = str(outcome.get("spoken_reply", "") or "").strip()

                self.events.put(("voice_result", {
                    "heard": text,
                    "command": outcome.get("command", ""),
                    "result": display_reply or outcome.get("result") or "Commande vocale traitée.",
                    "raw_result": outcome.get("result"),
                    "spoken": spoken_reply,
                    "status": outcome.get("status"),
                }))

                if spoken_reply:
                    self.events.put(("voice_state", {"mode": "speaking", "status": "Réponse vocale"}))
                    try:
                        speak(spoken_reply)
                    except Exception as exc:
                        self.events.put(("system", f"NOVA voix > Réponse vocale non jouée : {exc}\n"))

                if outcome.get("status") == "exit_requested":
                    self.voice_enabled = False
                    self.events.put(("voice_state", {"mode": "idle", "status": "Boucle vocale arrêtée"}))
                    break

            except Exception as exc:
                message = str(exc)
                if message != self.last_voice_error:
                    self.last_voice_error = message
                    self.events.put(("error", "Erreur boucle vocale :\n" + traceback.format_exc()))
                time.sleep(2.0)

    def run_text_command(self) -> None:
        command = self.input_var.get().strip()

        if not command:
            return

        self.input_var.set("")
        display_command = self._mask_sensitive_text(command)
        self.goal_var.set(display_command)
        self._append_result(f"\nVous texte > {display_command}\n")

        if self._handle_openai_key_setup_command(command):
            return

        if self._is_voice_stop_command(command):
            self.stop_voice_from_ui()
            return

        if self._is_voice_restart_command(command):
            self.restart_voice_from_ui()
            return

        if not self._openai_key_ready():
            self._show_openai_key_missing()
            return

        self._set_mode("thinking", "Commande texte")

        if self.text_worker_busy:
            self._append_result("NOVA > Une commande texte est déjà en cours.\n")
            return

        self.text_worker_busy = True
        thread = threading.Thread(target=self._text_worker, args=(command,), daemon=True)
        thread.start()

    def _text_worker(self, command: str) -> None:
        try:
            from agent import process_voice_transcription

            voice_input = normalize_text_command_for_voice_pipeline(command)
            outcome = process_voice_transcription(
                voice_input,
                "nova_command_center_v2 text input"
            )

            display_reply = str(outcome.get("display_reply", "") or "").strip()
            spoken_reply = str(outcome.get("spoken_reply", "") or "").strip()

            self.events.put(("text_result", {
                "command": outcome.get("command", command),
                "result": display_reply or outcome.get("result") or "Commande texte traitée.",
                "raw_result": outcome.get("result"),
                "spoken": spoken_reply,
                "status": outcome.get("status"),
                "voice_input": voice_input,
            }))
        except Exception:
            self.events.put(("error", traceback.format_exc()))

    def _poll_events(self) -> None:
        try:
            while True:
                kind, value = self.events.get_nowait()

                if kind == "voice_state":
                    mode = value.get("mode", "idle") if isinstance(value, dict) else "idle"
                    status = value.get("status", "") if isinstance(value, dict) else ""
                    self._set_mode(mode, status or None)
                    self.voice_status_var.set(status or "Micro actif")

                elif kind == "voice_result":
                    heard = value.get("heard", "")
                    command = value.get("command", "")
                    result = value.get("result", "")
                    spoken = value.get("spoken", "")
                    status = value.get("status", "")

                    self._append_result(f"\nVous voix > {heard}\n")
                    if command:
                        self._append_result(f"Commande NOVA > {command}\n")
                    if status == "ignored_no_wake_word":
                        self._append_result("NOVA > Commande ignorée : mot de réveil Nova absent.\n")
                    else:
                        self._append_result("NOVA > " + compact(result, MAX_OUTPUT_CHARS) + "\n")
                    if spoken:
                        self._append_result("NOVA voix > " + compact(spoken, 500) + "\n")

                    self.goal_var.set(command or 'Dis "Nova" puis ta commande')
                    self.voice_status_var.set("En attente du mot Nova")
                    self._set_mode("success", "Micro actif")
                    self.root.after(900, lambda: self._set_mode("listening", "Micro actif"))

                elif kind == "text_result":
                    self.text_worker_busy = False
                    result = value.get("result", "")
                    spoken = value.get("spoken", "")

                    self._append_result("NOVA > " + compact(result, MAX_OUTPUT_CHARS) + "\n")
                    if spoken:
                        self._append_result("NOVA synthèse > " + compact(spoken, 500) + "\n")

                    self._set_mode("success", "Commande terminée")
                    self.root.after(900, lambda: self._set_mode("listening", "Micro actif"))

                elif kind == "system":
                    self._append_result(str(value))

                elif kind == "error":
                    self.text_worker_busy = False
                    self._append_result("\nNOVA UI ERREUR > " + str(value) + "\n")
                    self.voice_status_var.set("Erreur vocale")
                    self._set_mode("error", "Erreur")

        except queue.Empty:
            pass

        self.root.after(120, self._poll_events)

    def _on_close(self) -> None:
        self.voice_enabled = False
        self.root.destroy()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--smoke-test", action="store_true")
    args = parser.parse_args()

    if args.smoke_test:
        smoke_test()
        return

    if TK_IMPORT_ERROR is not None:
        raise RuntimeError(f"tkinter indisponible: {TK_IMPORT_ERROR}")

    root = tk.Tk()
    NovaUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
