"""Разбор console-лога OpenTDM (q2proded) в структурированные события.

Поддерживает оба варианта префикса, которые встречаются на практике:
    A [2026-11-28 10:44:14] msg        (logfile_prefix "@ [%Y-%m-%d %H:%M:%S] ")
    [2026-03-29 17:54] msg             (без буквы уровня и без секунд)

Лог даёт то, чего нет в демке: абсолютное время, IP, клиент-сигнатуры, смены ников,
команды/капитанов, режим и тимелимит, имя записанной демки.
"""
from __future__ import annotations
import re
from dataclasses import dataclass, field
from . import mvd2

LINE_RE = re.compile(r"^(?:(?P<lvl>[AWTD]) )?\[(?P<ts>\d{4}-\d\d-\d\d \d\d:\d\d)"
                     r"(?::(?P<sec>\d\d))?\] (?P<msg>.*)$")
CHAT_RE = re.compile(r"^\(?[\x20-\x7e]{1,20}?\): ")

REC_RE = re.compile(r"Recording local MVD to \S*?(\d{8}-\d{6})_(\w+)\.mvd2")
GMODE_RE = re.compile(r"^Game mode:\s*(.+)$")
TLIM_RE = re.compile(r"^Timelimit:\s*(\d+)")
STATS_RE = re.compile(r"^Stats for ([^:]{1,20}):$")
TOTAL_RE = re.compile(r"^Player \|\s*([-\d ]+)$")
WINS_RE = re.compile(r"^([\x20-\x7e]{1,24}?) wins, (-?\d+) to (-?\d+)\.")
FORFEIT_RE = re.compile(r"^([\x20-\x7e]{1,24}?) wins by forfeit[.!]")
CANCELED_RE = re.compile(r"^(Match canceled[^\n]*\.?)")
END_RE = re.compile(r"^(Timelimit hit\. Match ended\.|Frags limit hit\. Match ended\.|Match ended\.|"
                    r"Overtime.{0,40}Match ended\.)")
TIMEOUT_RE = re.compile(r"^([\x20-\x7e]{1,20}?) called a time out")
IP = r"(\d{1,3}(?:\.\d{1,3}){3})"
CONN_RE = re.compile(rf"^([\x20-\x7e]{{1,20}}?)\[{IP}(?::(\d+))?\] connected$")
DISC_RE = re.compile(rf"^([\x20-\x7e]{{1,20}}?)\[{IP}(?::(\d+))?\] (disconnected|timed out)")
SIG_RE = re.compile(rf"^([\x20-\x7e]{{1,20}}?)\[{IP}(?::(\d+))?\]: (.+)$")
RENAME_RE = re.compile(rf"^([\x20-\x7e]{{1,20}}?)\[{IP}(?::(\d+))?\] changed name to (.+)$")
TEAM_RE = re.compile(r"^([\x20-\x7e]{1,20}?) joined team '(\w+)'")
CAPTAIN_RE = re.compile(r"^([\x20-\x7e]{1,20}?) became captain of '(\w+)'")
READY_RE = re.compile(r"^([\x20-\x7e]{1,20}?) is ready!$")


@dataclass
class MatchRecord:
    ts_start: str
    key: str = None
    ts_end: str = None
    mode: str = None
    timelimit: int = None
    status: str = "unknown"
    reason: str = None
    winner: str = None
    score_a: int = None
    score_b: int = None
    overtime: int = 0
    demo_raw: str = None
    frags: list = field(default_factory=list)
    stats: dict = field(default_factory=dict)       # norm -> [nick, nums, pos]
    orphan: list = field(default_factory=list)      # Total-строки без заголовка
    teams: dict = field(default_factory=dict)
    captains: set = field(default_factory=set)
    timeouts: int = 0

    def finalize(self):
        """Orphan-таблицы (потерянная строка «Stats for») -> победителю, если счёт сходится."""
        if self.winner and self.orphan:
            norm = (norm_nick(self.winner) or "").lower()
            if norm not in self.stats:
                for nums, pos in list(self.orphan):
                    if len(nums) >= 7 and int(nums[0]) - int(nums[2]) == self.score_a:
                        self.stats[norm] = [self.winner, nums, pos]
                        self.orphan.remove((nums, pos))
                        break


def norm_nick(x):
    from .db import norm_nick as _n
    return _n(x)


