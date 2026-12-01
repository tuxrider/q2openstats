"""Разбор демки Quake 2 в формате MVD2 (q2proded / OpenTDM) БЕЗ декодирования протокола.

Почему это работает: OpenTDM пишет в демку все серверные svc_print/svc_centerprint
сообщения дословно, поэтому лента фрагов, таблицы «Stats for X» и строка результата
лежат внутри как plain text. Два нюанса формата ломают наивный grep:
  1) у части HUD-строк выставлен старший бит («Item» лежит как «Éôåí»);
  2) сообщения склеены service-байтами (level, NUL) — их надо превращать в переводы строк.
Заголовок (magic, mod, configstrings) разбирается по-настоящему: оттуда имя уровня,
карта и ники со скинами (CS_PLAYERSKINS).

Что НЕ даёт демка: абсолютное время (только игровой тик), IP/player-идентичность,
чисто консольные строки мода.
"""
from __future__ import annotations
import datetime
import gzip
import re

# control -> "\n" (разделить svc-сообщения), bit7 снять (HUD-шрифт), стало control -> пробел
_TABLE = bytes((i if i in (9, 10, 13) else 10) if i < 0x20 else
               ((i - 0x80) if i - 0x80 >= 0x20 else 32) if i >= 0x80 else i
               for i in range(256))

SKIN_RE = re.compile(r"^([\x20-\x7e]{1,16})\\(male|female)/([a-z_0-9]+)$")
CS_SENTINEL = 2080          # MAX_CONFIGSTRINGS — терминатор блока configstrings
KEY_RE = re.compile(r"(\d{8})-(\d{6})_([A-Za-z0-9_]+)\.mvd2")

# глаголы обитовариума из исходников OpenTDM (p_client.c, OnPlayerKilled)
VERB_WEAPON = {
    "was railed by": "railgun", "was cut in half by": "chaingun",
    "was blown away by": "super shotgun", "was melted by": "hyperblaster",
    "was popped by": "grenades", "was shredded by": "machinegun",
    "was gunned down by": "shotgun", "was blasted by": "blaster",
    "was machinegunned by": "machinegun", "was disintegrated by": "bfg",
    "saw the pretty lights from": "bfg", "was in the wrong place": "telefrag",
}
BY = sorted(VERB_WEAPON, key=len, reverse=True) + [
    "ate", "almost dodged", "caught", "didn't see", "feels", "couldn't hide from",
    "tried to invade"]
SELF = ["killed himself", "killed herself", "killed itself", "blew himself up", "blew herself up",
        "blew itself up", "tripped on his own grenade", "tripped on her own grenade",
        "tripped on its own grenade", "should have used a smaller gun",
        "tried to put the pin back in", "cratered", "died", "fell out of the world",
        "lost control", "became disintegrated", "got crushed", "took a plasma ball too directly",
        "mumbled some ancient protestations"]

FRAG_RE = re.compile(r"^([\x20-\x7e]{1,20}?) (" + "|".join(re.escape(b) for b in BY) +
                     r") ?([\x20-\x7e]{1,22}?)(?:'?s ([a-z ]{3,20}))?\.?$", re.M)
SELF_RE = re.compile(r"^([\x20-\x7e]{1,20}?) (" + "|".join(re.escape(s) for s in SELF) +
                     r")(?:[^\n]{0,34})?\.?$", re.M)
NUM = re.compile(r"^-?\d+$")


# ------------------------------------------------------------------------ низкоуровневое
def read_raw(path):
    with (gzip.open if path.endswith(".gz") else open)(path, "rb") as f:
        return f.read()


def to_text(raw: bytes) -> str:
    return raw.translate(_TABLE).decode("latin1", "replace")


def parse_header(raw: bytes):
    """magic + modname + configstrings [int16 index][cstring] до терминатора 2080."""
    out = {"magic": raw[:4].decode("latin1", "replace"), "cs": {}, "names": [], "map": None}
    if out["magic"] != "MVD2":
        out["error"] = "not an MVD2 demo"
        return out
    p = raw.find(b"opentdm\x00")
    i = (p + 8) if p >= 0 else raw.find(b"\xff\xff") + 2
    if raw[i:i + 2] == b"\xff\xff":            # пустое поле комментария
        i += 2
    while 0 <= i < len(raw) - 2:
        idx = int.from_bytes(raw[i:i + 2], "little")
        j = raw.find(b"\x00", i + 2)
        if idx >= CS_SENTINEL or j < 0 or j - i > 600:
            break
        val = raw[i + 2:j].translate(_TABLE).decode("latin1", "replace")
        if "\n" in val and len(val) > 200:
            break
        out["cs"][idx] = val
        if 1300 <= idx < 1400:
            m = SKIN_RE.match(val)
            if m:
                out["names"].append(m.group(1))
        if idx >= 32 and val.startswith("maps/"):
            out["map"] = out["map"] or val[5:-4]
        i = j + 1
    out["body_off"] = i
    return out


