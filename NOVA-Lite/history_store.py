"""Local and paged NOVA Lite transcript storage. No provider credentials or files."""
import os
import re
import sqlite3
import stat
from contextlib import closing
from local_key import LocalKey

PAGE = 20
PROVIDERS = {"FreeLLMAPI", "OmniRoute", "OpenAI", "Ollama"}
REACTIONS = {"", "👍", "❤️", "😂", "🎉", "🤔", "👎"}


def clean(value, cap):
    if not isinstance(value, str) or len(value.encode("utf-8")) > cap:
        raise ValueError()
    return re.sub(r"(?i)\b(?:sk-|fm_|freellmapi-|hf_|ghp_)[\w.-]{8,}", "[masqué]", value)


def integer(value, *, optional=False):
    if optional and value is None:
        return None
    if type(value) is not int or not 1 <= value < 2**53:
        raise ValueError()
    return value


def connect():
    store = LocalKey("FreeLLMAPI")
    store.check()
    path = store.path.parent / "discussions.sqlite"
    fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                or info.st_nlink != 1 or stat.S_IMODE(info.st_mode)!=0o600):
            raise PermissionError()
    finally:
        os.close(fd)
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.executescript("""
      PRAGMA foreign_keys=ON;
      CREATE TABLE IF NOT EXISTS chats(
        id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, provider TEXT NOT NULL,
        pinned INTEGER NOT NULL DEFAULT 0, archived INTEGER NOT NULL DEFAULT 0);
      CREATE TABLE IF NOT EXISTS messages(
        id INTEGER PRIMARY KEY AUTOINCREMENT, chat INTEGER NOT NULL REFERENCES chats ON DELETE CASCADE,
        role TEXT NOT NULL, body TEXT NOT NULL, origin TEXT NOT NULL DEFAULT '',
        model TEXT NOT NULL DEFAULT '', reaction TEXT NOT NULL DEFAULT '');
      CREATE INDEX IF NOT EXISTS by_chat ON messages(chat,id);
    """)
    # Additive migration: the existing chat/messages tables and their contents are retained.
    try:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS projects(
            id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL COLLATE NOCASE UNIQUE)""")
        if "project_id" not in {row["name"] for row in db.execute("PRAGMA table_info(chats)")}:
            db.execute("ALTER TABLE chats ADD COLUMN project_id INTEGER REFERENCES projects(id) ON DELETE SET NULL")
        db.execute("CREATE INDEX IF NOT EXISTS by_project ON chats(project_id,archived,id)")
        db.commit()
    except Exception:
        db.close()
        raise
    return db


def project_id(db, value):
    ident = integer(value, optional=True)
    if ident is not None and not db.execute("SELECT id FROM projects WHERE id=?", (ident,)).fetchone():
        raise ValueError()
    return ident


def handle(data):
    if not isinstance(data, dict):
        raise ValueError()
    action = data.get("action")
    with closing(connect()) as db, db:
        if action == "projectList":
            rows = db.execute("SELECT id,title FROM projects ORDER BY title,id").fetchall()
            return dict(projects=[dict(row) for row in rows])
        if action == "projectCreate":
            title = " ".join(clean(data.get("title"), 240).split())
            if not title or len(title) > 80:
                raise ValueError()
            if db.execute("SELECT COUNT(*) FROM projects").fetchone()[0] >= 100:
                raise ValueError()
            try:
                ident = db.execute("INSERT INTO projects(title) VALUES(?)", (title,)).lastrowid
            except sqlite3.IntegrityError as exc:
                raise ValueError() from exc
            return dict(project=dict(id=ident, title=title))
        if action == "projectDelete":
            if data.get("confirmed") is not True:
                raise ValueError()
            # Lock before checking the scope; do not interleave with appends or moves.
            db.execute("BEGIN IMMEDIATE")
            ident = project_id(db, data.get("project"))
            if ident is None:
                raise ValueError()
            deleted = [row["id"] for row in db.execute(
                "SELECT id FROM chats WHERE project_id=?", (ident,))]
            # Includes archived chats. The messages foreign key cascades.
            db.execute("DELETE FROM chats WHERE project_id=?", (ident,))
            db.execute("DELETE FROM projects WHERE id=?", (ident,))
            return dict(ok=True, deleted=deleted)
        if action == "list":
            before = integer(data.get("before"),optional=True)
            archived = int(data.get("archived") is True)
            # Sort by ID for cursor stability; the client separates the pins.
            sql = "SELECT * FROM chats WHERE archived=?"
            args = (archived,)
            if "project" in data and data["project"] != "all":
                ident = project_id(db, data["project"])
                sql += " AND project_id IS ?"
                args += (ident,)
            if before is not None:
                sql += " AND id < ?"
                args += (before,)
            rows = db.execute(sql+" ORDER BY id DESC LIMIT 51",args).fetchall()
            return dict(chats=[dict(r) for r in rows[:50]],before=rows[49]["id"] if len(rows)>50 else None)
        chat = integer(data.get("chat"),optional=action=="append")
        if chat is not None and not db.execute("SELECT id FROM chats WHERE id=?", (chat,)).fetchone():
            raise ValueError()
        if action == "projectMove":
            ident = project_id(db, data.get("project"))
            db.execute("UPDATE chats SET project_id=? WHERE id=?", (ident, chat))
            return dict(ok=True, project=ident)
        if action == "page":
            before = integer(data.get("before"),optional=True)
            sql = "SELECT id,role,body,origin,model,reaction FROM messages WHERE chat=?"
            args = (chat,)
            if before is not None:
                sql += " AND id < ?"
                args += (before,)
            rows = db.execute(sql+" ORDER BY id DESC LIMIT ?",args+(PAGE+1,)).fetchall()
            return dict(messages=[dict(r) for r in reversed(rows[:PAGE])],
                        before=rows[PAGE-1]["id"] if len(rows)>PAGE else None)
        if action == "append":
            role = data.get("role")
            if role not in ("user","assistant"):
                raise ValueError()
            body = clean(data.get("body"),114000)
            # Match configured opaque keys too, without storing or returning them.
            for provider in ("FreeLLMAPI","OmniRoute","OpenAI"):
                key = LocalKey(provider).read()
                if key:
                    body = body.replace(key,"[masqué]")
            if not body.strip():
                raise ValueError()
            if chat is None:
                provider = data.get("provider")
                if role != "user" or provider not in PROVIDERS:
                    raise ValueError()
                title = " ".join(body.split())[:55] or "Discussion"
                project = project_id(db, data.get("project"))
                chat = db.execute("INSERT INTO chats(title,provider,project_id) VALUES(?,?,?)",
                                  (title,provider,project)).lastrowid
            def safe_id(key):
                v = data.get(key,"")
                if not isinstance(v,str) or not re.fullmatch(r"[a-zA-Z0-9._:/@+ -]{0,150}",v):
                    return ""
                return clean(v,150)
            mid = db.execute("INSERT INTO messages(chat,role,body,origin,model) VALUES(?,?,?,?,?)",
                             (chat,role,body,safe_id("origin"),safe_id("model"))).lastrowid
            return dict(chat=chat,id=mid)
        if action == "react":
            msg = integer(data.get("message"))
            emoji = data.get("emoji")
            if not isinstance(emoji,str) or emoji not in REACTIONS:
                raise ValueError()
            cur = db.execute("UPDATE messages SET reaction=? WHERE id=? AND chat=? AND role='assistant'",
                             (emoji,msg,chat))
            if cur.rowcount != 1:
                raise ValueError()
            return dict(ok=True)
        if action in ("pin","archive"):
            column = "pinned" if action=="pin" else "archived"
            db.execute(f"UPDATE chats SET {column}=? WHERE id=?", (int(data.get("enabled") is True),chat))
        elif action == "delete":
            db.execute("DELETE FROM chats WHERE id=?",(chat,))
        else:
            raise ValueError()
        return dict(ok=True)
