"""The builder's database (SQLite, WAL): studio_data/builder/builder.db. Migrations run once each, in order; never edit
an old one, add a new one."""
import json
import sqlite3
import threading
import time

from builder import data_dir

STAGES = ("writing", "making", "checking", "ready", "held")
FINAL = ("posted", "failed", "rejected")

MIGRATIONS = ["""
    CREATE TABLE kv (key TEXT PRIMARY KEY, value TEXT);
    CREATE TABLE projects (id INTEGER PRIMARY KEY, name TEXT, status TEXT DEFAULT 'new', blueprint TEXT, concepts TEXT DEFAULT '[]',
        concept TEXT, sample_ok INTEGER DEFAULT 0, running TEXT DEFAULT 'stopped', learned TEXT DEFAULT '[]',
        not_ideas_before REAL DEFAULT 0, created REAL, updated REAL);
    CREATE TABLE refs (id INTEGER PRIMARY KEY, project_id INTEGER, path TEXT, link TEXT, details TEXT DEFAULT '{}',
        measured TEXT, blueprint TEXT, status TEXT, created REAL);
    CREATE TABLE tasks (id INTEGER PRIMARY KEY, project_id INTEGER, kind TEXT, target INTEGER, args TEXT DEFAULT '{}',
        status TEXT DEFAULT 'queued', attempts INTEGER DEFAULT 0, not_before REAL DEFAULT 0, owner TEXT, heartbeat REAL DEFAULT 0,
        note TEXT, error TEXT, created REAL, updated REAL);
    CREATE TABLE ideas (id INTEGER PRIMARY KEY, project_id INTEGER, title TEXT, hook TEXT, angle TEXT, category TEXT,
        why TEXT, status TEXT DEFAULT 'new', video_id INTEGER, created REAL);
    CREATE TABLE videos (id INTEGER PRIMARY KEY, project_id INTEGER, idea_id INTEGER, key TEXT UNIQUE, sample INTEGER DEFAULT 0,
        state TEXT, attempts INTEGER DEFAULT 0, not_before REAL DEFAULT 0, owner TEXT, heartbeat REAL DEFAULT 0, title TEXT,
        script TEXT, meta TEXT DEFAULT '{}', checks TEXT DEFAULT '[]', path TEXT, seconds REAL, views INTEGER, approved INTEGER DEFAULT 0,
        note TEXT, error TEXT, created REAL, updated REAL);
    CREATE TABLE log (id INTEGER PRIMARY KEY, t REAL, project_id INTEGER, level TEXT, msg TEXT, told INTEGER DEFAULT 0);
    CREATE INDEX videos_state ON videos(state);
    CREATE INDEX tasks_status ON tasks(status)
""", """
    CREATE TABLE drafts (id INTEGER PRIMARY KEY, project_id INTEGER, video_id INTEGER, made_by TEXT, script TEXT, notes TEXT DEFAULT '[]',
        scores TEXT, average REAL, created REAL);
    CREATE TABLE examples (id INTEGER PRIMARY KEY, project_id INTEGER, video_id INTEGER, kind TEXT, before TEXT, after TEXT, note TEXT,
        created REAL);
    CREATE INDEX drafts_video ON drafts(video_id)
""", """
    ALTER TABLE ideas ADD COLUMN rating REAL
""", """
    CREATE TABLE drawings (id INTEGER PRIMARY KEY, kind TEXT, name TEXT UNIQUE, look TEXT, state TEXT DEFAULT 'wanted', recipe TEXT, score REAL,
        notes TEXT DEFAULT '[]', redo TEXT, tries INTEGER DEFAULT 0, video_id INTEGER, created REAL, updated REAL)
""", """
    ALTER TABLE ideas ADD COLUMN needs TEXT
"""]

_conns = {}
_lock = threading.RLock()


def path():
    return data_dir() / "builder.db"


