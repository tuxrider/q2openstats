# Формат демки MVD2 (q2proded / OpenTDM) — что установлено экспериментально

Разобрано на реальных файлах сервера OpenTDM и закреплено тестами на синтетических фикстурах
(`tests/fixgen.py` генерирует демку по этим правилам).

## Почему демку вообще можно читать без декодирования протокола

Есть два класса «демок Quake 2»:

| | сигнатура | что внутри | кто пишет |
|---|---|---|---|
| MVD1 | `IDSP` («Quake II Demo Format 1.00») | playerstate/usercmd/entity deltas | q2dm1-мод, Ydn's MVD |
| **MVD2** | `MVD2` | поток настоящих серверных сообщений + блокировки «кто получил» | **q2proded** (sv_mvd) |

Тело MVD2 — это то, что реально получали клиенты, включая `svc_print` и `svc_centerprint`.
OpenTDM печатает обитовариумы, таблицы статов и строку результата через `bprintf`, поэтому
**весь текст лежит внутри демки открытым**, и для извлечения результатов не нужно разбирать
`svc_frame`/playerstate. Это ключевое наблюдение всего проекта.

## Заголовок

```
0x00 char[4]  "MVD2"
0x04 int16    меняется от демки к демке (монотонен внутри сессии сервера)
0x06 int16    константа 0x2504 во всех файлах — маркер формата
0x08 int32    константа (BE 218)
0x0c …        константа внутри сессии сервера (время/идентификатор старта)
0x11 cstring  имя мода ("opentdm")
0x19 int16    0xFFFF — пустое поле (комментарий)
0x1b …        блок configstrings
```

Семантику полей 0x04/0x0c точно даёт `sv_mvd.c` из исходников q2pro — на разбор матча они не влияют:
карта и имя уровня берутся из configstrings, время старта — из имени файла.

## Configstrings

Кодировка: `[int16 index][NUL-terminated string]`, последовательно, блокируются терминатором
с индексом 2080 (= `MAX_CONFIGSTRINGS`). Индексы в q2pro слегка смещены относительно ванильного Q2 —
проверять по `q_shared.h` q2pro, а не id-Software.

| индекс | имя | пример из реальной демки |
|---|---|---|
| 0 | `CS_NAME` | `The Edge`, `Mortal\205Coil\205By\205Retinal` (`\205` = разделитель «уровень/автор») |
| 1 | `CS_CDTRACK` | `7` |
| 2 | `CS_SKY` | `unit1_` |
| 3 | `CS_SKYAXIS` | `0.000000 0.000000 0.000000` |
| 4 | `CS_SKYROTATE` | `0.000000` |
| 5 | `CS_STATUSBAR` | `yb -24 xv 0 hnum xv 50 pic 0 … stat_string 26 … string "Hometeam" …` |
| 32+ | `CS_MODELS` | `maps/q2dm1.bsp`, `models/weapons/v_blast/tris.md2`, … |
| ~1312 | `CS_PLAYERSKINS` | `kregz\female/athena`, `BEER 6\female/athena` → **ники и скины игроков** |
| 1568+ | `CS_GENERAL` | `                       Hometeam`, `         WARMUP`, `10:00` |

## Тело: что известно и где граница знаний

Попытка пройти тело как `[int32 type][int32 length][payload]` до EOF не сошлась — значит блоки
описаны иначе (либо длина выводится из разбора сообщения, как в MVD1, либо используются
zlib-блоки `MVD2_MZ*`). Для извлечения результатов это не важно: текст внутри uncompressed.

Уровни глубины разбора:

| уровень | что даёт | цена |
|---|---|---|
| L0 | `zcat \| tr -c '[:print:]' '\n' \| grep` — итог матча, фраги, статы | 0 строк кода, но ломается на нюансах ниже |
| **L1** | нормализация + regex (этот проект) — 91–93% демок | ~200 строк |
| L2 | блоки MVD2 (`sv_mvd.c`) — **таймкод фрагa** для перемотки демки | ~день, нужен исходник q2pro |
| L3 | полный декод `svc_frame` (`UGRID`/`UPAWN`/`UEVENTS`, playerstate, inventory) — позиции, теплокарты, тайминги предметов, POV | 3–5 дней + поддержка; референс — q2tools/libmvd |

