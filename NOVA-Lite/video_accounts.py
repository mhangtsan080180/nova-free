"""Session-only video routes. No cookies, passwords, uploads or resubmission."""
import re
import secrets
import time
from threading import RLock

LABELS = {"wan":"Hugging Face · Wan", "kling":"Higgsfield · Kling",
          "soulx":"Hugging Face · SoulX", "raccord":"Hugging Face · Raccord"}
OTHER = {"wan":"kling", "kling":"wan"}


class ChooseSession(ValueError):
    def __init__(self, provider, choices, ticket):
        super().__init__("Quota atteint · " + LABELS[provider])
        self.options = dict(provider=provider, choices=choices, ticket=ticket)


class Accounts:
    def __init__(self, watch, hosts):
        self.watch, self.hosts = watch, hosts
        self.tabs = {}
        self.selected = {}
        self.backup = {}
        self.lock = RLock()
        self.pending = {}

    def confirm(self, provider, ticket, alias):
        with self.lock:
            request = self.pending.pop(provider, None)
            if not request or not ticket or request[0] != ticket or time.monotonic() > request[1]:
                raise ValueError("Choix expiré. Relance le suivi.")
            if not alias:
                return "Suivi arrêté. Aucun changement de session."
            tab = request[2].get(alias)
            if not tab or self.tabs.get((provider, alias)) != tab:
                raise ValueError("Association modifiée. Vérifie les comptes vidéo.")
            sample = self.watch.chrome(*self.watch.config(provider, self.hosts),
                                       target=tab, tab_only=True, focus=True)
            if not sample or sample[0] != tab:
                raise ValueError("Onglet introuvable. Vérifie la session dans Chrome.")
            self.selected[provider] = alias
            return f"Onglet {alias} activé. Vérifie ton identité dans Chrome. Aucun rendu lancé."

    def update(self, action, provider, alias=""):
        if provider not in LABELS or not isinstance(alias, str):
            raise ValueError("Source inconnue.")
        alias = alias.strip()
        key = (provider, alias)
        with self.lock:
            if action == "bind":
                if not re.fullmatch(r"[\w -]{1,28}", alias) or key in self.tabs:
                    raise ValueError("Choisis un alias inédit de 1 à 28 caractères.")
                sample = self.watch.chrome(*self.watch.config(provider,self.hosts),tab_only=True)
                if not sample:
                    raise ValueError("Ouvre la page du générateur dans la fenêtre Chrome au premier plan.")
                if sample[0] in self.tabs.values():
                    raise ValueError("Onglet déjà associé.")
                self.tabs[key] = sample[0]
                self.selected[provider] = alias
            elif action == "forget":
                self.tabs.pop(key,None)
                if self.selected.get(provider) == alias:
                    self.selected.pop(provider,None)
                for src in list(self.backup):
                    if OTHER[src] == provider and self.backup[src] == alias:
                        self.backup.pop(src)
            elif action in ("select","backup"):
                dest = provider if action == "select" else OTHER.get(provider)
                if not dest or (alias and (dest,alias) not in self.tabs):
                    raise ValueError("Compte de session indisponible.")
                table = self.selected if action == "select" else self.backup
                if alias:
                    table[provider] = alias
                else:
                    table.pop(provider,None)
            elif action != "list":
                raise ValueError("Action inconnue.")
            if action != "list":
                self.pending.pop(provider, None)
            return dict(names=[a for p,a in self.tabs if p==provider],
                        choices=[a for p,a in self.tabs if p==OTHER.get(provider)],
                        selected=self.selected.get(provider,""),backup=self.backup.get(provider,""),
                        other=LABELS.get(OTHER.get(provider),""))

    def follow(self, provider, notify, **kw):
        with self.lock:
            primary = self.selected.get(provider)
            self.pending.pop(provider, None)
            first = self.tabs.get((provider,primary))
            dest = OTHER.get(provider)
            alias = self.backup.get(provider)
            second = self.tabs.get((dest,alias))
        try:
            link, resumed = self.watch.follow(provider,self.hosts,notify,bound=first,**kw)
            return provider,link,resumed,""
        except self.watch.Quota:
            with self.lock:
                if self.selected.get(provider) != primary or kw.get("cancelled", lambda: False)():
                    raise self.watch.TrackingError("Suivi interrompu. Aucun envoi.") from None
                choices = {a:t for (p,a),t in self.tabs.items() if p == provider and t != first}
                if first and choices:
                    ticket = secrets.token_urlsafe(16)
                    self.pending[provider] = (ticket, time.monotonic()+120, choices)
                    raise ChooseSession(provider, list(choices), ticket) from None
            if not (first and second):
                raise self.watch.TrackingError("Quota épuisé · aucun secours associé. Aucun envoi.") from None
        notice = f"Quota {LABELS[provider]} · suivi → {LABELS[dest]} ({alias}) · aucun envoi. "
        notify(notice)
        try:
            link,resumed = self.watch.follow(dest,self.hosts,notify,bound=second,**kw)
        except self.watch.TrackingError as exc:
            if isinstance(exc, getattr(self.watch, "BrowserPending", ())):
                raise
            raise self.watch.TrackingError(notice+str(exc)) from None
        return dest,link,resumed,notice