def conn():
    key = (threading.get_ident(), str(path()))
    c = _conns.get(key)
    if c is None:
        c = sqlite3.connect(str(path()), timeout=30, isolation_level=None)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        with _lock:
            c.execute("BEGIN IMMEDIATE")
            try:
                have = c.execute("PRAGMA user_version").fetchone()[0]
                for n, sql in enumerate(MIGRATIONS, start=1):
                    if n > have:
                        for stmt in filter(None, (s.strip() for s in sql.split(";"))):
                            c.execute(stmt)
                        c.execute(f"PRAGMA user_version={n}")
                c.execute("COMMIT")
            except Exception:
                c.execute("ROLLBACK")
                raise
        _conns[key] = c
    return c


def close_thread():
    c = _conns.pop((threading.get_ident(), str(path())), None)
    if c is not None:
        c.close()


def reset_connections():
    for c in list(_conns.values()):
        try:
            c.close()
        except Exception:
            pass
    _conns.clear()


class transaction:
    """BEGIN IMMEDIATE, so two workers can't claim the same job."""
    def __enter__(self):
        _lock.acquire()
        try:
            conn().execute("BEGIN IMMEDIATE")
        except Exception:
            _lock.release()
            raise
        return conn()

    def __exit__(self, kind, value, tb):
        try:
            conn().execute("COMMIT" if kind is None else "ROLLBACK")
        finally:
            _lock.release()
        return False


def q(sql, *a):
    return [dict(r) for r in conn().execute(sql, a).fetchall()]


def one(sql, *a):
    r = conn().execute(sql, a).fetchone()
    return dict(r) if r else None


def run(sql, *a):
    return conn().execute(sql, a).rowcount


def insert(table, **cols):
    now = time.time()
    cols.setdefault("created", now)
    names = [r[1] for r in conn().execute(f"PRAGMA table_info({table})")]
    if "updated" in names:
        cols.setdefault("updated", now)
    cols = {k: _enc(v) for k, v in cols.items() if k in names}
    return conn().execute(f"INSERT INTO {table}({','.join(cols)}) VALUES({','.join('?' * len(cols))})",
                          tuple(cols.values())).lastrowid


def _enc(v):
    return json.dumps(v) if isinstance(v, (dict, list)) else v


def update(table, row_id, **cols):
    if table in ("projects", "tasks", "videos", "drawings"):
        cols["updated"] = time.time()
    return run(f"UPDATE {table} SET {', '.join(f'{k}=?' for k in cols)} WHERE id=?", *map(_enc, cols.values()), row_id)


def loads(text, default=None):
    try:
        return json.loads(text) if text else default
    except (TypeError, ValueError):
        return default


def project(pid):
    p = one("SELECT * FROM projects WHERE id=?", pid)
    if p:
        for k, d in (("blueprint", None), ("concepts", []), ("concept", None), ("learned", [])):
            p[k] = loads(p[k], d)
    return p


def video(vid):
    v = one("SELECT * FROM videos WHERE id=?", vid)
    if v:
        for k, d in (("script", None), ("meta", {}), ("checks", [])):
            v[k] = loads(v[k], d)
    return v


def merge_meta(vid, **fields):
    m = dict(video(vid)["meta"], **fields)
    update("videos", vid, meta=m)
    return m


def get(key, default=None):
    r = one("SELECT value FROM kv WHERE key=?", key)
    return loads(r["value"], default) if r else default


def put(key, value):
    run("INSERT OR REPLACE INTO kv(key, value) VALUES(?,?)", key, json.dumps(value))


def log(msg, project_id=None, level="info"):
    """One line in the page's activity list and jarvis.log. Tokens are always removed."""
    from studio import guard
    msg = guard.redact(str(msg))[:600]
    conn().execute("INSERT INTO log(t, project_id, level, msg, told) VALUES(?,?,?,?,?)",
                   (time.time(), project_id, level, msg, 0 if level in ("tell", "error") else 1))
    try:
        print(f"(channel builder: {msg})", flush=True)
    except Exception:
        pass
