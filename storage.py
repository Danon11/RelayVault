import os, re, sqlite3
from pathlib import Path
DB = Path(os.getenv("RELAY_DB", Path.home() / ".relayvault" / "memory.sqlite3"))
SECRET = re.compile(r"user_[A-Za-z0-9_-]{32,}|oc_sk_|-----BEGIN .*PRIVATE KEY|(?:password|api[_-]?key|token|secret)\s*[:=]|bearer\s+\S+|(?:ghp_|github_pat_|sk-)[\w-]{10,}", re.I)


def connect(path=None):
    DB = path or globals()["DB"]
    DB.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB, timeout=15)
    db.row_factory = sqlite3.Row
    db.executescript("""
        CREATE TABLE IF NOT EXISTS notes(
            id INTEGER PRIMARY KEY AUTOINCREMENT, project TEXT, source TEXT,
            created TEXT DEFAULT CURRENT_TIMESTAMP, body TEXT, share INTEGER);
        CREATE INDEX IF NOT EXISTS timeline ON notes(project,id);
        CREATE VIRTUAL TABLE IF NOT EXISTS words USING fts5(body);
        CREATE TRIGGER IF NOT EXISTS added AFTER INSERT ON notes BEGIN
            INSERT INTO words(rowid,body) VALUES(new.id,new.body);
        END;
        CREATE TRIGGER IF NOT EXISTS removed AFTER DELETE ON notes BEGIN
            DELETE FROM words WHERE rowid=old.id;
        END;
    """)
    return db


def scope(project):
    name = project.strip().casefold()
    if not name or len(name) > 1024 or SECRET.search(name):
        raise ValueError("Use a short project name without secrets.")
    return name
