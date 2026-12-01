"""Запись разобранных источников в SQLite. Идемпотентно, инкрементально."""
from __future__ import annotations
import datetime
import os
import re
from . import db, mvd2, logparse


def ingest_demos(cfg, con, *, force=False, limit=0, verbose=True):
    cur = con.cursor()
    stats = {"ok": 0, "skip": 0, "err": 0, "nokey": 0}
    files = list(cfg.demos and os.listdir(cfg.demos) or [])
    files = [os.path.join(cfg.demos, f) for f in sorted(files)
             if f.endswith(".mvd2") or f.endswith(".mvd2.gz")]
    if limit:
        files = files[:limit]
    for path in files:
        st = os.stat(path)
        old = cur.execute("SELECT mtime,size FROM demo_file WHERE path=?", (path,)).fetchone()
        if old and not force and old["mtime"] == int(st.st_mtime) and old["size"] == st.st_size:
            stats["skip"] += 1
            continue
        try:
            d = mvd2.parse_demo(path, with_frags=True)
        except Exception as e:                      # битая/чужая демка не должна валить цикл
            stats["err"] += 1
            if verbose:
                print(f"  ! {os.path.basename(path)}: {type(e).__name__}: {e}")
            continue
        key = d.get("key")
        if not key:
            stats["nokey"] += 1
            continue
        res = d["result"]
        name = d["demo"]
        mid = db.upsert_match(
            con, key,
            ts_start=d.get("ts_start"), map=d.get("map_cs") or d.get("map_file"),
            level_name=d.get("level_name"), mode=d.get("mode"),
            status=res.get("status"), reason=res.get("reason"),
            overtime=int(res.get("overtime") or 0),
            winner_nick=db.norm_nick(res.get("winner")),
            score_a=res.get("score_a"), score_b=res.get("score_b"),
            frags=d.get("frags_total"), suicides=d.get("frags_suicides"),
            demo_name=name, demo_url=cfg.demo_base + name, demo_size=d.get("bytes_gz"),
            demo_exists=1, verify=d.get("verify"), server=cfg.server_name, port=cfg.server_port,
            src_demo=1)
        if res.get("winner") and res["winner"] not in ("Hometeam", "Visitors"):
            cur.execute("UPDATE match SET winner_id=? WHERE id=?",
                        (db.get_player(con, res["winner"], ts=d.get("ts_start")), mid))
        for p in d["players"]:
            pid = db.get_player(con, p["name"], ts=d.get("ts_start"), raw=p["name"])
            if pid is None:
                continue
            cur.execute(
                "INSERT INTO match_player(match_id,player_id,nick_raw,kills,deaths,suicides,"
                "teamkills,telefrags,dmg_dealt,dmg_recv,score,weapons_rows,src) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?, 'demo') ON CONFLICT(match_id,player_id) DO UPDATE SET "
                "kills=excluded.kills,deaths=excluded.deaths,suicides=excluded.suicides,"
                "teamkills=excluded.teamkills,telefrags=excluded.telefrags,"
                "dmg_dealt=excluded.dmg_dealt,dmg_recv=excluded.dmg_recv,score=excluded.score,"
                "weapons_rows=excluded.weapons_rows",
                (mid, pid, p["name"], p["kills"], p["deaths"], p["suicides"], p["teamkills"],
                 p["telefrags"], p["dmg_dealt"], p["dmg_recv"], p["score"], len(p["weapons"])))
            for wn, w in p["weapons"].items():
                cur.execute("INSERT OR REPLACE INTO match_weapon(match_id,player_id,weapon,acc,"
                            "kills,deaths,dealt,recvd,pick,miss) VALUES(?,?,?,?,?,?,?,?,?,?)",
                            (mid, pid, wn, w["acc"], w["kills"], w["deaths"], w["dealt"],
                             w["recvd"], w["pick"], w["miss"]))
        for i, f in enumerate(d.get("frag_log", [])):
            cur.execute("INSERT OR REPLACE INTO frag(match_id,seq,victim_id,killer_id,victim_nick,"
                        "killer_nick,weapon,is_suicide,src) VALUES(?,?,?,?,?,?,?,?, 'demo')",
                        (mid, i, db.get_player(con, f["victim"], ts=d.get("ts_start")),
                         db.get_player(con, f["killer"], ts=d.get("ts_start")) if f.get("killer") else None,
                         db.norm_nick(f["victim"]), db.norm_nick(f.get("killer")),
                         f.get("weapon"), int(f["suicide"])))
        cur.execute("INSERT OR REPLACE INTO demo_file(path,mtime,size,parsed_at,match_key) "
                    "VALUES(?,?,?,?,?)", (path, int(st.st_mtime), st.st_size,
                                          datetime.datetime.utcnow().isoformat(timespec="seconds"), key))
        db.mark_dirty(con, "match", key)
        stats["ok"] += 1
    con.commit()
    if verbose:
        print(f"  демки: {stats}")
    return stats


