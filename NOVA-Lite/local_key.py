"""Private, per-variant FreeLLMAPI storage. Never part of the workspace."""
import os
import stat
import tempfile
from pathlib import Path


class LocalKey:
    def __init__(self, provider):
        if provider not in ("FreeLLMAPI", "OmniRoute", "OpenAI"):
            raise ValueError()
        self.path = Path.home() / "Library/Application Support/NOVA-Lite-Private" / (provider + ".key")

    def check(self):
        directory = self.path.parent
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        info = directory.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise PermissionError()

    def read(self):
        if not self.path.parent.exists():
            return ""
        self.check()
        try:
            fd = os.open(self.path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        except FileNotFoundError:
            return ""
        with os.fdopen(fd, "rb") as f:
            info = os.fstat(fd)
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                    or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) != 0o600):
                raise PermissionError()
            return f.read(513).decode("ascii")

    def save(self, value):
        import re
        from openai_chat import valid
        if self.path.name == "OpenAI.key":
            if not valid(value):
                raise ValueError()
        elif not re.fullmatch(r"[!-~]{1,512}", value) or value.startswith(("fm_", "sk-proj-")):
            raise ValueError()
        self.check()
        fd, tmp = tempfile.mkstemp(dir=self.path.parent)
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(value.encode("ascii"))
            os.replace(tmp, self.path)
        finally:
            Path(tmp).unlink(missing_ok=True)

    def forget(self):
        self.check()
        self.path.unlink(missing_ok=True)