## Два нюанса, которые ломают наивный парсинг

1. **Старший бит у HUD-строк.** Шапка таблицы `Item | Acc. Kills Deaths Dealt Recvd Pick Miss`
   лежит как `Éôåí | Áãã®\xa0Ëéììó …`: `0x49` → `0xC9`. Лечится `chr(o) & 0x7F`.
   В `mvd2.py` это таблица translate на 256 байт: `control → \n`, `≥0x80 → минус 0x80`,
   а если после маски получился control (`\x85` — разделитель имени уровня) → пробел.
2. **Склейка svc-байтами.** Между сообщениями стоят байты уровня печати и NUL. Если их просто
   удалять, ники слипаются с предыдущим сообщением (`4GipSy`, `"zip`). Правильно — заменять на
   перевод строки, тогда каждое серверное сообщение снова отдельная строка.

## Таблица глаголов обитовариума (источник — `p_client.c` OpenTDM)

Используется, чтобы восстановить оружие, когда его нет в тексте строки:

| сообщение | оружие |
|---|---|
| `was railed by` | railgun |
| `was cut in half by` | chaingun |
| `was blown away by` | super shotgun |
| `was melted by` | hyperblaster |
| `was popped by` | grenades |
| `was shredded by` / `was machinegunned by` | machinegun |
| `was gunned down by` | shotgun |
| `was blasted by` | blaster |
| `was disintegrated by` / `saw the pretty lights from` | BFG |
| `was in the wrong place` | telefrag |
| `ate` / `almost dodged` / `caught` / `didn't see` / `feels` / `couldn't hide from` / `tried to invade` | rocket/grenade и т.п. (оружие в строке) |

Суициды: `killed him/her/itself`, `blew him/her/itself up`, `tripped on … own grenade`,
`should have used a smaller gun`, `tried to put the pin back in`, `cratered`, `died`.

⚠ Таблица принадлежит версии мода: при апдейте OpenTDM формулировки могут измениться —
это аргумент в пользу параллельного структурного лога (Q2Admin `q2a_log.cfg`, `fopen(..., "at")`).

## Матч в тексте демки (полный цикл)

```
Match Settings:
Game mode: Team Deathmatch
Timelimit: 10 minutes / Overtime:  1 minute
All players ready! Starting countdown (15 secs)...
Recording local MVD to demos/PING___OpenTDM___LT_20260101-100000_mapname.mvd2.gz   ← КЛЮЧ
5 4 3 2 1
Fight!
alice was railed by bob
bob cratered.
Stats for alice:
            Item | Acc. Kills Deaths Dealt Recvd Pick Miss
         Railgun |  33%     4      0  1600     0    9    18
Total  | Kills Dths Sui TKs Tele Dealt Recvd TDealt TRecvd
-------+--------------------------------------------------
Player |     5    2   0   0    0  1720   600      0      0
Timelimit hit. Match ended.
alice wins, 5 to 1.
```

Из этого же текста восстанавливается и счёт по командам: снапшоты `svc_centerprint` содержат
таблицу `Team Frags` с текущими значениями (25–40 снимков на демку). ⚠ Строки вида
`string "Hometeam:27(male/grunt)"` — другой HUD-элемент, брать их как счёт нельзя.

## Ограничения источника

* нет абсолютного времени (только игровой тик + время старта из имени файла);
* нет IP/userid — идентификация слабее, чем в логе;
* видно только то, что уходило **клиентам**: чистые `Com_Printf`-строки в демке отсутствуют;
* у обрезанной на старте записи нет ни финала, ни статов (на реальном сервере таких ~7%).
