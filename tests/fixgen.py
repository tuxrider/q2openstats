"""Генератор синтетических фикстур: демка MVD2 и console-лог.

Настоящих файлов сервера в репозитории нет — фикстуры собираются по тем же правилам
формата, которые парсер встречает в бою (bit7-HUD-строки, склейка svc-байтами,
потерянная строка «Stats for», «wins by forfeit!» с восклицательным знаком).
"""
import gzip
import os

MATCH_TEXT = [
    "Match Settings:",
    "Game mode: Team Deathmatch",
    "Timelimit: 10 minutes",
    "Overtime:  1 minute",
    "All players ready! Starting countdown (15 secs)...",
    "Recording local MVD to demos/FAKE___OpenTDM___LT_20260101-100000_fakearena.mvd2.gz",
    "5", "4", "3", "2", "1", "Fight!",
    "alice was railed by bob",
    "bob cratered.",
    "alice was cut in half by bob's chaingun",
    "bob ate alice's rocket",
    "Stats for alice:",
    "            Item | Acc. Kills Deaths Dealt Recvd Pick Miss",     # ниже заменяется на bit7
    "-----------------+----------------------------------------",
    "         Railgun |  33%     4      0  1600     0    9    18",
    "        Chaingun |  20%     1      2   120   600   11     9",
    "    Combat Armor |    -     -      -     -     -   17   15",
    "",
    "Total  | Kills Dths Sui TKs Tele Dealt Recvd TDealt TRecvd",
    "-------+--------------------------------------------------",
    "Player |     5    2   0   0    0  1720   600      0      0",
    "",
    "Stats for bob:",
    "            Item | Acc. Kills Deaths Dealt Recvd Pick Miss",
    "-----------------+----------------------------------------",
    "       Blaster |  10%     1      0   150    45    2     3",
    "",
    "Total  | Kills Dths Sui TKs Tele Dealt Recvd TDealt TRecvd",
    "-------+--------------------------------------------------",
    "Player |     3    5   2   0    0   900  1720      0      0",
    "",
    "Timelimit hit. Match ended.",
    "alice wins, 5 to 1.",
    "Stopping MVD",
]


def hud_flip(line):
    """Как OpenTDM: у шапки таблицы выставлен старший бит."""
    return "".join(chr(ord(c) | 0x80) if 0x20 <= ord(c) < 0x80 else c for c in line)


def demo_bytes():
    cs = [(0, "Fake Arena \x85 By Nobody"), (1, "3"), (2, "skyname"),
          (3, "0.000000 0.000000 0.000000"), (4, "0.000000"),
          (5, 'yb -24 xv 0 hnum xv 50 string "Hometeam" string "Visitors"'),
          (32, "maps/fakearena.bsp"), (33, "*1"),
          (1312, "alice\\male/grunt"), (1313, "bob\\female/athena")]
    b = bytearray()
    b += b"MVD2"
    b += (0x1234).to_bytes(4, "little")          # varies per demo
    b += (0x2504).to_bytes(4, "little")          # константа версии
    b += b"\x00" * 8
    b += b"opentdm\x00"
    b += b"\xff\xff"                              # пустое поле комментария
    for i, v in cs:
        b += i.to_bytes(2, "little") + v.encode("latin1") + b"\x00"
    b += (2080).to_bytes(2, "little") + b"\x01\x00"   # терминатор блока
    b += b"random service bytes \x03\x00\xff\x7f here\n"
    text = "\n".join(hud_flip(l) if l.startswith("            Item |") else l
                     for l in MATCH_TEXT)
    # сообщения склеены control-байтами, как в реальной демке
    b += ("\n\x00".join(text.splitlines())).encode("latin1")
    b += b"\x00" * 16
    return bytes(b)


def write_demo(path, gz=True):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    data = demo_bytes()
    with (gzip.open(path, "wb") if gz else open(path, "wb")) as f:
        f.write(data)
    return path