def index_keys(cfg):
    """key -> реальное имя файла. Нужно потому, что лог печатает имя демки с побитым
    первым байтом ('_ING__...' вместо 'PING__...')."""
    out = {}
    if not cfg.demos or not os.path.isdir(cfg.demos):
        return out
    for name in os.listdir(cfg.demos):
        m = mvd2.KEY_RE.search(name)
        if m:
            out[f"{m.group(1)}-{m.group(2)}_{m.group(3)}"] = name
    return out


def _dur(a, b):
    try:
        fmt = "%Y-%m-%d %H:%M:%S"
        return int((datetime.datetime.strptime(b, fmt) - datetime.datetime.strptime(a, fmt)
                    ).total_seconds())
    except Exception:
        return None


def ingest_log(cfg, con, path, *, demo_index=None, force=False, verbose=True):
    """Один console-лог -> БД. Возвращает сводку."""
    st = os.stat(path)
    cur = con.cursor()
    state = cur.execute("SELECT inode,offset FROM ingest_state WHERE path=?", (path,)).fetchone()
    off = 0
    why = "первый запуск"
    if state and not force:
        if state["inode"] != st.st_ino:
            why = "inode изменился (лог заменён) — полный перескан"
        elif state["offset"] > st.st_size:
            why = "файл урезан — полный перескан"
        else:
            off = state["offset"]
            why = "доводка хвоста"
    with open(path, "rb") as f:
        f.seek(off)
        chunk = f.read()
    end = off + len(chunk)
    if chunk and not chunk.endswith(b"\n"):
        end -= len(chunk) - (chunk.rfind(b"\n") + 1)
        chunk = chunk[:chunk.rfind(b"\n") + 1]
    matches, events = logparse.parse_log(chunk.decode("latin1", "replace"))
    idx = demo_index if demo_index is not None else index_keys(cfg)
    last_ts = None

    for rec in matches:
        key = rec.key or ("log" + rec.ts_start.replace("-", "").replace(":", "").replace(" ", ""))
        demo = idx.get(key)
        win = db.norm_nick(rec.winner)
        mid = db.upsert_match(
            con, key, ts_start=rec.ts_start, ts_end=rec.ts_end,
            duration_s=_dur(rec.ts_start, rec.ts_end) if rec.ts_end else None,
            mode=rec.mode, timelimit_min=rec.timelimit, status=rec.status, reason=rec.reason,
            overtime=rec.overtime, winner_nick=win, score_a=rec.score_a, score_b=rec.score_b,
            frags=len([f for f in rec.frags if not f["suicide"]]),
            suicides=sum(1 for f in rec.frags if f["suicide"]),
            demo_name=demo, demo_url=(cfg.demo_base + demo) if demo else None,
            demo_exists=1 if demo else None, server=cfg.server_name, port=cfg.server_port,
            src_log=1)
        by = {}
        for norm, (raw, nums, pos) in sorted(rec.stats.items(), key=lambda kv: kv[1][2]):
            pid = db.get_player(con, raw, ts=rec.ts_start, raw=raw)
            if pid is None or len(nums) < 7:
                continue
            by[pid] = int(nums[0]) - int(nums[2])
            cur.execute(
                "INSERT INTO match_player(match_id,player_id,nick_raw,team,is_captain,kills,deaths,"
                "suicides,teamkills,telefrags,dmg_dealt,dmg_recv,score,src) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,'log') ON CONFLICT(match_id,player_id) DO UPDATE SET "
                "kills=excluded.kills,deaths=excluded.deaths,suicides=excluded.suicides,"
                "teamkills=excluded.teamkills,telefrags=excluded.telefrags,"
                "dmg_dealt=excluded.dmg_dealt,dmg_recv=excluded.dmg_recv,score=excluded.score,"
                "team=COALESCE(match_player.team,excluded.team),is_captain=excluded.is_captain",
                (mid, pid, raw, rec.teams.get(norm), int(raw in rec.captains), int(nums[0]),
                 int(nums[1]), int(nums[2]), int(nums[3]), int(nums[4]), int(nums[5]), int(nums[6]),
                 int(nums[0]) - int(nums[2])))
        if win and by and rec.score_a is not None:
            if win.lower() in ("hometeam", "visitors"):
                ver = "team-score"
            else:
                wid = db.get_player(con, win, create=False)
                ver = "ok" if wid in by and by[wid] == rec.score_a else (
                    "no-winner-row" if wid not in by else "MISMATCH")
            cur.execute("UPDATE match SET verify=? WHERE id=?", (ver, mid))
        for i, f in enumerate(rec.frags):
            cur.execute("INSERT OR REPLACE INTO frag(match_id,seq,ts,victim_id,killer_id,victim_nick,"
                        "killer_nick,weapon,is_suicide,src) VALUES(?,?,?,?,?,?,?,?,?, 'log')",
                        (mid, i, f["ts"], db.get_player(con, f["victim"], ts=f["ts"]),
                         db.get_player(con, f["killer"], ts=f["ts"]) if f.get("killer") else None,
                         db.norm_nick(f["victim"]), db.norm_nick(f.get("killer")), f.get("weapon"),
                         int(f["suicide"])))
        db.mark_dirty(con, "match", key)
        last_ts = rec.ts_end or rec.ts_start

    for ev in events:
        h = db.iphash(cfg, ev.get("ip"))
        nick = db.norm_nick(ev["nick"])
        pid = None
        if ev["kind"] == "rename":
            newp = db.get_player(con, ev["new"], ts=ev["ts"], ip_hash=h, raw=ev["new"])
            pid = db.get_player(con, ev["nick"], ts=ev["ts"], ip_hash=h, raw=ev["nick"])
            old_n = (db.norm_nick(ev["nick"]) or "").lower()
            new_n = (db.norm_nick(ev["new"]) or "").lower()
            cur.execute("INSERT OR IGNORE INTO name_change(nkey,ts,ip_hash,old_nick,new_nick,source)"
                        " VALUES(?,?,?,?,?, 'log')",
                        (db.event_key(ev["ts"], "rename", old_n, new_n), ev["ts"], h,
                         old_n or None, new_n or None))
            db.mark_dirty(con, "player", pid)
        elif ev["kind"] == "chat":
            db.get_player(con, ev["nick"], ts=ev["ts"])
        else:
            pid = db.get_player(con, ev["nick"], ts=ev["ts"], ip_hash=h,
                                sig=ev.get("sig"), create=(ev["kind"] != "client"))
        if ev["kind"] != "chat":
            cur.execute("INSERT OR IGNORE INTO session_event"
                        "(ekey,ts,kind,nick,player_id,ip_hash,client_sig,detail,source)"
                        " VALUES(?,?,?,?,?,?,?,?,'log')",
                        (db.event_key(ev["ts"], ev["kind"], nick, ev.get("detail")),
                         ev["ts"], ev["kind"], nick, pid, h, ev.get("sig"), ev.get("detail")))
            if ev["kind"] in ("conn", "client"):
                db.mark_dirty(con, "player", pid)

    cur.execute("INSERT OR REPLACE INTO ingest_state(path,inode,offset,last_ts,updated_at) "
                "VALUES(?,?,?,?,?)", (path, st.st_ino, end, last_ts or ev_ts(events),
                                      datetime.datetime.utcnow().isoformat(timespec="seconds")))
    con.commit()
    summary = {"path": path, "mode": why, "bytes": len(chunk), "matches": len(matches),
               "events": len(events)}
    if verbose:
        print(f"  лог {os.path.basename(path)}: {summary['mode']}, "
              f"{summary['bytes']} Б, матчей {summary['matches']}, событий {summary['events']}")
    return summary


def ev_ts(events):
    return events[-1]["ts"] if events else None
