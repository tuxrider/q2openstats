"""Схема SQLite и правила слияния двух источников (демка + console-лог).

Идея: демка — авторитет по содержимому матча (её сервер не перезаписывает),
лог — авторитет по абсолютному времени, режиму и идентичности (ник ↔ IP).
"""
from __future__ import annotations
import datetime
import hashlib
import hmac
import os
import re
import sqlite3

SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS player (
  id          INTEGER PRIMARY KEY,
  nick_main   TEXT NOT NULL UNIQUE,       -- нормализованный нижний ник
  nick_show   TEXT,                       -- как показывать
  first_ts    TEXT, last_ts TEXT,
  elo         REAL DEFAULT 1400, elo_n INTEGER DEFAULT 0,
  merged_into INTEGER REFERENCES player(id),
  note        TEXT
);

CREATE TABLE IF NOT EXISTS player_alias (
  nick        TEXT NOT NULL,
  player_id   INTEGER NOT NULL REFERENCES player(id),
  ip_hash     TEXT,                       -- HMAC(ip), сырых IP нет
  client_sig  TEXT,                       -- "q2pro r1504~924ff39 ... Win32 x86"
  first_ts    TEXT, last_ts TEXT, n INTEGER DEFAULT 1,
  PRIMARY KEY (nick, player_id)
);

CREATE TABLE IF NOT EXISTS name_change (
  nkey TEXT PRIMARY KEY,              -- hash(ts|old|new): force-перескан не дублирует
  ts TEXT, ip_hash TEXT, old_nick TEXT, new_nick TEXT, source TEXT
);
CREATE INDEX IF NOT EXISTS name_change_nick_ix ON name_change(old_nick, new_nick);

CREATE TABLE IF NOT EXISTS match (
  id          INTEGER PRIMARY KEY,
  key         TEXT NOT NULL UNIQUE,       -- YYYYMMDD-HHMMSS_map (общий ключ демки и лога)
  ts_start    TEXT, ts_end TEXT, duration_s INTEGER,
  server      TEXT, port INTEGER,
  map         TEXT, level_name TEXT, mode TEXT, timelimit_min INTEGER,
  status      TEXT, reason TEXT, overtime INTEGER DEFAULT 0,
  winner_nick TEXT, winner_id INTEGER REFERENCES player(id),
  score_a INTEGER, score_b INTEGER, frags INTEGER, suicides INTEGER,
  demo_name   TEXT, demo_url TEXT, demo_size INTEGER, demo_exists INTEGER DEFAULT 0,
  src_demo    INTEGER DEFAULT 0, src_log INTEGER DEFAULT 0,
  verify      TEXT                        -- ok | team-score | MISMATCH | no-winner-row
);
CREATE INDEX IF NOT EXISTS match_ts_ix ON match(ts_start DESC);

CREATE TABLE IF NOT EXISTS match_player (
  match_id  INTEGER NOT NULL REFERENCES match(id) ON DELETE CASCADE,
  player_id INTEGER NOT NULL REFERENCES player(id),
  nick_raw TEXT, team TEXT, is_captain INTEGER DEFAULT 0,
  kills INTEGER, deaths INTEGER, suicides INTEGER, teamkills INTEGER,
  telefrags INTEGER, dmg_dealt INTEGER, dmg_recv INTEGER, score INTEGER,
  weapons_rows INTEGER, src TEXT,
  PRIMARY KEY (match_id, player_id)
);

CREATE TABLE IF NOT EXISTS match_weapon (
  match_id INTEGER NOT NULL REFERENCES match(id) ON DELETE CASCADE,
  player_id INTEGER NOT NULL REFERENCES player(id),
  weapon TEXT NOT NULL,
  acc TEXT, kills TEXT, deaths TEXT, dealt TEXT, recvd TEXT, pick TEXT, miss TEXT,
  PRIMARY KEY (match_id, player_id, weapon)
);

CREATE TABLE IF NOT EXISTS frag (
  match_id INTEGER NOT NULL REFERENCES match(id) ON DELETE CASCADE,
  seq INTEGER NOT NULL, ts TEXT,
  victim_id INTEGER REFERENCES player(id), killer_id INTEGER REFERENCES player(id),
  victim_nick TEXT, killer_nick TEXT, weapon TEXT,
  is_suicide INTEGER DEFAULT 0, is_tk INTEGER DEFAULT 0, src TEXT,
  PRIMARY KEY (match_id, seq)
);