LOG_NEW = """\
A [2026-01-01 09:58:10] Logging console to logs/ping.log
A [2026-01-01 09:58:12] alice[192.0.2.10] connected
A [2026-01-01 09:58:12] alice[192.0.2.10:40000]: q2pro r3832~3aa0d40b Jul 25 2025 Win64 x86_64
A [2026-01-01 09:58:20] alice joined team 'Hometeam'
A [2026-01-01 09:58:21] alice became captain of 'Hometeam'
T [2026-01-01 09:58:25] alice: gl hf
A [2026-01-01 10:00:00] Match Settings:
A [2026-01-01 10:00:00] Game mode: Team Deathmatch
A [2026-01-01 10:00:00] Timelimit: 10 minutes
A [2026-01-01 10:00:00] Recording local MVD to demos/FAKE___OpenTDM___LT_20260101-100000_fakearena.mvd2.gz
A [2026-01-01 10:00:15] Fight!
A [2026-01-01 10:01:00] alice was railed by bob
A [2026-01-01 10:01:30] bob cratered.
A [2026-01-01 10:02:00] alice was cut in half by bob's chaingun
A [2026-01-01 10:10:00] Stats for alice:
A [2026-01-01 10:10:00]
A [2026-01-01 10:10:00]             Item | Acc. Kills Deaths Dealt Recvd Pick Miss
A [2026-01-01 10:10:00] -----------------+----------------------------------------
A [2026-01-01 10:10:00]          Railgun |  33%     4      0  1600     0    9    18
A [2026-01-01 10:10:00]
A [2026-01-01 10:10:00] Total  | Kills Dths Sui TKs Tele Dealt Recvd TDealt TRecvd
A [2026-01-01 10:10:00] -------+--------------------------------------------------
A [2026-01-01 10:10:00] Player |     5    2   0   0    0  1720   600      0      0
A [2026-01-01 10:10:00]
A [2026-01-01 10:10:00] Total  | Kills Dths Sui TKs Tele Dealt Recvd TDealt TRecvd
A [2026-01-01 10:10:00] -------+--------------------------------------------------
A [2026-01-01 10:10:00] Player |     3    5   2   0    0   900  1720      0      0
A [2026-01-01 10:10:00]
A [2026-01-01 10:10:00] Timelimit hit. Match ended.
A [2026-01-01 10:10:00] alice wins, 5 to 1.
A [2026-01-01 10:12:00] alice[192.0.2.10:40000] changed name to alice2
A [2026-01-01 10:13:00] Match Settings:
A [2026-01-01 10:13:00] Game mode: One vs One
A [2026-01-01 10:13:00] Timelimit: 10 minutes
A [2026-01-01 10:13:00] Recording local MVD to demos/FAKE___OpenTDM___LT_20260101-101300_fakearena.mvd2.gz
A [2026-01-01 10:20:00] Match canceled, no players remaining.
A [2026-01-01 10:21:00] Match Settings:
A [2026-01-01 10:21:00] Game mode: Team Deathmatch
A [2026-01-01 10:21:00] Timelimit: 10 minutes
A [2026-01-01 10:21:00] Recording local MVD to demos/FAKE___OpenTDM___LT_20260101-102100_fakearena.mvd2.gz
A [2026-01-01 10:31:00] Match ended.
A [2026-01-01 10:31:00] bob wins by forfeit!
"""

# старый формат префикса: без буквы уровня и без секунд, чат не помечен
LOG_OLD = """\
[2026-01-02 11:00] alice[192.0.2.11] connected
[2026-01-02 11:00] alice: who wants a duel
[2026-01-02 11:01] Match Settings:
[2026-01-02 11:01] Game mode: Team Deathmatch
[2026-01-02 11:01] Timelimit: 10 minutes
[2026-01-02 11:01] Recording local MVD to demos/FAKE___OpenTDM___LT_20260102-110100_fakearena.mvd2.gz
[2026-01-02 11:01] Fight!
[2026-01-02 11:02] (alice): [GET CHAIN]
[2026-01-02 11:05] bob was railed by alice
[2026-01-02 11:11] Stats for bob:
[2026-01-02 11:11] Total  | Kills Dths Sui TKs Tele Dealt Recvd TDealt TRecvd
[2026-01-02 11:11] -------+--------------------------------------------------
[2026-01-02 11:11] Player |     0    1   0   0    0     0   300      0      0
[2026-01-02 11:11] Total  | Kills Dths Sui TKs Tele Dealt Recvd TDealt TRecvd
[2026-01-02 11:11] -------+--------------------------------------------------
[2026-01-02 11:11] Player |     1    0   0   0    0   300     0      0      0
[2026-01-02 11:11] Timelimit hit. Match ended.
[2026-01-02 11:11] alice wins, 1 to 0.
"""


def write_log(path, kind="new"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="latin1") as f:
        f.write(LOG_NEW if kind == "new" else LOG_OLD)
    return path