# ------------------------------------------------------------------------ содержимое матча
def parse_stats(t: str):
    """Последний блок «Stats for X:» на игрока: Total-строка + строки оружия."""
    last, i = {}, 0
    while True:
        i = t.find("Stats for ", i)
        if i < 0:
            break
        nl = t.find("\n", i)
        name = t[i + 10:nl].strip().rstrip(":").strip()
        win = t[i:i + 3000]
        p = win.find("\nPlayer |")
        if name and 1 <= len(name) <= 20 and p > 0:
            nums = win[p + len("\nPlayer |"):].split("\n", 1)[0].split()
            if len(nums) >= 7 and all(NUM.match(x) for x in nums[:7]):
                weapons = {}
                for line in win[:p].splitlines():
                    if "|" not in line:
                        continue
                    item, _, rest = line.partition("|")
                    f = rest.split()
                    if (item.strip().lower() in ("item", "total", "") or len(f) < 7
                            or not all(re.fullmatch(r"-|\d+%?", x) for x in f[:7])):
                        continue
                    weapons[item.strip().lower()] = {"acc": f[0], "kills": f[1], "deaths": f[2],
                                                    "dealt": f[3], "recvd": f[4],
                                                    "pick": f[5], "miss": f[6]}
                last[name] = {"name": name, "kills": int(nums[0]), "deaths": int(nums[1]),
                              "suicides": int(nums[2]), "teamkills": int(nums[3]),
                              "telefrags": int(nums[4]), "dmg_dealt": int(nums[5]),
                              "dmg_recv": int(nums[6]), "score": int(nums[0]) - int(nums[2]),
                              "weapons": weapons, "pos": i}
        i = nl + 1
    return list(last.values())


def parse_frags(t: str):
    """Один проход по обоим шаблонам + сортировка по позиции (иначе суициды всплывают в конец)."""
    out = []
    for m in FRAG_RE.finditer(t):
        v, verb, k, w = m.group(1).strip(), m.group(2), m.group(3).strip(), m.group(4)
        if not v or v == k:
            continue
        out.append((m.start(), {"victim": v, "killer": k,
                                "weapon": (w or VERB_WEAPON.get(verb) or "").strip() or None,
                                "suicide": False}))
    for m in SELF_RE.finditer(t):
        out.append((m.start(), {"victim": m.group(1).strip(), "killer": None,
                                "weapon": None, "suicide": True}))
    out.sort(key=lambda x: x[0])
    return [x[1] for x in out]


END_RE = re.compile(r"(Timelimit hit\. Match ended\.|Frags limit hit\. Match ended\."
                    r"|Overtime.{0,40}Match ended\.|Match ended\.|Match canceled[^\n.]*\.?)")
WIN_RE = re.compile(r"([\x20-\x7e]{1,24}?) wins, (-?\d+) to (-?\d+)\.")
FORFEIT_RE = re.compile(r"([\x20-\x7e]{1,24}?) wins by forfeit[.!]")
TEAM_BOARD_RE = re.compile(r'Team\s+Frags"?[^\n]*?string "Hometeam\s+(-?\d+)"'
                           r'[^\n]*?string "Visitors\s+(-?\d+)"')
NAME_RE = KEY_RE


def parse_result(t: str):
    tail = t[-60000:]
    r = {"status": "aborted", "reason": None, "winner": None, "score_a": None, "score_b": None,
         "overtime": bool(re.search(r"Overtime", tail)), "team_score": None}
    end = None
    for m in END_RE.finditer(tail):
        end = m
    if end:
        r["reason"] = end.group(1).strip().rstrip(".")
        after = tail[end.start():]
        win = None
        for m in WIN_RE.finditer(after):
            win = m
        if win:
            r.update(status="finished", winner=win.group(1).strip(),
                     score_a=int(win.group(2)), score_b=int(win.group(3)))
        else:
            f = FORFEIT_RE.search(after)
            if f:
                r.update(status="forfeit", winner=f.group(1).strip())
            elif "canceled" in (r["reason"] or ""):
                r.update(status="canceled")
            else:
                r.update(status="finished_no_winner")
    elif FORFEIT_RE.search(tail):
        m = FORFEIT_RE.search(tail)
        r.update(status="forfeit", winner=m.group(1).strip(), reason="forfeit")
    elif "Match canceled" in tail:
        r.update(status="canceled", reason="Match canceled")
    elif "Match ended" in tail:
        r.update(status="finished_no_winner", reason="Match ended")
    boards = [(int(a), int(b)) for a, b in TEAM_BOARD_RE.findall(tail)]
    if boards:
        r["team_score"] = boards[-1]
        r["board_snaps"] = len(boards)
    return r


# ------------------------------------------------------------------------ точка входа
def parse_demo(path, with_frags=False):
    """Одна демка -> словарь матча (ключ, время старта, статы, лента, итог, самопроверка)."""
    raw = read_raw(path)
    name = path.split("/")[-1]
    d = {"demo": name, "bytes_gz": len(raw), "bytes_raw": len(raw)}
    m = KEY_RE.search(name)
    if m:
        d["ts_start"] = datetime.datetime.strptime(m.group(1) + m.group(2),
                                                   "%Y%m%d%H%M%S").isoformat(" ")
        d["map_file"] = m.group(3)
        d["key"] = f"{m.group(1)}-{m.group(2)}_{m.group(3)}"
    hdr = parse_header(raw)
    d["magic"] = hdr.get("magic")
    d["map_cs"] = hdr.get("map")
    d["level_name"] = hdr.get("cs", {}).get(0)
    d["sky"] = hdr.get("cs", {}).get(2)
    d["cs_players"] = sorted(set(hdr.get("names", [])))
    t = to_text(raw)
    d["text_len"] = len(t)
    d["players"] = parse_stats(t)
    d["result"] = parse_result(t)
    fr = parse_frags(t)
    d["frags_total"] = len(fr)
    d["frags_suicides"] = sum(1 for f in fr if f["suicide"])
    res = d["result"]
    if res.get("winner") in ("Hometeam", "Visitors"):
        d["mode"], d["verify"] = "team", "team-score"
    elif res.get("winner"):
        d["mode"] = "dm"
        by = {p["name"]: p for p in d["players"]}
        w = res["winner"]
        if w in by and res.get("score_a") is not None:
            d["verify"] = "ok" if by[w]["score"] == res["score_a"] else "MISMATCH"
    if with_frags:
        d["frag_log"] = fr
    return d
