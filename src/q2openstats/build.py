"""SQLite -> статические JSON (api/) для SPA. Никакого веб-демона не нужно.

Слои: summary.json (витрина) · matches.json (всё) · monthly/<мес>.json (ленивая загрузка)
     · match/<key>.json (карточка) · players.json (лестница) · player/<slug>.json (профиль).
Запись идемпотентна: файл меняется только если контент отличается (steady state = 0 байт).
"""
from __future__ import annotations
import collections
import datetime
import json
import os
import re
import time

from . import db as _db

_DIRS = set()
_IO = [0, 0, 0]          # записано, пропущено, байт


def slug(n):
    return re.sub(r"[^a-z0-9]+", "-", str(n or "").lower()).strip("-") or "x"


class Writer:
    def __init__(self, api):
        self.api = api

    def __call__(self, rel, obj):
        full = os.path.join(self.api, rel)
        d = os.path.dirname(full)
        if d not in _DIRS:
            os.makedirs(d, exist_ok=True)
            _DIRS.add(d)
        payload = json.dumps(obj, ensure_ascii=False, separators=(",", ":"),
                             default=str).encode()
        try:
            with open(full, "rb") as f:
                if f.read() == payload:
                    _IO[1] += 1
                    return full
        except OSError:
            pass
        tmp = full + ".tmp"
        with open(tmp, "wb") as f:
            f.write(payload)
        os.replace(tmp, full)
        _IO[0] += 1
        _IO[2] += len(payload)
        return full


