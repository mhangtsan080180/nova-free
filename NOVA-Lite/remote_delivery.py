"""Read-only delivery of an existing result. No cookies, redirects or generation calls."""
import http.client
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time
from urllib.parse import urlsplit

HOSTS = {
    "wan": "zerogpu-aoti-wan2-2-fp8da-aoti-faster.hf.space",
    "raccord": "multimodalart-wan-2-2-first-last-frame.hf.space",
    "soulx": "soul-ailab-soulx-flashhead.hf.space",
    "kling": "cdn.higgsfield.ai",
}
LIMIT = 50_000_000


class Stop(ValueError):
    pass


class Offline(Stop):
    pass


def target(provider, link):
    denied = Stop("Lien direct MP4 non reconnu pour ce fournisseur. Aucun envoi.")
    if not isinstance(link, str) or not re.fullmatch(r"[!-~]{1,4096}", link):
        raise denied
    try:
        u = urlsplit(link)
    except ValueError:
        raise denied from None
    # Assets publishes some Kling previews from this one distribution.
    # No generic CloudFront URLs, signed query, fragments or redirects.
    if (provider == "kling" and u.scheme == "https"
            and u.netloc == "d8j0ntlcm91z4.cloudfront.net" and not u.query and not u.fragment
            and re.fullmatch(r"/user_[A-Za-z0-9]{10,64}/hf_[0-9]{8}_[0-9]{6}_[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\.mp4", u.path)):
        return u.netloc, u.path
    if (provider not in HOSTS or u.scheme != "https" or u.netloc != HOSTS[provider]
            or u.fragment or ".." in u.path or "\\" in link):
        raise denied
    if provider == "kling":
        if re.fullmatch(r"/[a-zA-Z0-9._/-]+\.mp4", u.path):
            return u.netloc, u.path + ("?" + u.query if u.query else "")
    elif not u.query and (re.fullmatch(r"/gradio_api/file=/tmp/gradio/[\w-]+/[\w.-]+\.mp4", u.path)
            or provider == "soulx" and re.fullmatch(r"/gradio_api/stream/[\w-]{6,40}/\d{1,30}/20/playlist-file", u.path)):
        return u.netloc, u.path
    raise denied


def verify(path):
    probe = shutil.which("ffprobe") or "/usr/local/bin/ffprobe"
    try:
        raw = subprocess.run([probe, "-v", "error", "-protocol_whitelist", "file",
                              "-f", "mov", "-show_entries", "stream=codec_type,duration",
                              "-of", "json", str(path)], capture_output=True, timeout=12, check=True)
        streams = json.loads(raw.stdout)["streams"]
        if any(s["codec_type"] == "video" and float(s.get("duration", 0)) > 0 for s in streams):
            return any(s["codec_type"] == "audio" for s in streams)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        pass
    raise Stop("MP4 non vérifiable. Vérifie le fichier et la présence de ffprobe.")


def recover(provider, link, folder, notify=lambda line: None, *, job_id=None, begin=lambda: None):
    if job_id is not None and not re.fullmatch("[a-f0-9]{32}", job_id):
        raise Stop("Identifiant de récupération invalide.")
    host, path = target(provider, link)
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    if folder.is_symlink():
        raise Stop("Dossier d’export non valide.")
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        part = Path(tmp) / "video.part"
        tag = None
        deadline = time.monotonic() + 135
        with part.open("wb") as out:
            for attempt, delay in enumerate((0, 1, 3, 6, 12, 20)):
                if delay:
                    notify(f"Connexion interrompue · reprise {attempt}/5 · {out.tell()} octets reçus")
                    time.sleep(delay)
                if time.monotonic() >= deadline:
                    break
                if attempt == 0:
                    begin()  # dernier point d'arrêt : lève Stop si le suivi a été arrêté avant le transfert
                conn = http.client.HTTPSConnection(host, timeout=12)
                try:
                    start = out.tell()
                    headers = {"Range": f"bytes={start}-", "If-Range": tag} if start and tag else {}
                    conn.request("GET", path, headers=headers)
                    r = conn.getresponse()
                    if r.status in (408, 502, 503, 504):
                        continue
                    etag = r.getheader("ETag")
                    if r.status == 206:
                        match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", r.getheader("Content-Range", ""))
                        if not headers or etag != tag or not match or int(match[1]) != start or int(match[2])+1 != int(match[3]):
                            raise Stop("Le fragment ne correspond pas au rendu.")
                        total = int(match[3])
                    elif r.status == 200:
                        if start and tag and etag and tag != etag:
                            raise Stop("Le rendu a changé. Reprise interrompue.")
                        out.seek(0)
                        out.truncate()
                        tag = etag if etag and re.fullmatch(r'"[!-~]{1,256}"', etag) else None
                        size = r.getheader("Content-Length", "")
                        total = int(size) if size.isdigit() else None
                        if total is None and not r.chunked:
                            raise Stop("Taille du transfert non vérifiable.")
                    else:
                        raise Stop(f"HTTP {r.status} · vérifie le lien et le rendu. Aucun nouvel envoi.")
                    if total is not None and not 0 < total <= LIMIT:
                        raise Stop("Taille non autorisée (50 Mo maximum).")
                    while True:
                        if time.monotonic() >= deadline:
                            raise Stop("Délai de réception dépassé.")
                        block = r.read1(65536)
                        if not block:
                            break
                        if out.tell()+len(block) > LIMIT:
                            raise Stop("MP4 trop volumineux.")
                        out.write(block)
                    if total is None or total == out.tell():
                        out.flush()
                        audio = verify(part)
                        dest = folder / f"{provider}-{job_id or os.urandom(8).hex()}.mp4"
                        os.link(part, dest)
                        return dest, audio, attempt
                except (ConnectionError, TimeoutError, http.client.HTTPException):
                    pass
                except OSError as exc:
                    import errno
                    import socket
                    if not isinstance(exc, socket.gaierror) and exc.errno not in (errno.ENETDOWN, errno.ENETUNREACH, errno.EHOSTUNREACH):
                        raise
                finally:
                    conn.close()
    raise Offline("Connexion indisponible. Vérifie le rendu existant, aucun nouvel envoi.")


def report(result):
    path, audio, attempts = result
    return (f"{path.name.split('-')[0].upper()} · MP4 vérifié · "
            f"{'piste audio présente' if audio else 'sans piste audio'} · "
            f"{attempts} reprise(s) · aucune génération lancée\nFilms/{path.parent.name}/{path.name}")
