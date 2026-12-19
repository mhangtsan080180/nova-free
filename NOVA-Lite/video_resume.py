"""Local checkpoints for a single explicit task per edition, conversation and kind."""
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import time
import uuid


class Suspended(Exception):
    pass


def directory(edition, owner, kind):
    if edition not in ("Original", "Free", "Lite") or kind not in ("edit", "watch"):
        raise ValueError("Édition ou opération inconnue.")
    key = hashlib.sha256(str(owner).encode()).hexdigest()
    return Path.home() / "Movies" / f".nova-{edition}-{kind}-{key}"


def pending(edition, owner, kind):
    root = directory(edition, owner, kind)
    return not root.is_symlink() and (root / "job.json").is_file()


@contextmanager
def slot(edition, owner, kind, restart, error):
    root = directory(edition, owner, kind)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    if root.is_symlink() or root.stat().st_uid != os.getuid() or root.stat().st_mode & 0o077:
        raise error("Dossier de reprise non privé.")
    with os.fdopen(os.open(root / "lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600), "r+") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise error("Travail déjà actif. Aucun doublon.") from None
        record = root / "job.json"
        if (not restart and record.is_file() and not record.is_symlink()
                and record.stat().st_size <= 512000 and kind == "watch"):
            prior = json.loads(record.read_text())
            if prior.get("retain", float("inf")) <= time.time():
                record.unlink()
        if restart != record.exists():
            raise error("Reprise déjà traitée." if restart else "Travail en attente : rouvre la conversation.")
        state = {"job": uuid.uuid4().hex}
        if restart:
            if record.is_symlink() or record.stat().st_size > 512000:
                raise error("Reprise non valide.")
            state = json.loads(record.read_text())
            if not isinstance(state, dict) or not re.fullmatch("[a-f0-9]{32}", str(state.get("job"))):
                raise error("Identifiant de reprise non valide.")

        def save(**fields):
            state.update(fields)
            with tempfile.NamedTemporaryFile(mode="w", dir=root, delete=False) as out:
                json.dump(state, out)
                out.flush()
                os.fsync(out.fileno())
            os.replace(out.name, record)

        # A normal stop/error is terminal. Process termination leaves the last commit.
        try:
            yield root / state["job"], state, save
        except Suspended as exc:
            raise error(str(exc)) from None
        except Exception:
            record.unlink(missing_ok=True)
            raise
        else:
            record.unlink(missing_ok=True)


def forget(edition, owner):
    """Explicit local cancellation only; the same lock protects a running download."""
    with slot(edition, owner, "watch", True, ValueError):
        pass


def collect(watch, delivery, accounts, edition, owner, provider, notify, *,
            auto=False, cancelled=lambda: False, restart=False, begin=lambda: None):
    folder = Path.home() / "Movies" / ("NOVA-" + edition)
    with slot(edition, owner, "watch", restart, watch.TrackingError) as (_, state, save):
        if restart:
            provider = state["provider"]
            if provider not in delivery.HOSTS or folder.is_symlink():
                raise watch.TrackingError("Reprise non valide.")
            dest = folder / (provider + "-" + state["job"] + ".mp4")
            if dest.is_file() and not dest.is_symlink():
                return (dest, delivery.verify(dest), 0), "Déjà récupéré · "
            path = state.get("media")
            if path and provider in ("wan", "soulx"):
                if not 0 < state["retain"] - time.time() <= 86400:
                    raise watch.TrackingError("Lien de reprise expiré.")
                link = "https://" + delivery.HOSTS[provider] + path
                delivery.target(provider, link)
                notify("MP4 déjà identifié · récupération sans Chrome…")
            else:
                try:
                    link, _ = watch.follow(provider, delivery.HOSTS, notify, saved=state, cancelled=cancelled)
                except watch.BrowserPending as exc:
                    if (state.get("durable") or state.get("receipt")) and not cancelled() and state["retain"] > time.time():
                        raise Suspended(str(exc)) from None
                    raise
            prefix = "Suivi repris après redémarrage · "
        else:
            try:
                provider, link, resumed, notice = accounts.follow(
                    provider, notify, auto=auto, cancelled=cancelled, checkpoint=save)
            except watch.BrowserPending as exc:
                if (state.get("durable") or state.get("receipt")) and not cancelled():
                    raise Suspended(str(exc)) from None
                raise
            prefix = notice + ("Suivi rétabli · " if resumed else "Lien détecté · ")
        if cancelled():
            raise watch.TrackingError("Suivi arrêté.")
        if provider in ("wan", "soulx") and state.get("provider") == provider:
            _, path = delivery.target(provider, link)
            # Only a plain file path. Never store a stream session, query or cookie.
            if path.startswith("/gradio_api/file=") and not state.get("media"):
                save(media=path, retain=state.get("retain", state["expires"]))
        try:
            return delivery.recover(provider, link, folder, notify, job_id=state["job"], begin=begin), prefix
        except delivery.Offline as exc:
            if any(state.get(k) for k in ("media","durable","receipt")) and not cancelled() and state["retain"] > time.time():
                raise Suspended("Connexion interrompue · reprise conservée pour la prochaine ouverture.") from None
            raise