def parse_log(text):
    """-> (matches: [MatchRecord], events: [dict]). Функция чистая: БД не трогает."""
    matches, events = [], []
    ctx = None
    nstats = 0
    team_of, captain_of = {}, set()          # помним между матчами: вход был до Match Settings

    def flush(c):
        nonlocal ctx
        if c is None:
            return
        # незакрытый матч без имени демки — скорее всего обрезанная посередине
        # строка (рестарт/усечённый лог), в БД ему делать нечего
        if c.key is None and c.status in ("unknown", "aborted") and not c.ts_end:
            return
        # снимок известных команд на момент закрытия матча
        for norm in list(c.stats) + [norm_nick(f["victim"]) for f in c.frags]:
            n = (norm or "").lower()
            if n in team_of:
                c.teams.setdefault(n, team_of[n])
            if n in captain_of:
                c.captains.add(n)
        c.finalize()
        matches.append(c)
        ctx = None

    for line in text.splitlines():
        m = LINE_RE.match(line)
        if not m:
            continue
        lvl = m.group("lvl") or "A"
        ts = m.group("ts") + ":" + (m.group("sec") or "00")
        msg = m.group("msg").strip()
        raw_lvl = m.group("lvl")
        if lvl == "T" or (raw_lvl is None and CHAT_RE.match(msg)):
            cm = re.match(r"^\(?([\x20-\x7e]{1,20}?)\)?: ", msg)
            if cm:
                events.append({"ts": ts, "kind": "chat", "nick": cm.group(1), "detail": msg})
            continue

        if (mm := CONN_RE.match(msg)):
            events.append({"ts": ts, "kind": "conn", "nick": mm.group(1), "ip": mm.group(2),
                           "port": mm.group(3), "detail": msg})
            continue
        if (mm := SIG_RE.match(msg)):
            events.append({"ts": ts, "kind": "client", "nick": mm.group(1), "ip": mm.group(2),
                           "port": mm.group(3), "sig": mm.group(4), "detail": msg})
            continue
        if (mm := DISC_RE.match(msg)):
            events.append({"ts": ts, "kind": mm.group(4), "nick": mm.group(1), "ip": mm.group(2),
                           "port": mm.group(3), "detail": msg})
            continue
        if (mm := RENAME_RE.match(msg)):
            events.append({"ts": ts, "kind": "rename", "nick": mm.group(1), "ip": mm.group(2),
                           "port": mm.group(3), "new": mm.group(4).strip(), "detail": msg})
            continue
        if (mm := TEAM_RE.match(msg)):
            team_of[(norm_nick(mm.group(1)) or "").lower()] = mm.group(2)
            if ctx is not None:
                ctx.teams = dict(team_of)
            continue
        if (mm := CAPTAIN_RE.match(msg)):
            captain_of.add((norm_nick(mm.group(1)) or "").lower())
            team_of.setdefault((norm_nick(mm.group(1)) or "").lower(), mm.group(2))
            if ctx is not None:
                ctx.captains = set(captain_of)
                ctx.teams = dict(team_of)
            continue
        if TIMEOUT_RE.match(msg) and ctx is not None:
            ctx.timeouts += 1
            continue

        if msg.startswith("Match Settings:"):
            # начался новый матч, а прошлый (с демкой) так и не закончился => обрван
            if ctx is not None and ctx.key is not None and ctx.status == "unknown":
                ctx.status = "aborted"
            flush(ctx)
            ctx = MatchRecord(ts_start=ts)
            continue
        if ctx is None:
            continue

        if (mm := GMODE_RE.match(msg)):
            ctx.mode = mm.group(1).strip().lower().replace(" ", "_")
        elif (mm := TLIM_RE.match(msg)):
            ctx.timelimit = int(mm.group(1))
        elif (mm := REC_RE.search(msg)):
            ctx.key = f"{mm.group(1)}_{mm.group(2)}"
            ctx.demo_raw = msg.split("demos/")[-1].strip()
            ctx.ts_start = ts
        elif (mm := STATS_RE.match(msg)):
            ctx.pending = (mm.group(1), nstats)
        elif (mm := TOTAL_RE.match(msg)):
            nums = msg.split("|")[1].split()
            pend = getattr(ctx, "pending", None)
            if pend and len(nums) >= 7:
                ctx.stats[(norm_nick(pend[0]) or "").lower()] = [pend[0], nums, nstats]
                ctx.pending = None
            elif len(nums) >= 7:
                ctx.orphan.append((nums, nstats))
            nstats += 1
        else:
            mf = mvd2.FRAG_RE.match(msg)
            ms = None if mf else mvd2.SELF_RE.match(msg)
            if mf:
                v, verb, k, w = mf.group(1), mf.group(2), mf.group(3).strip(), mf.group(4)
                if v and v != k:
                    ctx.frags.append({"ts": ts, "victim": v, "killer": k,
                                      "weapon": (w or mvd2.VERB_WEAPON.get(verb, "")).strip() or None,
                                      "suicide": False})
            elif ms:
                ctx.frags.append({"ts": ts, "victim": ms.group(1), "killer": None,
                                  "weapon": None, "suicide": True})
                continue
            if (mm := FORFEIT_RE.match(msg)):
                ctx.winner, ctx.status, ctx.ts_end = mm.group(1).strip(), "forfeit", ts
                flush(ctx)
            elif (mm := WINS_RE.match(msg)):
                ctx.winner = mm.group(1).strip()
                ctx.score_a, ctx.score_b = int(mm.group(2)), int(mm.group(3))
                if ctx.status != "forfeit":
                    ctx.status = "finished"
                ctx.ts_end = ts
                flush(ctx)
            elif (mm := CANCELED_RE.match(msg)):
                ctx.status, ctx.ts_end, ctx.reason = "canceled", ts, mm.group(1).strip().rstrip(".")
                flush(ctx)
            elif (mm := END_RE.match(msg)):
                ctx.reason = mm.group(1).strip().rstrip(".")
                ctx.ts_end = ts
                if "Overtime" in mm.group(1):
                    ctx.overtime = 1
            elif READY_RE.match(msg):
                pass

    flush(ctx)
    return matches, events
