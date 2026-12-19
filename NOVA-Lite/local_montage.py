"""Two explicit local clips. The model may only select the next unfinished step."""
import hashlib
import json
from pathlib import Path
import subprocess

LIMIT = 16 * 1024 * 1024
PROMPT = ("Video edit checkpoint: clip A already rendered and verified. "
          "Clip B pending, then join A and B. Never repeat A. "
          "Return only the next step identifier: B")


class Stop(Exception):
    pass


def binary(name):
    for directory in ("/opt/homebrew/bin", "/usr/local/bin"):
        path = Path(directory) / name
        if path.is_file():
            return str(path)
    raise Stop("FFmpeg et ffprobe sont requis sur ce Mac.")


def run(tool, *args):
    return subprocess.run([binary(tool), "-v", "error", *map(str, args)],
                          check=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          stdin=subprocess.DEVNULL, timeout=180).stdout


def probe(path):
    raw = run("ffprobe", "-protocol_whitelist", "file", "-f", "mov", "-show_streams",
              "-show_entries", "stream=codec_type,duration,width,height", "-of", "json", path)
    streams = json.loads(raw)["streams"]
    video = next((s for s in streams if s["codec_type"] == "video"), None)
    if not video or video["width"] * video["height"] > 4096 * 2160:
        raise Stop("Vidéo absente ou supérieure à 4K.")
    return float(video.get("duration", 0)), any(s["codec_type"] == "audio" for s in streams)


def encode(src, dest):
    duration, audio = probe(src)
    if not 0.1 <= duration <= 60:
        raise Stop("Chaque plan doit durer entre 0,1 et 60 secondes.")
    silence = [] if audio else ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
    run("ffmpeg", "-nostdin", "-n", "-xerror", "-protocol_whitelist", "file", "-f", "mov",
        "-i", src, *silence, "-map", "0:v:0", "-map", "0:a:0" if audio else "1:a:0",
        "-vf", "scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=25",
        "-c:v", "libx264", "-threads", "2", "-preset", "veryfast", "-pix_fmt", "yuv420p",
        "-af", "apad", "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2", "-t", duration, dest)
    actual, sound = probe(dest)
    if not sound or abs(actual - duration) > .09:
        raise Stop("Durée ou piste audio non confirmée.")
    return actual


def stamp(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return path.stat().st_mtime_ns, digest.hexdigest()


def assemble(inputs, edition, decide, progress, *, owner="local"):
    import shutil
    if __package__:
        from .video_resume import slot
    else:
        from video_resume import slot

    restart = inputs is None
    if not restart and len(inputs) != 2:
        raise Stop("Choisis exactement deux vidéos.")
    movies = Path.home() / "Movies"
    with slot(edition, owner, "edit", restart, Stop) as (root, state, save):
        if not restart:
            root.mkdir(mode=0o700)
        if root.is_symlink() or not root.is_dir():
            raise Stop("Dossier du montage indisponible.")
        try:
            if not restart:
                for tag, src in zip("AB", inputs):
                    if isinstance(src, bytes):
                        if not 0 < len(src) <= LIMIT:
                            raise Stop("Limite Lite : 16 Mio par vidéo.")
                        (root / (tag + ".mov")).write_bytes(src)
                    else:
                        if (src.is_symlink() or not src.is_file() or src.suffix.lower() not in
                                (".mp4", ".mov", ".m4v") or not 0 < src.stat().st_size <= 100_000_000):
                            raise Stop("Sélectionne deux MP4/MOV locaux de 100 Mo maximum chacun.")
                        (root / (tag + ".mov")).write_bytes(src.read_bytes())
                save(inputs=[stamp(root / (tag + ".mov"))[1] for tag in "AB"])
            dest = movies / ("NOVA-" + edition + "-" + state["job"]) / "Montage.mp4"
            if dest.parent.is_symlink() or dest.is_symlink():
                raise Stop("Destination du montage non valide.")
            if dest.exists():
                if state.get("final") != stamp(dest)[1]:
                    raise Stop("Export différent. Aucun écrasement.")
                probe(dest)
                completed = dest, "Export déjà vérifié · aucun doublon"
            else:
                completed = finish(root, state, save, dest, None if restart else decide, progress)
        except Exception:
            shutil.rmtree(root, ignore_errors=True)
            raise
        shutil.rmtree(root, ignore_errors=True)
        return completed


def finish(root, state, save, dest, decide, progress):
    import os
    import uuid

    def plan(tag):
        src = root / (tag + ".mov")
        output = root / (tag + "-encoded.mov")
        if src.is_symlink() or output.is_symlink():
            raise Stop("Fichier du montage non valide.")
        if tag in state:
            if state[tag] != list(stamp(output)):
                raise Stop("Plan modifié. Reprise refusée.")
            progress("Plan " + tag + " conservé · aucun réencodage")
            return probe(output)[0]
        if stamp(src)[1] != state["inputs"]["AB".index(tag)]:
            raise Stop("Source modifiée. Reprise refusée.")
        part = root / (uuid.uuid4().hex + ".mov")
        duration = encode(src, part)
        part.replace(output)
        save(**{tag: list(stamp(output))})
        return duration

    first = plan("A")
    saved = state["A"]
    progress("Plan A vérifié · " + saved[1][:10])
    if decide is None:
        # /montage already specified the exact sequence. Never replay a model request.
        label = "Montage local A puis B · sans appel au modèle"
    elif not state.get("confirmed"):
        answer, label = decide([dict(role="user", content=PROMPT)])
        if answer.strip().upper() not in ("B", "B."):
            raise Stop("Étape B non confirmée par le modèle. Aucun ordre exécuté.")
        save(confirmed=True)
    else:
        label = "Reprise locale · étape déjà confirmée"
    progress(label + " · reprise au plan B")
    second = plan("B")
    if any(state[tag] != list(stamp(root / (tag + "-encoded.mov"))) for tag in "AB"):
        raise Stop("Plan modifié. Assemblage refusé.")
    listing = root / (uuid.uuid4().hex + ".txt")
    listing.write_text("file A-encoded.mov\nfile B-encoded.mov\n")
    result = root / "Montage.mp4"
    if result.is_symlink():
        raise Stop("Export non valide.")
    if not state.get("final"):
        part = root / (uuid.uuid4().hex + ".mp4")
        run("ffmpeg", "-nostdin", "-n", "-xerror", "-protocol_whitelist", "file",
            "-f", "concat", "-safe", "1", "-i", listing, "-c:v", "copy", "-c:a", "aac",
            "-movflags", "+faststart", part)
        part.replace(result)
        run("ffmpeg", "-nostdin", "-xerror", "-i", result, "-f", "null", "-")
        save(final=stamp(result)[1])
    elif stamp(result)[1] != state["final"]:
        raise Stop("Export modifié. Reprise refusée.")
    duration, audio = probe(result)
    if not audio or abs(duration - first - second) > .15:
        raise Stop("Durée finale ou piste audio incorrecte.")
    dest.parent.mkdir(mode=0o700, exist_ok=True)
    os.link(result, dest)
    return dest, f"{label} · A conservé ({saved[1][:10]}) · B terminé · MP4 vérifié {duration:.2f} s"