CREATE TABLE IF NOT EXISTS session_event (
  ekey TEXT PRIMARY KEY,              -- hash(ts|kind|nick|detail)
  ts TEXT, kind TEXT, nick TEXT, player_id INTEGER REFERENCES player(id),
  ip_hash TEXT, client_sig TEXT, detail TEXT, source TEXT
);
CREATE INDEX IF NOT EXISTS session_kind_ix ON session_event(kind, ts);

CREATE TABLE IF NOT EXISTS demo_file (
  path TEXT PRIMARY KEY, mtime INTEGER, size INTEGER, parsed_at TEXT, match_key TEXT
);

CREATE TABLE IF NOT EXISTS dirty (
  kind TEXT NOT NULL, k TEXT NOT NULL, marked_at TEXT,
  PRIMARY KEY (kind, k)
);

CREATE TABLE IF NOT EXISTS ingest_state (
  path TEXT PRIMARY KEY, inode INTEGER, offset INTEGER, last_ts TEXT, updated_at TEXT
);
"""

# колонки, которые лог имеет право перетирать
OVERWRITE = {"ts_end", "duration_s", "mode", "timelimit_min", "server", "port"}
STATUS_RANK = {"unknown": 0, "aborted": 1, "canceled": 2, "forfeit": 3, "finished": 4}
COLS = ["ts_start", "ts_end", "duration_s", "server", "port", "map", "level_name", "mode",
        "timelimit_min", "status", "reason", "overtime", "winner_nick", "winner_id",
        "score_a", "score_b", "frags", "suicides", "demo_name", "demo_url", "demo_size",
        "demo_exists", "verify"]

COLOR_RE = re.compile(r"[\^!][0-9a-zA-Z]")
WS_RE = re.compile(r"\s+")


def connect(cfg):
    os.makedirs(cfg.data_dir, exist_ok=True)
    con = sqlite3.connect(cfg.db_path, timeout=60)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con


def norm_nick(raw):
    """Снять цвета/мусор, схлопнуть пробелы. Пустое -> None."""
    if raw is None:
        return None
    s = "".join(ch if ord(ch) >= 32 else " " for ch in str(raw))
    s = COLOR_RE.sub("", s)
    s = WS_RE.sub(" ", s).strip(" .-_")
    return s[:20] or None


def _secret(cfg):
    p = cfg.secret_path
    if os.path.exists(p):
        with open(p, "rb") as f:
            return f.read().strip()
    key = os.urandom(32)
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    os.write(fd, key)
    os.close(fd)
    return key


def iphash(cfg, ip):
    """Стабильный, но необратимый след IP для склейки алиасов. В веб не попадает."""
    if not ip:
        return None
    return hmac.new(_secret(cfg), ip.encode(), hashlib.sha256).hexdigest()[:16]


def get_player(con, nick, *, create=True, ip_hash=None, sig=None, ts=None, raw=None):
    n = norm_nick(nick)
    if not n:
        return None
    cur = con.cursor()
    row = cur.execute("SELECT id FROM player WHERE nick_main=?", (n.lower(),)).fetchone()
    if row is None:
        if not create:
            return None
        cur.execute("INSERT INTO player(nick_main,nick_show,first_ts,last_ts) VALUES(?,?,?,?)",
                    (n.lower(), raw or n, ts, ts))
        pid = cur.lastrowid
    else:
        pid = row["id"]
        cur.execute("UPDATE player SET last_ts=COALESCE(?,last_ts), first_ts=COALESCE(first_ts,?),"
                    " nick_show=COALESCE(?,nick_show) WHERE id=?", (ts, ts, raw or n, pid))
    key = n.lower()
    if cur.execute("SELECT 1 FROM player_alias WHERE nick=? AND player_id=?", (key, pid)).fetchone():
        cur.execute("UPDATE player_alias SET n=n+1, last_ts=COALESCE(?,last_ts),"
                    " ip_hash=COALESCE(?,ip_hash), client_sig=COALESCE(?,client_sig)"
                    " WHERE nick=? AND player_id=?", (ts, ip_hash, sig, key, pid))
    else:
        cur.execute("INSERT INTO player_alias(nick,player_id,ip_hash,client_sig,first_ts,last_ts)"
                    " VALUES(?,?,?,?,?,?)", (key, pid, ip_hash, sig, ts, ts))
    return pid


def upsert_match(con, key, **f):
    """INSERT либо UPDATE: OVERWRITE-колонки затираем, остальные заполняем если NULL.
    status умеет только повышаться. Возвращает id строки."""
    if not key:
        return None
    cur = con.cursor()
    row = cur.execute("SELECT id FROM match WHERE key=?", (key,)).fetchone()
    if row is None:
        pairs = [("key", key)] + [(c, f[c]) for c in COLS if f.get(c) is not None]
        if f.get("src_demo"):
            pairs.append(("src_demo", 1))
        if f.get("src_log"):
            pairs.append(("src_log", 1))
        cur.execute("INSERT INTO match(%s) VALUES(%s)"
                    % (",".join(p[0] for p in pairs), ",".join("?" * len(pairs))),
                    [p[1] for p in pairs])
        return cur.lastrowid
    mid = row["id"]
    have = cur.execute(f"SELECT {','.join(COLS)} FROM match WHERE id=?", (mid,)).fetchone()
    upd, vals = [], []
    for c in COLS:
        if f.get(c) is None:
            continue
        if c == "status":
            if STATUS_RANK.get(have["status"], 0) > STATUS_RANK.get(f[c], 0):
                continue
        elif c not in OVERWRITE and have[c] is not None:
            continue
        upd.append(f"{c}=COALESCE(?,{c})")
        vals.append(f[c])
    if f.get("src_demo"):
        upd.append("src_demo=1")
    if f.get("src_log"):
        upd.append("src_log=1")
    if upd:
        cur.execute(f"UPDATE match SET {','.join(upd)} WHERE id=?", vals + [mid])
    return mid


def event_key(*parts):
    h = hashlib.sha1()
    h.update("|".join("" if p is None else str(p) for p in parts).encode("utf-8", "replace"))
    return h.hexdigest()[:24]


def mark_dirty(con, kind, key):
    con.execute("INSERT OR REPLACE INTO dirty(kind,k,marked_at) VALUES(?,?,?)",
                (kind, str(key), datetime.datetime.utcnow().isoformat(timespec="seconds")))


def take_dirty(con):
    out = {"match": set(), "player": set()}
    for r in con.execute("SELECT kind,k FROM dirty"):
        out.setdefault(r["kind"], set()).add(r["k"])
    return out


def clear_dirty(con):
    con.execute("DELETE FROM dirty")


def normalize_demo_urls(con, demo_base):
    """Само-залечивание: если поменялась база ссылок — обновить и пометить пересборку."""
    cur = con.cursor()
    bad = [r["key"] for r in cur.execute(
        "SELECT key FROM match WHERE demo_name IS NOT NULL "
        "AND (demo_url IS NULL OR demo_url != ? || demo_name)", (demo_base,)).fetchall()]
    if not bad:
        return 0
    qm = ",".join("?" * len(bad))
    cur.execute(f"UPDATE match SET demo_url = ? || demo_name WHERE key IN ({qm})", [demo_base] + bad)
    now = datetime.datetime.utcnow().isoformat(timespec="seconds")
    cur.executemany("INSERT OR REPLACE INTO dirty(kind,k,marked_at) VALUES('match',?,?)",
                    [(k, now) for k in bad])
    con.commit()
    return len(bad)


def stats(con):
    q = lambda s: con.execute(s).fetchone()[0]
    return {"matches": q("SELECT COUNT(*) FROM match"),
            "from_demos": q("SELECT COUNT(*) FROM match WHERE src_demo=1"),
            "from_logs": q("SELECT COUNT(*) FROM match WHERE src_log=1"),
            "usable": q("SELECT COUNT(*) FROM match WHERE status IN "
                        "('finished','forfeit','canceled','finished_no_winner')"),
            "match_players": q("SELECT COUNT(*) FROM match_player"),
            "weapons": q("SELECT COUNT(*) FROM match_weapon"),
            "frags": q("SELECT COUNT(*) FROM frag"),
            "frags_timed": q("SELECT COUNT(*) FROM frag WHERE ts IS NOT NULL"),
            "players": q("SELECT COUNT(*) FROM player"),
            "identity_events": q("SELECT COUNT(*) FROM session_event"),
            "name_changes": q("SELECT COUNT(*) FROM name_change")}