def build(cfg, con, *, full=False, verbose=True):
    t0 = time.perf_counter()
    api = os.path.join(cfg.web_dir, "api")
    os.makedirs(api, exist_ok=True)
    j = Writer(api)
    cur = con.cursor()

    healed = _db.normalize_demo_urls(con, cfg.demo_base)
    dirty = _db.take_dirty(con)
    dm, dp = dirty.get("match", set()), {int(x) for x in dirty.get("player", set()) if x.isdigit()}
    if not full and not dm and not dp and healed == 0 and os.path.exists(os.path.join(api, "matches.json")):
        if verbose:
            print("  build: изменений нет")
        return {"files": 0, "seconds": round(time.perf_counter() - t0, 2)}

    now = datetime.datetime.utcnow().isoformat(timespec="seconds") + "Z"
    matches = [dict(r) for r in cur.execute(
        "SELECT m.* FROM match m ORDER BY COALESCE(m.ts_start,'0000') DESC")]
    match_by_id = {m["id"]: m for m in matches}
    players = {r["id"]: dict(r) for r in cur.execute("SELECT * FROM player")}

    pstats = collections.defaultdict(lambda: {"matches": 0, "wins": 0, "kills": 0, "deaths": 0,
                                             "suicides": 0, "tk": 0, "dmg_dealt": 0, "dmg_recv": 0,
                                             "maps": collections.Counter(), "best": None, "last": None})
    per_match_players = collections.defaultdict(list)
    for r in cur.execute("SELECT mp.*, p.nick_main, p.nick_show FROM match_player mp "
                         "JOIN player p ON p.id=mp.player_id ORDER BY mp.kills DESC").fetchall():
        pid, a = r["player_id"], None
        m = match_by_id.get(r["match_id"])
        pl = per_match_players[r["match_id"]]
        pl.append({"id": pid, "slug": slug(r["nick_main"]), "nick": r["nick_show"] or r["nick_main"],
                   "team": r["team"], "captain": bool(r["is_captain"]), "kills": r["kills"],
                   "deaths": r["deaths"], "suicides": r["suicides"], "teamkills": r["teamkills"],
                   "telefrags": r["telefrags"], "dmg_dealt": r["dmg_dealt"],
                   "dmg_recv": r["dmg_recv"], "score": r["score"], "src": r["src"]})
        a = pstats[pid]
        a["matches"] += 1
        for k, col in (("kills", "kills"), ("deaths", "deaths"), ("suicides", "suicides"),
                       ("tk", "teamkills"), ("dmg_dealt", "dmg_dealt"), ("dmg_recv", "dmg_recv")):
            a[k] += r[col] or 0
        a["best"] = max(a["best"] if a["best"] is not None else -10**9, r["score"] or -10**9)
        if m:
            if m["map"]:
                a["maps"][m["map"]] += 1
            a["last"] = max(a["last"] or "", m["ts_start"] or "")
            if m["winner_id"] == pid:
                a["wins"] += 1
    for a in pstats.values():
        if a["best"] == -10**9:
            a["best"] = None

    out = [{k: m[k] for k in ("id", "key", "ts_start", "ts_end", "duration_s", "map", "level_name",
                              "mode", "status", "reason", "winner_nick", "score_a", "score_b",
                              "frags", "suicides", "overtime", "demo_name", "demo_url", "demo_size",
                              "src_demo", "src_log")} | {"players": per_match_players.get(m["id"], [])}
           for m in matches]
    j("matches.json", {"generated": now, "count": len(out), "matches": out})

    bymonth = collections.defaultdict(list)
    for r in out:
        bymonth[(r["ts_start"] or "0000-00")[:7]].append(r)
    for mo, rows in bymonth.items():
        j(f"monthly/{mo}.json", {"month": mo, "count": len(rows), "matches": rows})

    cards = matches if (full or not dm) else [m for m in matches if m["key"] in dm]
    cur.execute("CREATE TEMP TABLE IF NOT EXISTS _cards(id INTEGER PRIMARY KEY)")
    cur.execute("DELETE FROM _cards")
    cur.executemany("INSERT OR IGNORE INTO _cards(id) VALUES(?)", [(m["id"],) for m in cards])
    wstats = collections.defaultdict(list)
    for r in cur.execute("SELECT mw.*, p.nick_show, p.nick_main FROM match_weapon mw "
                         "JOIN player p ON p.id=mw.player_id "
                         "WHERE mw.match_id IN (SELECT id FROM _cards)"):
        wstats[r["match_id"]].append({"nick": r["nick_show"] or r["nick_main"], "weapon": r["weapon"],
                                      "acc": r["acc"], "kills": r["kills"], "deaths": r["deaths"],
                                      "dealt": r["dealt"], "recvd": r["recvd"], "pick": r["pick"],
                                      "miss": r["miss"]})
    frags = collections.defaultdict(list)
    for r in cur.execute("SELECT f.* FROM frag f JOIN _cards c ON c.id=f.match_id "
                         "ORDER BY f.match_id, f.seq"):
        frags[r["match_id"]].append({"seq": r["seq"], "ts": r["ts"], "victim": r["victim_nick"],
                                     "killer": r["killer_nick"], "weapon": r["weapon"],
                                     "suicide": bool(r["is_suicide"]), "src": r["src"]})
    for m in cards:
        j(f"match/{m['key']}.json", {"match": m, "players": per_match_players.get(m["id"], []),
                                     "weapons": wstats.get(m["id"], []),
                                     "frags": frags.get(m["id"], [])})

    alias_map = collections.defaultdict(list)
    for x in cur.execute("SELECT nick, player_id FROM player_alias").fetchall():
        alias_map[x["player_id"]].append(x["nick"])
    ladder = []
    for pid, a in pstats.items():
        p = players[pid]
        kd = round(a["kills"] / a["deaths"], 2) if a["deaths"] else a["kills"]
        ladder.append({"id": pid, "nick": p["nick_show"] or p["nick_main"], "slug": slug(p["nick_main"]),
                       "matches": a["matches"], "wins": a["wins"],
                       "winrate": round(100 * a["wins"] / a["matches"], 1) if a["matches"] else 0,
                       "kills": a["kills"], "deaths": a["deaths"], "suicides": a["suicides"],
                       "teamkills": a["tk"], "kd": kd, "dmg_dealt": a["dmg_dealt"],
                       "dmg_recv": a["dmg_recv"], "best": a["best"], "last": a["last"],
                       "elo": p["elo"], "maps": a["maps"].most_common(3),
                       "aliases": [x for x in alias_map.get(pid, []) if x != p["nick_main"]][:5]})
    ladder.sort(key=lambda x: (-x["matches"], -x["wins"]))
    j("players.json", {"generated": now, "count": len(ladder), "players": ladder})

    touch = set(dp)
    if not full:
        for r in cur.execute("SELECT DISTINCT mp.player_id FROM match_player mp "
                             "JOIN _cards c ON c.id=mp.match_id"):
            touch.add(r["player_id"])
    profiles = ladder if (full or not dm) else [x for x in ladder if x["id"] in touch]
    for row in profiles:
        pid = row["id"]
        mine = [dict(r) for r in cur.execute(
            "SELECT m.key, m.id AS mid, m.ts_start, m.map, m.status, m.winner_nick, m.score_a, "
            "m.score_b, mp.kills, mp.deaths, mp.suicides, mp.dmg_dealt, mp.dmg_recv, mp.score, mp.team "
            "FROM match_player mp JOIN match m ON m.id=mp.match_id WHERE mp.player_id=? "
            "ORDER BY m.ts_start DESC", (pid,))]
        wsum = collections.Counter()
        for r in cur.execute("SELECT weapon FROM frag WHERE killer_id=? AND is_suicide=0", (pid,)):
            if r["weapon"]:
                wsum[r["weapon"]] += 1
        h2h = collections.defaultdict(lambda: [0, 0])
        for m in mine:
            for p in per_match_players.get(m["mid"], []):
                if p["id"] == pid:
                    continue
                k = (row["nick"], p["nick"])
                h2h[k][0] += 1
                if m["winner_nick"] and m["winner_nick"].lower() == row["nick"].lower():
                    h2h[k][1] += 1
        j(f"player/{row['slug']}.json",
          {"player": row, "matches": mine, "weapons": wsum.most_common(10),
           "head2head": [{"opponent": k[1], "games": v[0], "wins": v[1]}
                          for k, v in sorted(h2h.items(), key=lambda kv: -kv[1][0])[:15]],
           "name_changes": [dict(x) for x in cur.execute(
               "SELECT ts, old_nick, new_nick FROM name_change WHERE old_nick=? OR new_nick=? "
               "ORDER BY ts DESC LIMIT 20", (row["nick"].lower(), row["nick"].lower()))]})

    usable = [m for m in out if m["status"] != "aborted"]
    j("summary.json", {
        "generated": now,
        "totals": {"matches": len(usable), "demos_recorded": len(out), "players": len(pstats),
                   "frags": cur.execute("SELECT COUNT(*) FROM frag").fetchone()[0],
                   "from_demos": cur.execute("SELECT COUNT(*) FROM match WHERE src_demo=1").fetchone()[0],
                   "from_logs": cur.execute("SELECT COUNT(*) FROM match WHERE src_log=1").fetchone()[0],
                   "identity_events": cur.execute("SELECT COUNT(*) FROM session_event").fetchone()[0],
                   "name_changes": cur.execute("SELECT COUNT(*) FROM name_change").fetchone()[0]},
        "months": [{"month": m, "matches": sum(1 for r in usable if (r["ts_start"] or "").startswith(m))}
                    for m in sorted({(r["ts_start"] or "")[:7] for r in usable if r["ts_start"]})],
        "weapons": [{"weapon": w, "frags": n} for w, n in cur.execute(
            "SELECT weapon, COUNT(*) n FROM frag WHERE weapon IS NOT NULL AND is_suicide=0 "
            "GROUP BY weapon ORDER BY n DESC LIMIT 12")],
        "maps": [{"map": r[0], "matches": r[1], "avg_frags": round((r[2] or 0), 1)} for r in cur.execute(
            "SELECT map, COUNT(*), AVG(frags) FROM match WHERE status!='aborted' AND map IS NOT NULL "
            "GROUP BY map ORDER BY COUNT(*) DESC LIMIT 12")],
        "recent": out[:20], "ladder": ladder[:20]})

    _db.clear_dirty(con)
    con.commit()
    res = {"files": _IO[0], "bytes": _IO[2], "unchanged": _IO[1], "cards": len(cards),
           "profiles": len(profiles), "healed_urls": healed,
           "seconds": round(time.perf_counter() - t0, 2)}
    if verbose:
        print(f"  build: карточек {res['cards']}, профилей {res['profiles']}, "
              f"записано {res['files']} файлов ({res['bytes']//1024} КБ), "
              f"identичных пропущено {res['unchanged']}, {res['seconds']} с")
    return res
